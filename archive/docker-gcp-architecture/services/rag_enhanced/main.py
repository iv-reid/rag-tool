"""
RAG Service for Agency OS

Provides AI-powered Q&A and document generation with client scoping.
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

from shared.logging_config import configure_logging, get_logger, LoggingMiddleware
from shared.middleware import setup_middleware
from shared.openapi import customize_openapi, get_api_metadata, get_api_tags

from services.rag_enhanced.rag_service import RAGService
from services.rag_enhanced.config import Config

# Configure logging
configure_logging(
    service_name="rag-enhanced",
    level="INFO",
    json_logs=True,
    service_version="2.0.0",
)

logger = get_logger(__name__)

# Create FastAPI app
app = FastAPI(
    **get_api_metadata(
        service_name="RAG API",
        version="2.0.0",
        description="AI-powered Q&A and document generation with privacy-first scoping",
    ),
    openapi_tags=get_api_tags(),
)

# Setup middleware
setup_middleware(app, enable_cors=True, enable_gzip=True, enable_rate_limiting=True)
app.add_middleware(LoggingMiddleware)
customize_openapi(app)

# Initialize RAG service
config = Config.from_env()
rag_service = RAGService(config)


# Request/Response Models
class AskRequest(BaseModel):
    """Request for Ask AI endpoint"""
    question: str = Field(..., min_length=1, max_length=1000)
    project_id: Optional[str] = None
    client_id: Optional[str] = None
    limit: int = Field(default=5, ge=1, le=20)


class Source(BaseModel):
    """Source document reference"""
    id: str
    title: str
    doc_type: str
    score: float
    excerpt: str


class AskResponse(BaseModel):
    """Response from Ask AI endpoint"""
    answer: str
    sources: List[Source]
    confidence: float


class DraftProposalRequest(BaseModel):
    """Request to draft proposal"""
    opportunity_id: str
    client_id: str = Field(..., min_length=1)
    similar_count: int = Field(default=3, ge=1, le=10)


class DraftProposalResponse(BaseModel):
    """Response from draft proposal"""
    content: str
    sources: List[Source]


class DraftStatusRequest(BaseModel):
    """Request to draft status report"""
    project_id: str
    period: str = Field(default="week", pattern="^(week|month|quarter)$")


class DraftStatusResponse(BaseModel):
    """Response from draft status report"""
    summary: str
    accomplishments: List[str]
    risks: List[str]
    next_steps: List[str]
    sources: List[Source]


# Endpoints
@app.post("/rag/ask", response_model=AskResponse, tags=["rag"])
async def ask(request: AskRequest) -> AskResponse:
    """
    Ask AI a question about projects or documents.

    Scoped to client_id or project_id for privacy.
    """
    logger.info(
        "rag_ask_request",
        question=request.question[:100],
        project_id=request.project_id,
        client_id=request.client_id,
    )

    if not request.client_id and not request.project_id:
        raise HTTPException(
            status_code=400,
            detail="client_id or project_id is required for scoped queries",
        )

    try:
        result = await rag_service.ask(
            question=request.question,
            project_id=request.project_id,
            client_id=request.client_id,
            limit=request.limit,
        )

        return AskResponse(
            answer=result["answer"],
            sources=[
                Source(
                    id=s["id"],
                    title=s.get("title", "Untitled"),
                    doc_type=s.get("doc_type", "unknown"),
                    score=s["score"],
                    excerpt=s.get("chunk_text", "")[:200],
                )
                for s in result["sources"]
            ],
            confidence=result.get("confidence", 0.5),
        )

    except Exception as e:
        logger.error("rag_ask_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/rag/draft/proposal", response_model=DraftProposalResponse, tags=["rag"])
async def draft_proposal(request: DraftProposalRequest) -> DraftProposalResponse:
    """
    Draft a proposal based on similar past proposals.

    Uses RAG to find similar successful proposals and generates new content.
    """
    logger.info("draft_proposal_request", opportunity_id=request.opportunity_id)

    try:
        result = await rag_service.draft_proposal(
            opportunity_id=request.opportunity_id,
            client_id=request.client_id,
            similar_count=request.similar_count,
        )

        return DraftProposalResponse(
            content=result["content"],
            sources=[
                Source(
                    id=s["id"],
                    title=s.get("title", "Untitled"),
                    doc_type=s.get("doc_type", "proposal"),
                    score=s["score"],
                    excerpt=s.get("chunk_text", "")[:200],
                )
                for s in result["sources"]
            ],
        )

    except Exception as e:
        logger.error("draft_proposal_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/rag/draft/status", response_model=DraftStatusResponse, tags=["rag"])
async def draft_status(request: DraftStatusRequest) -> DraftStatusResponse:
    """
    Draft a status report for a project.

    Summarizes recent deliverables, risks, and next steps.
    """
    logger.info("draft_status_request", project_id=request.project_id)

    try:
        result = await rag_service.draft_status_report(
            project_id=request.project_id,
            period=request.period,
        )

        return DraftStatusResponse(
            summary=result["summary"],
            accomplishments=result.get("accomplishments", []),
            risks=result.get("risks", []),
            next_steps=result.get("next_steps", []),
            sources=[
                Source(
                    id=s["id"],
                    title=s.get("title", "Untitled"),
                    doc_type=s.get("doc_type", "deliverable"),
                    score=s["score"],
                    excerpt=s.get("chunk_text", "")[:200],
                )
                for s in result["sources"]
            ],
        )

    except Exception as e:
        logger.error("draft_status_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/rag/ask/stream", tags=["rag"])
async def ask_stream(request: AskRequest):
    """
    Ask AI a question with streaming response (Server-Sent Events).

    Returns answer incrementally as it's generated.
    """
    async def generate():
        try:
            # Get context from vector search
            result = await rag_service.ask(
                question=request.question,
                project_id=request.project_id,
                client_id=request.client_id,
                limit=request.limit,
            )

            # Stream the answer word by word
            answer = result["answer"]
            words = answer.split()

            for i, word in enumerate(words):
                chunk = {"type": "token", "content": word + " "}
                yield f"data: {json.dumps(chunk)}\n\n"

            # Send sources at the end
            sources_chunk = {
                "type": "sources",
                "sources": [
                    {
                        "id": s["id"],
                        "title": s.get("title", "Untitled"),
                        "score": s["score"],
                    }
                    for s in result["sources"]
                ],
            }
            yield f"data: {json.dumps(sources_chunk)}\n\n"
            yield "data: [DONE]\n\n"

        except Exception as e:
            error_chunk = {"type": "error", "message": str(e)}
            yield f"data: {json.dumps(error_chunk)}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.get("/health", tags=["health"])
async def health():
    """Health check endpoint"""
    return {"status": "healthy", "service": "rag-enhanced", "version": "2.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9000)
