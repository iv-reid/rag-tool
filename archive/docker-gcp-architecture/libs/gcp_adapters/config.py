"""
Configuration module for GCP adapters.

Provides factory functions that create either local or GCP infrastructure
based on environment variables. This allows seamless switching between
local development (Docker) and GCP production deployment.
"""
import os
import logging
from typing import Literal

logger = logging.getLogger(__name__)

# Deployment modes
DeploymentMode = Literal["local", "gcp"]


def get_deployment_mode() -> DeploymentMode:
    """
    Get current deployment mode from environment.

    Returns:
        "local" or "gcp"
    """
    mode = os.getenv("DEPLOYMENT_MODE", "local").lower()
    if mode not in ["local", "gcp"]:
        logger.warning(f"Invalid DEPLOYMENT_MODE '{mode}', defaulting to 'local'")
        return "local"
    return mode  # type: ignore


def create_event_bus():
    """
    Create event bus instance based on deployment mode.

    Returns:
        PubSubEventBus (GCP) or KafkaProducer (local)
    """
    mode = get_deployment_mode()

    if mode == "gcp":
        from libs.gcp_adapters.pubsub_eventbus import PubSubEventBus

        logger.info("Using Pub/Sub event bus")
        return PubSubEventBus(
            project_id=os.getenv("GCP_PROJECT_ID"),
            timeout=float(os.getenv("PUBSUB_TIMEOUT", "10.0")),
        )
    else:
        # Local Kafka implementation
        from kafka import KafkaProducer
        import json

        logger.info("Using Kafka event bus")
        brokers = os.getenv("KAFKA_BROKERS", "localhost:9092").split(",")

        return KafkaProducer(
            bootstrap_servers=brokers,
            value_serializer=lambda v: json.dumps(v, default=str).encode("utf-8"),
            key_serializer=lambda k: k.encode("utf-8") if k else None,
            acks="all",
            retries=3,
        )


def create_read_client():
    """
    Create read database client based on deployment mode.

    Returns:
        BigQueryReadClient (GCP) or PostgreSQL client (local)
    """
    mode = get_deployment_mode()

    if mode == "gcp":
        from libs.gcp_adapters.bigquery_client import BigQueryReadClient

        logger.info("Using BigQuery for reads")
        return BigQueryReadClient(
            project_id=os.getenv("GCP_PROJECT_ID"),
            dataset_id=os.getenv("BQ_DATASET", "agency_os"),
            location=os.getenv("GCP_LOCATION", "US"),
        )
    else:
        # Local Materialize/PostgreSQL implementation
        import psycopg

        logger.info("Using Materialize for reads")
        dsn = os.getenv(
            "MATERIALIZE_DSN",
            "postgresql://materialize@localhost:6875/materialize"
        )

        return psycopg.connect(dsn)


def create_vector_store():
    """
    Create vector store client based on deployment mode.

    Returns:
        VertexVectorSearch (GCP) or QdrantClient (local)
    """
    mode = get_deployment_mode()

    if mode == "gcp":
        from libs.gcp_adapters.vertex_vector_search import VertexVectorSearch

        logger.info("Using Vertex AI Vector Search")
        return VertexVectorSearch(
            project_id=os.getenv("GCP_PROJECT_ID"),
            location=os.getenv("GCP_LOCATION", "us-central1"),
            index_id=os.getenv("VERTEX_INDEX_ID"),
            index_endpoint_id=os.getenv("VERTEX_INDEX_ENDPOINT_ID"),
        )
    else:
        # Local Qdrant implementation
        from qdrant_client import QdrantClient

        logger.info("Using Qdrant for vectors")
        url = os.getenv("QDRANT_URL", "http://localhost:6333")

        return QdrantClient(url=url)


def create_llm_client():
    """
    Create LLM client based on deployment mode.

    Returns:
        VertexLLM (GCP) or Ollama client (local)
    """
    mode = get_deployment_mode()

    if mode == "gcp":
        from libs.gcp_adapters.vertex_llm import VertexLLM

        logger.info("Using Vertex AI LLM (Gemini)")
        return VertexLLM(
            project_id=os.getenv("GCP_PROJECT_ID"),
            location=os.getenv("GCP_LOCATION", "us-central1"),
            model_name=os.getenv("LLM_MODEL", "gemini-1.5-flash"),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
        )
    else:
        # Local Ollama implementation
        import httpx

        logger.info("Using Ollama for LLM")
        base_url = os.getenv("LLM_BASE_URL", "http://localhost:11434")

        # Return httpx client configured for Ollama
        return httpx.AsyncClient(base_url=base_url, timeout=120.0)


def get_config_summary() -> dict:
    """
    Get configuration summary for debugging.

    Returns:
        Dict with current configuration
    """
    mode = get_deployment_mode()

    config = {
        "deployment_mode": mode,
        "event_bus": "Pub/Sub" if mode == "gcp" else "Kafka",
        "read_db": "BigQuery" if mode == "gcp" else "Materialize",
        "vector_store": "Vertex AI Vector Search" if mode == "gcp" else "Qdrant",
        "llm": "Vertex AI Gemini" if mode == "gcp" else "Ollama",
    }

    if mode == "gcp":
        config.update({
            "gcp_project_id": os.getenv("GCP_PROJECT_ID", "not-set"),
            "gcp_location": os.getenv("GCP_LOCATION", "us-central1"),
        })

    return config
