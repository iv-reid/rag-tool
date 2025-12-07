"""
Shared fixtures for E2E tests.

Provides test infrastructure setup including:
- Database connections (PostgreSQL/Materialize)
- Kafka/Redpanda message broker
- Qdrant vector store
- Mock LLM client
- Test data generators
- Service clients (API, RAG, Embedder)
"""

import asyncio
import os
import uuid
from datetime import datetime, timezone
from typing import Any, AsyncGenerator, Dict, Generator, List

import pytest
import pytest_asyncio
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from kafka import KafkaProducer, KafkaConsumer
from kafka.admin import KafkaAdminClient, NewTopic
import psycopg2
from psycopg2.extras import RealDictCursor

# Configuration from environment
POSTGRES_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://testuser:testpass@localhost:5433/testdb"
)
KAFKA_BROKERS = os.getenv("KAFKA_BROKERS", "localhost:19093").split(",")
QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6335")
API_BASE_URL = os.getenv("API_URL", "http://localhost:8000")
RAG_BASE_URL = os.getenv("RAG_URL", "http://localhost:9000")


# ============================================================================
# Scopes and Event Loop Configuration
# ============================================================================

@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """
    Create session-scoped event loop for async tests.

    This is needed for session-scoped async fixtures.
    """
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    yield loop
    loop.close()


# ============================================================================
# Database Fixtures
# ============================================================================

@pytest.fixture(scope="session")
def db_connection() -> Generator[psycopg2.extensions.connection, None, None]:
    """
    Provide PostgreSQL/Materialize connection for E2E tests.

    Session-scoped to reuse connection across tests.
    Automatically creates test schema and tables.
    """
    conn = psycopg2.connect(POSTGRES_URL)
    conn.autocommit = True

    # Create test tables if they don't exist
    with conn.cursor() as cur:
        # Items table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS items (
                id VARCHAR PRIMARY KEY,
                parent_id VARCHAR,
                path VARCHAR NOT NULL,
                kind VARCHAR NOT NULL,
                metadata JSONB DEFAULT '{}',
                payload JSONB DEFAULT '{}',
                version INTEGER NOT NULL DEFAULT 1,
                ts TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
            )
        """)

        # Pages table (materialized view simulation)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS pages (
                id VARCHAR PRIMARY KEY,
                path VARCHAR NOT NULL,
                title VARCHAR,
                lang VARCHAR,
                body_html TEXT,
                version INTEGER NOT NULL DEFAULT 1,
                ts TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
            )
        """)

        # Saga state table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS saga_state (
                saga_id VARCHAR PRIMARY KEY,
                saga_type VARCHAR NOT NULL,
                status VARCHAR NOT NULL,
                context JSONB DEFAULT '{}',
                current_step INTEGER DEFAULT 0,
                error_message TEXT,
                created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
                updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
            )
        """)

    yield conn

    # Cleanup after all tests
    with conn.cursor() as cur:
        cur.execute("TRUNCATE items, pages, saga_state CASCADE")

    conn.close()


@pytest.fixture
def clean_db(db_connection: psycopg2.extensions.connection) -> Generator[None, None, None]:
    """
    Clean database before each test.

    Truncates all tables to ensure test isolation.
    """
    with db_connection.cursor() as cur:
        cur.execute("TRUNCATE items, pages, saga_state CASCADE")

    yield

    # Optionally clean after test as well
    with db_connection.cursor() as cur:
        cur.execute("TRUNCATE items, pages, saga_state CASCADE")


# ============================================================================
# Kafka/Redpanda Fixtures
# ============================================================================

@pytest.fixture(scope="session")
def kafka_admin() -> Generator[KafkaAdminClient, None, None]:
    """Kafka admin client for topic management."""
    admin = KafkaAdminClient(bootstrap_servers=KAFKA_BROKERS)
    yield admin
    admin.close()


@pytest.fixture(scope="session")
def kafka_topics(kafka_admin: KafkaAdminClient) -> List[str]:
    """
    Create test topics for E2E tests.

    Returns list of topic names for test use.
    """
    topics = [
        "test-items",
        "test-items-dlq",
        "test-sagas",
        "pm.projects",
        "finance.invoices",
        "sales.opportunities",
    ]

    # Create topics if they don't exist
    existing_topics = kafka_admin.list_topics()
    topics_to_create = [
        NewTopic(name=topic, num_partitions=3, replication_factor=1)
        for topic in topics
        if topic not in existing_topics
    ]

    if topics_to_create:
        kafka_admin.create_topics(topics_to_create)

    return topics


@pytest.fixture
def kafka_producer(kafka_topics: List[str]) -> Generator[KafkaProducer, None, None]:
    """
    Kafka producer for publishing test events.

    Automatically serializes values as JSON.
    """
    producer = KafkaProducer(
        bootstrap_servers=KAFKA_BROKERS,
        value_serializer=lambda v: __import__('json').dumps(v).encode('utf-8'),
    )

    yield producer

    producer.flush()
    producer.close()


@pytest.fixture
def kafka_consumer(kafka_topics: List[str]) -> Generator[KafkaConsumer, None, None]:
    """
    Kafka consumer for verifying event publishing.

    Automatically deserializes JSON values.
    """
    consumer = KafkaConsumer(
        *kafka_topics,
        bootstrap_servers=KAFKA_BROKERS,
        value_deserializer=lambda v: __import__('json').loads(v.decode('utf-8')),
        auto_offset_reset='earliest',
        group_id=f'test-group-{uuid.uuid4().hex}',
        consumer_timeout_ms=5000,  # 5 second timeout
    )

    yield consumer

    consumer.close()


# ============================================================================
# Qdrant Vector Store Fixtures
# ============================================================================

@pytest_asyncio.fixture(scope="session")
async def qdrant_client() -> AsyncGenerator[QdrantClient, None]:
    """
    Qdrant client for vector store E2E tests.

    Session-scoped to reuse connection.
    """
    client = QdrantClient(url=QDRANT_URL)
    yield client
    # Cleanup handled per-collection


@pytest_asyncio.fixture
async def qdrant_collection(
    qdrant_client: QdrantClient
) -> AsyncGenerator[str, None]:
    """
    Create isolated Qdrant collection for each test.

    Returns collection name. Automatically cleaned up after test.
    """
    collection_name = f"test_e2e_{uuid.uuid4().hex}"

    # Create collection with standard embedding dimension
    qdrant_client.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=384, distance=Distance.COSINE),
    )

    yield collection_name

    # Cleanup: delete collection
    try:
        qdrant_client.delete_collection(collection_name)
    except Exception:
        pass  # Ignore cleanup errors


# ============================================================================
# Mock LLM Client
# ============================================================================

class MockLLMClient:
    """
    Mock LLM client for E2E tests.

    Returns deterministic responses without calling actual LLM.
    Tracks invocations for verification.
    """

    def __init__(self):
        self.invocations: List[Dict[str, Any]] = []
        self.responses: Dict[str, str] = {}

    def set_response(self, query_pattern: str, response: str) -> None:
        """Configure mock response for a query pattern."""
        self.responses[query_pattern] = response

    async def generate(
        self,
        prompt: str,
        context: List[str] | None = None,
        **kwargs: Any
    ) -> str:
        """
        Mock generation method.

        Returns configured response or default.
        """
        self.invocations.append({
            "prompt": prompt,
            "context": context,
            "kwargs": kwargs,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        # Find matching response
        for pattern, response in self.responses.items():
            if pattern.lower() in prompt.lower():
                return response

        # Default response
        return f"Mock response for query: {prompt[:50]}..."


@pytest.fixture
def mock_llm() -> MockLLMClient:
    """Mock LLM client fixture."""
    return MockLLMClient()


# ============================================================================
# Test Data Generators
# ============================================================================

@pytest.fixture
def item_factory() -> callable:
    """
    Factory for creating test item data.

    Returns function that generates item dictionaries.
    """
    def create_item(
        item_id: str | None = None,
        kind: str = "page",
        path: str | None = None,
        **kwargs: Any
    ) -> Dict[str, Any]:
        item_id = item_id or f"item_{uuid.uuid4().hex}"
        path = path or f"/test/{item_id}"

        return {
            "id": item_id,
            "parent_id": kwargs.get("parent_id"),
            "path": path,
            "kind": kind,
            "metadata": kwargs.get("metadata", {}),
            "payload": kwargs.get("payload", {
                "title": f"Test Item {item_id[:8]}",
                "body_html": f"<p>Content for {item_id}</p>",
            }),
            "version": kwargs.get("version", 1),
            "ts": kwargs.get("ts", datetime.now(timezone.utc)),
        }

    return create_item


@pytest.fixture
def event_factory() -> callable:
    """
    Factory for creating test Kafka events.

    Returns function that generates event dictionaries.
    """
    def create_event(
        event_type: str = "ItemCreated",
        item_id: str | None = None,
        **kwargs: Any
    ) -> Dict[str, Any]:
        item_id = item_id or f"item_{uuid.uuid4().hex}"

        return {
            "event_type": event_type,
            "id": item_id,
            "parent_id": kwargs.get("parent_id"),
            "path": kwargs.get("path", f"/test/{item_id}"),
            "kind": kwargs.get("kind", "page"),
            "metadata": kwargs.get("metadata", {}),
            "data": kwargs.get("data", {
                "title": f"Test Item {item_id[:8]}",
                "body_html": "<p>Test content</p>",
            }),
            "version": kwargs.get("version", 1),
            "ts": kwargs.get("ts", datetime.now(timezone.utc).isoformat()),
        }

    return create_event


# ============================================================================
# Service Client Fixtures
# ============================================================================

@pytest.fixture
def api_client() -> callable:
    """
    HTTP client for API service.

    Returns async function for making API requests.
    """
    import httpx

    async def make_request(
        method: str,
        path: str,
        **kwargs: Any
    ) -> httpx.Response:
        async with httpx.AsyncClient(base_url=API_BASE_URL) as client:
            response = await client.request(method, path, **kwargs)
            return response

    return make_request


@pytest.fixture
def rag_client() -> callable:
    """
    HTTP client for RAG service.

    Returns async function for making RAG requests.
    """
    import httpx

    async def query(
        question: str,
        **kwargs: Any
    ) -> Dict[str, Any]:
        async with httpx.AsyncClient(base_url=RAG_BASE_URL) as client:
            response = await client.post(
                "/query",
                json={"question": question, **kwargs},
            )
            response.raise_for_status()
            return response.json()

    return query


# ============================================================================
# JWT Auth Fixtures
# ============================================================================

@pytest.fixture
def test_jwt_token() -> str:
    """
    Generate test JWT token for authenticated requests.

    Uses libs.auth.jwt if available, otherwise creates basic token.
    """
    try:
        from libs.auth.jwt import create_access_token

        return create_access_token(
            user_id="test_user",
            role="admin",
            account_id="test_account",
        )
    except ImportError:
        # Fallback: create simple unsigned token for local testing
        import jwt

        payload = {
            "sub": "test_user",
            "role": "admin",
            "account_id": "test_account",
        }

        return jwt.encode(payload, "test-secret", algorithm="HS256")


@pytest.fixture
def auth_headers(test_jwt_token: str) -> Dict[str, str]:
    """HTTP headers with authentication token."""
    return {
        "Authorization": f"Bearer {test_jwt_token}",
        "Content-Type": "application/json",
    }


# ============================================================================
# Performance Tracking
# ============================================================================

@pytest.fixture
def perf_tracker() -> callable:
    """
    Performance tracking context manager.

    Measures execution time and tracks metrics.
    """
    import time
    from contextlib import contextmanager

    metrics: List[Dict[str, Any]] = []

    @contextmanager
    def track(operation: str):
        start = time.perf_counter()
        try:
            yield
        finally:
            duration = time.perf_counter() - start
            metrics.append({
                "operation": operation,
                "duration_seconds": duration,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })

    track.metrics = metrics
    return track
