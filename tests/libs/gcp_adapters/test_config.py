"""
Unit tests for GCP adapters configuration factory.

Tests environment-based adapter selection and switching.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock

from libs.gcp_adapters.config import (
    get_deployment_mode,
    create_event_bus,
    create_read_client,
    create_vector_store,
    create_llm_client,
    get_config_summary,
)


class TestDeploymentMode:
    """Test deployment mode detection."""

    def test_get_deployment_mode_local(self, monkeypatch):
        """Test local deployment mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "local")

        mode = get_deployment_mode()

        assert mode == "local"

    def test_get_deployment_mode_gcp(self, monkeypatch):
        """Test GCP deployment mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "gcp")

        mode = get_deployment_mode()

        assert mode == "gcp"

    def test_get_deployment_mode_default(self, monkeypatch):
        """Test default deployment mode (local)."""
        monkeypatch.delenv("DEPLOYMENT_MODE", raising=False)

        mode = get_deployment_mode()

        assert mode == "local"

    def test_get_deployment_mode_invalid(self, monkeypatch):
        """Test invalid deployment mode defaults to local."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "invalid")

        mode = get_deployment_mode()

        assert mode == "local"


class TestEventBusFactory:
    """Test event bus factory."""

    @patch("libs.gcp_adapters.pubsub_eventbus.PubSubEventBus")
    def test_create_event_bus_gcp(
        self,
        mock_pubsub_class,
        monkeypatch,
        mock_gcp_project_id,
    ):
        """Test creating Pub/Sub event bus for GCP mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "gcp")
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)

        bus = create_event_bus()

        mock_pubsub_class.assert_called_once_with(
            project_id=mock_gcp_project_id,
            timeout=10.0,
        )

    @patch("kafka.KafkaProducer")
    def test_create_event_bus_local(self, mock_kafka_class, monkeypatch):
        """Test creating Kafka event bus for local mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "local")
        monkeypatch.setenv("KAFKA_BROKERS", "localhost:9092,localhost:9093")

        bus = create_event_bus()

        mock_kafka_class.assert_called_once()
        call_kwargs = mock_kafka_class.call_args[1]

        assert call_kwargs["bootstrap_servers"] == ["localhost:9092", "localhost:9093"]
        assert call_kwargs["acks"] == "all"


class TestReadClientFactory:
    """Test read client factory."""

    @patch("libs.gcp_adapters.bigquery_client.BigQueryReadClient")
    def test_create_read_client_gcp(
        self,
        mock_bq_class,
        monkeypatch,
        mock_gcp_project_id,
    ):
        """Test creating BigQuery client for GCP mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "gcp")
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)
        monkeypatch.setenv("BQ_DATASET", "test_dataset")
        monkeypatch.setenv("GCP_LOCATION", "EU")

        client = create_read_client()

        mock_bq_class.assert_called_once_with(
            project_id=mock_gcp_project_id,
            dataset_id="test_dataset",
            location="EU",
        )

    @patch("psycopg.connect")
    def test_create_read_client_local(self, mock_connect, monkeypatch):
        """Test creating Materialize/PostgreSQL client for local mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "local")
        monkeypatch.setenv(
            "MATERIALIZE_DSN",
            "postgresql://materialize@localhost:6875/materialize",
        )

        client = create_read_client()

        mock_connect.assert_called_once_with(
            "postgresql://materialize@localhost:6875/materialize"
        )


class TestVectorStoreFactory:
    """Test vector store factory."""

    @patch("libs.gcp_adapters.vertex_vector_search.VertexVectorSearch")
    def test_create_vector_store_gcp(
        self,
        mock_vertex_class,
        monkeypatch,
        mock_gcp_project_id,
    ):
        """Test creating Vertex AI Vector Search for GCP mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "gcp")
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)
        monkeypatch.setenv("GCP_LOCATION", "us-west1")
        monkeypatch.setenv("VERTEX_INDEX_ID", "test-index")
        monkeypatch.setenv("VERTEX_INDEX_ENDPOINT_ID", "test-endpoint")

        store = create_vector_store()

        mock_vertex_class.assert_called_once_with(
            project_id=mock_gcp_project_id,
            location="us-west1",
            index_id="test-index",
            index_endpoint_id="test-endpoint",
        )

    @patch("qdrant_client.QdrantClient")
    def test_create_vector_store_local(self, mock_qdrant_class, monkeypatch):
        """Test creating Qdrant client for local mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "local")
        monkeypatch.setenv("QDRANT_URL", "http://localhost:6333")

        store = create_vector_store()

        mock_qdrant_class.assert_called_once_with(url="http://localhost:6333")


class TestLLMClientFactory:
    """Test LLM client factory."""

    @patch("libs.gcp_adapters.vertex_llm.VertexLLM")
    def test_create_llm_client_gcp(
        self,
        mock_vertex_llm_class,
        monkeypatch,
        mock_gcp_project_id,
    ):
        """Test creating Vertex AI LLM for GCP mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "gcp")
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)
        monkeypatch.setenv("GCP_LOCATION", "us-east1")
        monkeypatch.setenv("LLM_MODEL", "gemini-1.5-pro")
        monkeypatch.setenv("LLM_TEMPERATURE", "0.8")

        llm = create_llm_client()

        mock_vertex_llm_class.assert_called_once_with(
            project_id=mock_gcp_project_id,
            location="us-east1",
            model_name="gemini-1.5-pro",
            temperature=0.8,
        )

    @patch("httpx.AsyncClient")
    def test_create_llm_client_local(self, mock_httpx_class, monkeypatch):
        """Test creating Ollama HTTP client for local mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "local")
        monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434")

        llm = create_llm_client()

        mock_httpx_class.assert_called_once_with(
            base_url="http://localhost:11434",
            timeout=120.0,
        )


class TestConfigSummary:
    """Test configuration summary."""

    def test_get_config_summary_local(self, monkeypatch):
        """Test config summary for local mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "local")

        summary = get_config_summary()

        assert summary["deployment_mode"] == "local"
        assert summary["event_bus"] == "Kafka"
        assert summary["read_db"] == "Materialize"
        assert summary["vector_store"] == "Qdrant"
        assert summary["llm"] == "Ollama"

        # Should not have GCP-specific fields
        assert "gcp_project_id" not in summary
        assert "gcp_location" not in summary

    def test_get_config_summary_gcp(self, monkeypatch, mock_gcp_project_id):
        """Test config summary for GCP mode."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "gcp")
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)
        monkeypatch.setenv("GCP_LOCATION", "asia-east1")

        summary = get_config_summary()

        assert summary["deployment_mode"] == "gcp"
        assert summary["event_bus"] == "Pub/Sub"
        assert summary["read_db"] == "BigQuery"
        assert summary["vector_store"] == "Vertex AI Vector Search"
        assert summary["llm"] == "Vertex AI Gemini"

        # Should have GCP-specific fields
        assert summary["gcp_project_id"] == mock_gcp_project_id
        assert summary["gcp_location"] == "asia-east1"


class TestAdapterSwitching:
    """Test switching between local and GCP adapters."""

    @patch("libs.gcp_adapters.pubsub_eventbus.PubSubEventBus")
    @patch("libs.gcp_adapters.bigquery_client.BigQueryReadClient")
    @patch("libs.gcp_adapters.vertex_vector_search.VertexVectorSearch")
    @patch("libs.gcp_adapters.vertex_llm.VertexLLM")
    def test_switch_to_gcp(
        self,
        mock_vertex_llm,
        mock_vertex_vector,
        mock_bigquery,
        mock_pubsub,
        monkeypatch,
        mock_gcp_project_id,
    ):
        """Test switching all adapters to GCP."""
        # Configure GCP mode
        monkeypatch.setenv("DEPLOYMENT_MODE", "gcp")
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)
        monkeypatch.setenv("VERTEX_INDEX_ID", "test-index")
        monkeypatch.setenv("VERTEX_INDEX_ENDPOINT_ID", "test-endpoint")

        # Create all adapters
        event_bus = create_event_bus()
        read_client = create_read_client()
        vector_store = create_vector_store()
        llm_client = create_llm_client()

        # Verify all GCP adapters were created
        mock_pubsub.assert_called_once()
        mock_bigquery.assert_called_once()
        mock_vertex_vector.assert_called_once()
        mock_vertex_llm.assert_called_once()

    @patch("kafka.KafkaProducer")
    @patch("psycopg.connect")
    @patch("qdrant_client.QdrantClient")
    @patch("httpx.AsyncClient")
    def test_switch_to_local(
        self,
        mock_httpx,
        mock_qdrant,
        mock_psycopg,
        mock_kafka,
        monkeypatch,
    ):
        """Test switching all adapters to local."""
        # Configure local mode
        monkeypatch.setenv("DEPLOYMENT_MODE", "local")
        monkeypatch.setenv("KAFKA_BROKERS", "localhost:9092")
        monkeypatch.setenv(
            "MATERIALIZE_DSN",
            "postgresql://materialize@localhost:6875/materialize",
        )
        monkeypatch.setenv("QDRANT_URL", "http://localhost:6333")
        monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434")

        # Create all adapters
        event_bus = create_event_bus()
        read_client = create_read_client()
        vector_store = create_vector_store()
        llm_client = create_llm_client()

        # Verify all local adapters were created
        mock_kafka.assert_called_once()
        mock_psycopg.assert_called_once()
        mock_qdrant.assert_called_once()
        mock_httpx.assert_called_once()


class TestConfigDefaults:
    """Test configuration defaults."""

    def test_pubsub_timeout_default(self, monkeypatch, mock_gcp_project_id):
        """Test Pub/Sub timeout default value."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "gcp")
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)
        monkeypatch.delenv("PUBSUB_TIMEOUT", raising=False)

        with patch("libs.gcp_adapters.pubsub_eventbus.PubSubEventBus") as mock_pubsub:
            create_event_bus()

            call_kwargs = mock_pubsub.call_args[1]
            assert call_kwargs["timeout"] == 10.0

    def test_bigquery_dataset_default(self, monkeypatch, mock_gcp_project_id):
        """Test BigQuery dataset default value."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "gcp")
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)
        monkeypatch.delenv("BQ_DATASET", raising=False)

        with patch("libs.gcp_adapters.bigquery_client.BigQueryReadClient") as mock_bq:
            create_read_client()

            call_kwargs = mock_bq.call_args[1]
            assert call_kwargs["dataset_id"] == "agency_os"

    def test_gcp_location_default(self, monkeypatch, mock_gcp_project_id):
        """Test GCP location default value."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "gcp")
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)
        monkeypatch.delenv("GCP_LOCATION", raising=False)

        with patch("libs.gcp_adapters.vertex_llm.VertexLLM") as mock_llm:
            create_llm_client()

            call_kwargs = mock_llm.call_args[1]
            assert call_kwargs["location"] == "us-central1"

    def test_llm_model_default(self, monkeypatch, mock_gcp_project_id):
        """Test LLM model default value."""
        monkeypatch.setenv("DEPLOYMENT_MODE", "gcp")
        monkeypatch.setenv("GCP_PROJECT_ID", mock_gcp_project_id)
        monkeypatch.delenv("LLM_MODEL", raising=False)

        with patch("libs.gcp_adapters.vertex_llm.VertexLLM") as mock_llm:
            create_llm_client()

            call_kwargs = mock_llm.call_args[1]
            assert call_kwargs["model_name"] == "gemini-1.5-flash"
