"""
Enhanced Embedder Service for Agency OS

Consumes events from multiple topics (proposals, contracts, deliverables)
and creates vector embeddings for RAG search.
"""

import asyncio
import signal
from typing import Any, Dict

from libs.eventbus import EventConsumer, ConsumerConfig, DLQHandler, DLQConfig

from shared.logging_config import configure_logging, get_logger

from services.embedder_enhanced.chunker import DocumentChunker, ChunkingConfig
from services.embedder_enhanced.embedder import EmbedderService
from services.embedder_enhanced.qdrant_client import QdrantService
from services.embedder_enhanced.config import Config
from services.embedder_enhanced.document_parser import DocumentParserFactory
from services.embedder_enhanced.artifact_downloader import ArtifactDownloader

# Configure logging
configure_logging(
    service_name="embedder-enhanced",
    level="INFO",
    json_logs=True,
    service_version="2.0.0",
)

logger = get_logger(__name__)


class EnhancedEmbedderWorker:
    """
    Enhanced embedder worker that processes multiple event types.

    Supports:
    - Proposals (sales.proposals)
    - Contracts (legal.contracts)
    - Deliverables (pm.deliverables)
    - Case Studies (mkt.case_studies)
    """

    def __init__(self, config: Config):
        self.config = config
        self.running = True

        # Topic → collection mapping
        self.topics_to_collections = {
            "sales.proposals": "proposals",
            "legal.contracts": "contracts",
            "pm.deliverables": "deliverables",
            "mkt.case_studies": "case_studies",
        }

        # Initialize services
        self.chunker = DocumentChunker(
            ChunkingConfig(
                chunk_size=config.chunk_size,
                chunk_overlap=config.chunk_overlap,
            )
        )
        self.embedder = EmbedderService(config.embedding_model)
        self.qdrant = QdrantService(config.qdrant_url)
        self.parser_factory = DocumentParserFactory()
        self.artifact_downloader = ArtifactDownloader(
            max_file_size_mb=50,
            timeout_seconds=60,
        )

        # Initialize Qdrant collections
        self._initialize_collections()

        # Initialize Kafka consumers (one per topic)
        self.consumers = self._create_consumers()

        # DLQ handler
        self.dlq = DLQHandler(
            DLQConfig(
                bootstrap_servers=config.kafka_brokers,
                include_stacktrace=True,
            )
        )

        logger.info("enhanced_embedder_initialized", topics=list(self.consumers.keys()))

    def _initialize_collections(self):
        """Create Qdrant collections for each document type"""
        dimension = self.embedder.get_dimension()

        collections = ["proposals", "contracts", "deliverables", "case_studies"]

        for collection in collections:
            self.qdrant.create_collection(
                collection_name=collection,
                vector_size=dimension,
            )
            logger.info("collection_created", collection=collection, dimension=dimension)

    def _create_consumers(self) -> Dict[str, EventConsumer]:
        """Create Kafka consumers for each topic"""
        consumers = {}

        for topic in self.topics_to_collections:
            consumer_config = ConsumerConfig(
                bootstrap_servers=self.config.kafka_brokers,
                group_id=f"embedder-{self.topics_to_collections[topic]}-group",
                topics=[topic],
                auto_offset_reset="earliest",
                enable_auto_commit=False,
            )

            consumer = EventConsumer(consumer_config)
            consumers[topic] = consumer
            logger.info("consumer_created", topic=topic, collection=self.topics_to_collections[topic])

        return consumers

    async def process_proposal_event(self, event: Dict[str, Any]):
        """Process ProposalDrafted or ProposalShared events"""
        event_type = event.get("type")

        if event_type not in ["ProposalDrafted", "ProposalShared"]:
            return  # Ignore other event types

        proposal_id = event.get("aggregate", {}).get("id")
        data = event.get("data", {})
        meta = event.get("meta", {})

        # Extract content
        content = data.get("content", "")
        title = data.get("title", "")

        if not content:
            logger.warning("empty_proposal_content", proposal_id=proposal_id)
            return

        # Combine title and content
        full_text = f"Proposal: {title}\n\n{content}"

        # Chunk document
        chunks = self.chunker.chunk_text(full_text)
        logger.info("proposal_chunked", proposal_id=proposal_id, chunk_count=len(chunks))

        account_id = meta.get("account_id")
        client_id = meta.get("client_id")

        if account_id is not None:
            account_id = str(account_id)
        if client_id is not None:
            client_id = str(client_id)

        # Generate embeddings and store
        for i, chunk in enumerate(chunks):
            vector = await self.embedder.embed(chunk.text)

            point_id = f"{proposal_id}#chunk_{i}"

            await self.qdrant.upsert_point(
                collection_name="proposals",
                point_id=point_id,
                vector=vector,
                payload={
                    "proposal_id": proposal_id,
                    "account_id": account_id,
                    "client_id": client_id,
                    "chunk_index": i,
                    "chunk_text": chunk.text,
                    "title": title,
                    "doc_type": "proposal",
                    "security_tags": ["client_scoped"],
                    "occurred_at": event.get("occurred_at"),
                },
            )

        logger.info("proposal_embedded", proposal_id=proposal_id, chunks=len(chunks))

    async def process_deliverable_event(self, event: Dict[str, Any]) -> None:
        """Process DeliverableSubmitted events with artifact parsing"""
        event_type = event.get("type")

        if event_type != "DeliverableSubmitted":
            return

        deliverable_id = event.get("aggregate", {}).get("id")
        data = event.get("data", {})
        meta = event.get("meta", {})

        title = data.get("title", "")
        artifact_uri = data.get("artifact_uri", "")

        # Try to download and parse the artifact
        text = f"Deliverable: {title}"  # Default to title only
        if artifact_uri:
            try:
                result = await self.artifact_downloader.download_and_parse(
                    artifact_uri, self.parser_factory
                )
                if result:
                    parsed_doc, local_path = result
                    text = f"Deliverable: {title}\n\n{parsed_doc.text}"
                    # Clean up downloaded file
                    await self.artifact_downloader.cleanup(local_path)
                    logger.info(
                        "deliverable_artifact_parsed",
                        deliverable_id=deliverable_id,
                        doc_type=parsed_doc.doc_type,
                        word_count=parsed_doc.word_count,
                    )
                else:
                    logger.warning(
                        "deliverable_artifact_download_failed",
                        deliverable_id=deliverable_id,
                        artifact_uri=artifact_uri,
                    )
            except Exception as e:
                logger.warning(
                    "deliverable_artifact_parsing_error",
                    deliverable_id=deliverable_id,
                    artifact_uri=artifact_uri,
                    error=str(e),
                )

        # Chunk the text (title + parsed content or just title)
        chunks = self.chunker.chunk_text(text)

        account_id = meta.get("account_id")
        client_id = meta.get("client_id")
        project_id = data.get("project_id")

        if account_id is not None:
            account_id = str(account_id)
        if client_id is not None:
            client_id = str(client_id)
        if project_id is not None:
            project_id = str(project_id)

        # Embed and store each chunk
        for i, chunk in enumerate(chunks):
            vector = await self.embedder.embed(chunk.text)

            point_id = f"{deliverable_id}#chunk_{i}"

            await self.qdrant.upsert_point(
                collection_name="deliverables",
                point_id=point_id,
                vector=vector,
                payload={
                    "deliverable_id": deliverable_id,
                    "project_id": project_id,
                    "account_id": account_id,
                    "client_id": client_id,
                    "chunk_index": i,
                    "chunk_text": chunk.text,
                    "title": title,
                    "artifact_uri": artifact_uri,
                    "doc_type": "deliverable",
                    "security_tags": ["client_scoped"],
                    "occurred_at": event.get("occurred_at"),
                },
            )

        logger.info("deliverable_embedded", deliverable_id=deliverable_id, chunks=len(chunks))

    async def process_contract_event(self, event: Dict[str, Any]) -> None:
        """Process contract-related events."""
        if event.get("type") not in {"ContractIssued", "ContractSigned"}:
            return

        contract_id = event.get("aggregate", {}).get("id")
        data = event.get("data", {})
        meta = event.get("meta", {})

        title = data.get("title") or data.get("contract_title") or "Contract"
        terms = data.get("terms") or data.get("summary") or ""
        value = data.get("value") or data.get("amount") or ""

        text_sections = [
            f"Contract: {title}",
            f"Value: {value}" if value else "",
            terms,
        ]
        full_text = "\n".join(section for section in text_sections if section)

        if not full_text.strip():
            logger.warning("empty_contract_content", contract_id=contract_id)
            return

        account_id = meta.get("account_id")
        client_id = meta.get("client_id")

        if account_id is not None:
            account_id = str(account_id)
        if client_id is not None:
            client_id = str(client_id)

        vector = await self.embedder.embed(full_text)

        await self.qdrant.upsert_point(
            collection_name="contracts",
            point_id=contract_id,
            vector=vector,
            payload={
                "contract_id": contract_id,
                "account_id": account_id,
                "client_id": client_id,
                "title": title,
                "doc_type": "contract",
                "security_tags": ["client_scoped"],
                "occurred_at": event.get("occurred_at"),
            },
        )

        logger.info("contract_embedded", contract_id=contract_id)

    async def process_case_study_event(self, event: Dict[str, Any]) -> None:
        """Process case study events."""
        if event.get("type") != "CaseStudyPublished":
            return

        case_study_id = event.get("aggregate", {}).get("id")
        data = event.get("data", {})

        title = data.get("title", "Case Study")
        summary = data.get("summary", "")
        highlights = data.get("highlights") or []

        highlight_text = "\n".join(f"- {item}" for item in highlights)
        full_text = "\n".join(
            section for section in [f"Case Study: {title}", summary, highlight_text] if section
        )

        vector = await self.embedder.embed(full_text)

        await self.qdrant.upsert_point(
            collection_name="case_studies",
            point_id=case_study_id,
            vector=vector,
            payload={
                "case_study_id": case_study_id,
                "title": title,
                "summary": summary,
                "doc_type": "case_study",
                "security_tags": ["public"],
                "occurred_at": event.get("occurred_at"),
            },
        )

        logger.info("case_study_embedded", case_study_id=case_study_id)

    async def process_event(self, topic: str, event: Dict[str, Any]) -> None:
        """Route event to appropriate processor"""
        try:
            handler_map = {
                "sales.proposals": self.process_proposal_event,
                "pm.deliverables": self.process_deliverable_event,
                "legal.contracts": self.process_contract_event,
                "mkt.case_studies": self.process_case_study_event,
            }

            handler = handler_map.get(topic)
            if handler:
                await handler(event)
            else:
                logger.debug("no_handler_for_topic", topic=topic)

        except Exception as e:
            logger.error(
                "event_processing_failed",
                topic=topic,
                event_type=event.get("type"),
                error=str(e),
            )

            # Send to DLQ
            self.dlq.send_to_dlq(
                original_topic=topic,
                event=event,
                error=e,
            )

    async def run(self):
        """Main event processing loop"""
        logger.info("embedder_starting")

        # Set up signal handlers
        signal.signal(signal.SIGINT, self._handle_shutdown)
        signal.signal(signal.SIGTERM, self._handle_shutdown)

        try:
            # Process events from all consumers in parallel
            tasks = []

            for topic, consumer in self.consumers.items():
                task = asyncio.create_task(self._consume_topic(topic, consumer))
                tasks.append(task)

            await asyncio.gather(*tasks)

        except Exception as e:
            logger.error("embedder_error", error=str(e))
            raise
        finally:
            await self.shutdown()

    async def _consume_topic(self, topic: str, consumer: EventConsumer):
        """Consume events from a specific topic"""
        logger.info("consuming_topic", topic=topic)

        while self.running:
            try:
                events = consumer.poll(timeout_ms=1000)

                for event in events:
                    if not event:
                        continue
                    await self.process_event(topic, event)

                # Commit offsets
                consumer.commit()

            except Exception as e:
                logger.error("consume_error", topic=topic, error=str(e))
                await asyncio.sleep(5)  # Back off on error

    def _handle_shutdown(self, signum, frame):
        """Handle shutdown signals"""
        logger.info("shutdown_signal_received", signal=signum)
        self.running = False

    async def shutdown(self):
        """Clean shutdown"""
        logger.info("shutting_down")

        for consumer in self.consumers.values():
            consumer.close()

        logger.info("shutdown_complete")


async def main():
    """Main entry point"""
    config = Config.from_env()
    worker = EnhancedEmbedderWorker(config)
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
