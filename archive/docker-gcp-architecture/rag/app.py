"""FastAPI application - Entry point for RAG service."""
import logging
import os
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from rag.adapters.materialize_repository import MaterializeRepository
from rag.adapters.ollama_client import OllamaClient
from rag.adapters.qdrant_vector_store import QdrantVectorStore
from rag.adapters.sentence_transformer_embedder import SentenceTransformerEmbedder
from rag.config import Config
from rag.domain.errors import (
    GenerationError,
    RateLimitError,
    RetrievalError,
    ValidationError,
)
from rag.domain.models import Query, RAGResponse
from rag.services.generation_service import GenerationService
from rag.services.rag_orchestrator import RAGOrchestrator
from rag.services.retrieval_service import RetrievalService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Global state
config: Config | None = None
orchestrator: RAGOrchestrator | None = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> Any:
    """Application lifespan management.

    Initializes dependencies on startup and cleans up on shutdown.
    """
    global config, orchestrator

    logger.info("Starting RAG service...")

    # Load configuration
    config = Config.from_env()
    logger.info(f"Loaded configuration: LLM={config.llm_model}, TopK={config.top_k}")

    # Initialize adapters (Hexagonal Architecture)
    embedder = SentenceTransformerEmbedder(model_name=config.embedding_model)
    logger.info(f"Initialized embedder: {config.embedding_model}")

    repository = MaterializeRepository(connection_string=config.database_url)
    logger.info("Initialized Materialize repository")

    vector_store = QdrantVectorStore(
        url=config.qdrant_url, collection_name=config.qdrant_collection
    )
    logger.info(f"Initialized Qdrant vector store: {config.qdrant_url}")

    llm_client = OllamaClient(
        base_url=config.ollama_url,
        model=config.llm_model,
        max_concurrent=config.max_concurrent_llm,
    )
    logger.info(
        f"Initialized Ollama client: {config.ollama_url} "
        f"(max_concurrent={config.max_concurrent_llm})"
    )

    # Initialize services (Dependency Injection)
    retrieval_service = RetrievalService(
        vector_store=vector_store, repository=repository, embedder=embedder
    )

    generation_service = GenerationService(llm_client=llm_client)

    orchestrator = RAGOrchestrator(
        retrieval_service=retrieval_service,
        generation_service=generation_service,
        enable_reranking=config.use_reranking,
    )

    logger.info("RAG service ready")

    yield

    # Cleanup
    logger.info("Shutting down RAG service...")


# FastAPI app
app = FastAPI(
    title="RAG Service",
    description="Retrieval-Augmented Generation service with Clean Architecture",
    version="1.0.0",
    lifespan=lifespan,
)


# Request/Response models (DTOs)
class AskRequest(BaseModel):
    """Request model for /ask endpoint."""

    qtext: str = Field(..., min_length=1, description="Query text")
    kind: str | None = Field(None, description="Filter by item kind")
    lang: str | None = Field(None, description="Filter by language")
    client_id: str = Field(..., min_length=1, description="Tenant client identifier")
    project_id: str | None = Field(None, description="Optional project scope")
    k: int = Field(8, ge=1, le=100, description="Number of results")


class SourceResponse(BaseModel):
    """Source reference in response."""

    id: str
    item_id: str
    chunk_id: int
    path: str
    title: str | None = None
    lang: str | None = None


class AskResponse(BaseModel):
    """Response model for /ask endpoint."""

    answer: str
    sources: list[SourceResponse]


class DraftProposalRequest(BaseModel):
    opportunity_name: str = Field(..., min_length=1)
    client_id: str = Field(..., min_length=1)
    similar_count: int = Field(5, ge=1, le=20)


class DraftProposalResponse(BaseModel):
    content: str
    sources: list[SourceResponse]


class DraftStatusRequest(BaseModel):
    project_id: str = Field(..., min_length=1)
    project_name: str = Field(..., min_length=1)
    client_id: str = Field(..., min_length=1)
    period: str = Field("week", pattern=r"^(day|week|month|quarter)$")


class DraftStatusResponse(BaseModel):
    report: str
    sources: list[SourceResponse]


# Endpoints
@app.get("/health", status_code=status.HTTP_200_OK)
async def health() -> dict[str, Any]:
    """Health check endpoint.

    Returns:
        Health status
    """
    deployment_mode = os.getenv("DEPLOYMENT_MODE", "local")
    checks = {
        "status": "healthy",
        "deployment_mode": deployment_mode,
        "orchestrator_initialized": orchestrator is not None,
    }

    if not orchestrator:
        checks["status"] = "unhealthy"
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=checks,
        )

    return checks


@app.post("/ask", response_model=AskResponse, status_code=status.HTTP_200_OK)
async def ask(request: AskRequest) -> AskResponse:
    """Answer a question using RAG.

    Args:
        request: Ask request with query and filters

    Returns:
        Answer with sources

    Raises:
        HTTPException: If processing fails
    """
    if not orchestrator:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service not initialized",
        )

    try:
        # Map DTO to domain model
        query = Query(
            text=request.qtext,
            kind=request.kind,
            lang=request.lang,
            top_k=request.k,
            client_id=request.client_id,
            project_id=request.project_id,
        )

        # Execute RAG pipeline
        rag_response: RAGResponse = await orchestrator.ask(query)

        # Map domain model to DTO
        return AskResponse(
            answer=rag_response.answer,
            sources=[
                SourceResponse(
                    id=source.id,
                    item_id=source.item_id,
                    chunk_id=source.chunk_id,
                    path=source.path,
                    title=source.title,
                    lang=source.lang,
                )
                for source in rag_response.sources
            ],
        )

    except ValidationError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    except RetrievalError as e:
        logger.error(f"Retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve documents",
        )

    except RateLimitError as e:
        logger.error(f"Rate limit error: {e}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded, please try again later",
        )

    except GenerationError as e:
        logger.error(f"Generation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LLM service unavailable",
        )

    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error",
        )


@app.post("/ask/stream", status_code=status.HTTP_200_OK)
async def ask_stream(request: AskRequest) -> StreamingResponse:
    """Stream a RAG response as server-sent events."""

    if not orchestrator:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service not initialized",
        )

    try:
        query = Query(
            text=request.qtext,
            kind=request.kind,
            lang=request.lang,
            top_k=request.k,
            client_id=request.client_id,
            project_id=request.project_id,
        )

        async def event_generator() -> AsyncGenerator[str, None]:
            async for chunk in orchestrator.ask_stream(query):
                yield f"data: {chunk}\n\n"

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    except ValidationError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    except Exception as e:
        logger.exception(f"Streaming error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to stream response",
        )


@app.post(
    "/rag/draft/proposal",
    response_model=DraftProposalResponse,
    status_code=status.HTTP_200_OK,
)
async def draft_proposal_endpoint(request: DraftProposalRequest) -> DraftProposalResponse:
    if not orchestrator:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service not initialized",
        )

    try:
        result = await orchestrator.draft_proposal(
            opportunity_name=request.opportunity_name,
            client_id=request.client_id,
            similar_count=request.similar_count,
        )

        return DraftProposalResponse(
            content=result["content"],
            sources=[
                SourceResponse(
                    id=source.id,
                    item_id=source.item_id,
                    chunk_id=source.chunk_id,
                    path=source.path,
                    title=source.title,
                    lang=source.lang,
                )
                for source in result.get("sources", [])
            ],
        )

    except ValidationError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    except RetrievalError as e:
        logger.error(f"Retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve proposal context",
        )

    except GenerationError as e:
        logger.error(f"Generation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to generate proposal",
        )


@app.post(
    "/rag/draft/status",
    response_model=DraftStatusResponse,
    status_code=status.HTTP_200_OK,
)
async def draft_status_endpoint(request: DraftStatusRequest) -> DraftStatusResponse:
    if not orchestrator:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service not initialized",
        )

    try:
        result = await orchestrator.draft_status_report(
            project_name=request.project_name,
            project_id=request.project_id,
            client_id=request.client_id,
            period=request.period,
        )

        return DraftStatusResponse(
            report=result.get("report", ""),
            sources=[
                SourceResponse(
                    id=source.id,
                    item_id=source.item_id,
                    chunk_id=source.chunk_id,
                    path=source.path,
                    title=source.title,
                    lang=source.lang,
                )
                for source in result.get("sources", [])
            ],
        )

    except ValidationError as e:
        logger.error(f"Validation error: {e}")
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    except RetrievalError as e:
        logger.error(f"Retrieval error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve project context",
        )

    except GenerationError as e:
        logger.error(f"Generation error: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to generate status report",
        )
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=9000)
