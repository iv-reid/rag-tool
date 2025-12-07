"""
Test fixtures for GCP adapters.

Provides mock GCP clients and test data.
"""
import pytest
from datetime import datetime
from unittest.mock import Mock, MagicMock


@pytest.fixture
def mock_gcp_project_id():
    """Mock GCP project ID."""
    return "test-project-123"


@pytest.fixture
def mock_gcp_region():
    """Mock GCP region."""
    return "us-central1"


@pytest.fixture
def sample_event_envelope():
    """Sample EventEnvelope for testing (mock object)."""
    from unittest.mock import Mock

    event = Mock()
    event.event_id = "evt-123"
    event.type = "account.created"
    event.occurred_at = datetime.now()
    event.aggregate = Mock()
    event.aggregate.type = "Account"
    event.aggregate.id = "acc-123"
    event.aggregate.version = 1
    event.actor = Mock()
    event.actor.user_id = "user-123"
    event.actor.role = "admin"
    event.data = {
        "account_id": "acc-123",
        "name": "Test Account",
        "email": "test@example.com",
    }
    event.meta = Mock()
    event.meta.account_id = "acc-123"
    event.meta.privacy_level = Mock()
    event.meta.privacy_level.value = "INTERNAL"
    event.meta.correlation_id = "corr-123"

    # Add model_dump method for compatibility
    def model_dump(mode="json"):
        return sample_event_dict()

    event.model_dump = model_dump

    return event


def sample_event_dict():
    """Sample event as dictionary."""
    return {
        "event_id": "evt-123",
        "type": "account.created",
        "occurred_at": "2025-01-15T10:00:00Z",
        "aggregate": {
            "type": "Account",
            "id": "acc-123",
            "version": 1,
        },
        "actor": {
            "user_id": "user-123",
            "role": "admin",
        },
        "data": {
            "account_id": "acc-123",
            "name": "Test Account",
            "email": "test@example.com",
        },
        "meta": {
            "account_id": "acc-123",
            "privacy_level": "INTERNAL",
            "correlation_id": "corr-123",
        },
    }


@pytest.fixture
def mock_pubsub_publisher():
    """Mock Pub/Sub PublisherClient."""
    mock = Mock()
    mock.topic_path = Mock(return_value="projects/test-project/topics/test-topic")

    # Mock publish future
    future = Mock()
    future.result = Mock(return_value="msg-123")
    mock.publish = Mock(return_value=future)

    return mock


@pytest.fixture
def mock_pubsub_subscriber():
    """Mock Pub/Sub SubscriberClient."""
    mock = Mock()
    mock.subscription_path = Mock(
        return_value="projects/test-project/subscriptions/test-sub"
    )

    # Mock pull response
    received_message = Mock()
    received_message.message.message_id = "msg-123"
    received_message.message.data = b'{"event_id": "evt-123", "type": "test.event"}'
    received_message.ack_id = "ack-123"

    pull_response = Mock()
    pull_response.received_messages = [received_message]

    mock.pull = Mock(return_value=pull_response)
    mock.acknowledge = Mock()
    mock.subscribe = Mock()

    return mock


@pytest.fixture
def mock_bigquery_client():
    """Mock BigQuery Client."""
    mock = Mock()

    # Mock query job
    query_job = Mock()
    query_job.total_bytes_processed = 1024
    query_job.total_bytes_billed = 1024

    # Mock query results
    row = {"account_id": "acc-123", "stage": "qualified", "opportunity_count": 5}
    query_job.result = Mock(return_value=[row])

    mock.query = Mock(return_value=query_job)

    return mock


@pytest.fixture
def mock_vertex_ai_index():
    """Mock Vertex AI Index."""
    mock = Mock()
    mock.display_name = "test-index"
    mock.description = "Test index"
    mock.upsert_datapoints = Mock()
    mock.remove_datapoints = Mock()
    mock.get = Mock(return_value=mock)

    return mock


@pytest.fixture
def mock_vertex_ai_index_endpoint():
    """Mock Vertex AI Index Endpoint."""
    mock = Mock()

    # Mock neighbor result
    neighbor = Mock()
    neighbor.id = "vec-123"
    neighbor.distance = 0.95

    neighbor_list = [neighbor]
    mock.find_neighbors = Mock(return_value=[neighbor_list])
    mock.deployed_indexes = []

    return mock


@pytest.fixture
def mock_vertex_generative_model():
    """Mock Vertex AI GenerativeModel."""
    mock = Mock()

    # Mock non-streaming response
    response = Mock()
    response.text = "This is a generated response."
    mock.generate_content = Mock(return_value=response)

    return mock


@pytest.fixture
def mock_vertex_streaming_response():
    """Mock streaming response from Vertex AI."""
    chunk1 = Mock()
    chunk1.text = "This is "

    chunk2 = Mock()
    chunk2.text = "a streaming "

    chunk3 = Mock()
    chunk3.text = "response."

    return [chunk1, chunk2, chunk3]


@pytest.fixture
def sample_vector_data():
    """Sample vector data for testing."""
    return [
        {
            "id": "vec-1",
            "embedding": [0.1] * 384,  # 384 dimensions
            "metadata": {
                "account_id": "acc-123",
                "privacy_level": "INTERNAL",
                "document_type": "proposal",
            },
        },
        {
            "id": "vec-2",
            "embedding": [0.2] * 384,
            "metadata": {
                "account_id": "acc-456",
                "privacy_level": "CONFIDENTIAL",
                "document_type": "contract",
            },
        },
    ]


@pytest.fixture
def sample_query_embedding():
    """Sample query embedding vector."""
    return [0.15] * 384


@pytest.fixture
def mock_storage_bucket():
    """Mock Cloud Storage Bucket."""
    mock = Mock()
    mock.name = "test-bucket"
    mock.blob = Mock()

    return mock


@pytest.fixture(autouse=True)
def set_test_env_vars(monkeypatch, mock_gcp_project_id, mock_gcp_region):
    """Automatically set test environment variables."""
    monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)
    monkeypatch.setenv("GCP_LOCATION", mock_gcp_region)
    monkeypatch.setenv("DEPLOYMENT_MODE", "local")  # Default to local for tests
    monkeypatch.setenv("VERTEX_INDEX_ID", "projects/test/indexes/test-index")
    monkeypatch.setenv("VERTEX_INDEX_ENDPOINT_ID", "projects/test/indexEndpoints/test-endpoint")
