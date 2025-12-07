"""Unit tests for embedder health check module."""
import pytest
from unittest.mock import Mock, MagicMock, patch
from kafka.errors import KafkaError
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from embedder.health import HealthChecker
from embedder.infra.config import Config


class TestHealthChecker:
    """Test suite for HealthChecker."""

    @pytest.fixture
    def config(self):
        """Create mock config."""
        config = Mock(spec=Config)
        config.kafka_brokers = "localhost:9092"
        config.qdrant_url = "http://localhost:6333"
        return config

    @pytest.fixture
    def health_checker(self, config):
        """Create HealthChecker instance."""
        return HealthChecker(config)

    @patch("embedder.health.KafkaConsumer")
    def test_check_kafka_success(self, mock_consumer_class, health_checker):
        """Test successful Kafka health check."""
        # Arrange
        mock_consumer = Mock()
        mock_consumer.topics.return_value = {"test-topic"}
        mock_consumer_class.return_value = mock_consumer

        # Act
        result = health_checker.check_kafka()

        # Assert
        assert result is True
        mock_consumer_class.assert_called_once()
        mock_consumer.topics.assert_called_once()
        mock_consumer.close.assert_called_once()

    @patch("embedder.health.KafkaConsumer")
    def test_check_kafka_connection_failure(self, mock_consumer_class, health_checker):
        """Test Kafka health check with connection failure."""
        # Arrange
        mock_consumer_class.side_effect = KafkaError("Connection refused")

        # Act
        result = health_checker.check_kafka()

        # Assert
        assert result is False

    @patch("embedder.health.KafkaConsumer")
    def test_check_kafka_timeout(self, mock_consumer_class, health_checker):
        """Test Kafka health check with timeout."""
        # Arrange
        mock_consumer = Mock()
        mock_consumer.topics.side_effect = KafkaError("Request timeout")
        mock_consumer_class.return_value = mock_consumer

        # Act
        result = health_checker.check_kafka()

        # Assert
        assert result is False

    @patch("embedder.health.KafkaConsumer")
    def test_check_kafka_unexpected_exception(
        self, mock_consumer_class, health_checker
    ):
        """Test Kafka health check handles unexpected exceptions."""
        # Arrange
        mock_consumer_class.side_effect = RuntimeError("Unexpected error")

        # Act
        result = health_checker.check_kafka()

        # Assert
        assert result is False

    @patch("embedder.health.QdrantClient")
    def test_check_qdrant_success(self, mock_client_class, health_checker):
        """Test successful Qdrant health check."""
        # Arrange
        mock_client = Mock()
        mock_client.get_collections.return_value = []
        mock_client_class.return_value = mock_client

        # Act
        result = health_checker.check_qdrant()

        # Assert
        assert result is True
        mock_client_class.assert_called_once_with(
            url="http://localhost:6333", timeout=5.0
        )
        mock_client.get_collections.assert_called_once()

    @patch("embedder.health.QdrantClient")
    def test_check_qdrant_connection_failure(
        self, mock_client_class, health_checker
    ):
        """Test Qdrant health check with connection failure."""
        # Arrange
        mock_client_class.side_effect = ResponseHandlingException("Connection refused")

        # Act
        result = health_checker.check_qdrant()

        # Assert
        assert result is False

    @patch("embedder.health.QdrantClient")
    def test_check_qdrant_unexpected_response(
        self, mock_client_class, health_checker
    ):
        """Test Qdrant health check with unexpected response."""
        # Arrange
        mock_client = Mock()
        mock_client.get_collections.side_effect = UnexpectedResponse(
            status_code=500, reason_phrase="Internal error", content=b""
        )
        mock_client_class.return_value = mock_client

        # Act
        result = health_checker.check_qdrant()

        # Assert
        assert result is False

    @patch("embedder.health.QdrantClient")
    def test_check_qdrant_unexpected_exception(
        self, mock_client_class, health_checker
    ):
        """Test Qdrant health check handles unexpected exceptions."""
        # Arrange
        mock_client_class.side_effect = RuntimeError("Unexpected error")

        # Act
        result = health_checker.check_qdrant()

        # Assert
        assert result is False

    @patch("embedder.health.QdrantClient")
    @patch("embedder.health.KafkaConsumer")
    def test_check_all_both_healthy(
        self, mock_kafka, mock_qdrant, health_checker
    ):
        """Test check_all when both services are healthy."""
        # Arrange
        mock_kafka_instance = Mock()
        mock_kafka_instance.topics.return_value = []
        mock_kafka.return_value = mock_kafka_instance

        mock_qdrant_instance = Mock()
        mock_qdrant_instance.get_collections.return_value = []
        mock_qdrant.return_value = mock_qdrant_instance

        # Act
        results = health_checker.check_all()

        # Assert
        assert results == {"kafka": True, "qdrant": True}

    @patch("embedder.health.QdrantClient")
    @patch("embedder.health.KafkaConsumer")
    def test_check_all_kafka_unhealthy(
        self, mock_kafka, mock_qdrant, health_checker
    ):
        """Test check_all when Kafka is unhealthy."""
        # Arrange
        mock_kafka.side_effect = KafkaError("Connection failed")

        mock_qdrant_instance = Mock()
        mock_qdrant_instance.get_collections.return_value = []
        mock_qdrant.return_value = mock_qdrant_instance

        # Act
        results = health_checker.check_all()

        # Assert
        assert results == {"kafka": False, "qdrant": True}

    @patch("embedder.health.QdrantClient")
    @patch("embedder.health.KafkaConsumer")
    def test_check_all_qdrant_unhealthy(
        self, mock_kafka, mock_qdrant, health_checker
    ):
        """Test check_all when Qdrant is unhealthy."""
        # Arrange
        mock_kafka_instance = Mock()
        mock_kafka_instance.topics.return_value = []
        mock_kafka.return_value = mock_kafka_instance

        mock_qdrant.side_effect = ResponseHandlingException("Connection failed")

        # Act
        results = health_checker.check_all()

        # Assert
        assert results == {"kafka": True, "qdrant": False}

    @patch("embedder.health.QdrantClient")
    @patch("embedder.health.KafkaConsumer")
    def test_check_all_both_unhealthy(
        self, mock_kafka, mock_qdrant, health_checker
    ):
        """Test check_all when both services are unhealthy."""
        # Arrange
        mock_kafka.side_effect = KafkaError("Connection failed")
        mock_qdrant.side_effect = ResponseHandlingException("Connection failed")

        # Act
        results = health_checker.check_all()

        # Assert
        assert results == {"kafka": False, "qdrant": False}

    @patch("embedder.health.QdrantClient")
    @patch("embedder.health.KafkaConsumer")
    def test_is_healthy_all_systems_healthy(
        self, mock_kafka, mock_qdrant, health_checker
    ):
        """Test is_healthy returns True when all systems are healthy."""
        # Arrange
        mock_kafka_instance = Mock()
        mock_kafka_instance.topics.return_value = []
        mock_kafka.return_value = mock_kafka_instance

        mock_qdrant_instance = Mock()
        mock_qdrant_instance.get_collections.return_value = []
        mock_qdrant.return_value = mock_qdrant_instance

        # Act
        result = health_checker.is_healthy()

        # Assert
        assert result is True

    @patch("embedder.health.QdrantClient")
    @patch("embedder.health.KafkaConsumer")
    def test_is_healthy_one_system_unhealthy(
        self, mock_kafka, mock_qdrant, health_checker
    ):
        """Test is_healthy returns False when one system is unhealthy."""
        # Arrange
        mock_kafka.side_effect = KafkaError("Connection failed")

        mock_qdrant_instance = Mock()
        mock_qdrant_instance.get_collections.return_value = []
        mock_qdrant.return_value = mock_qdrant_instance

        # Act
        result = health_checker.is_healthy()

        # Assert
        assert result is False

    @patch("embedder.health.QdrantClient")
    @patch("embedder.health.KafkaConsumer")
    def test_is_healthy_all_systems_unhealthy(
        self, mock_kafka, mock_qdrant, health_checker
    ):
        """Test is_healthy returns False when all systems are unhealthy."""
        # Arrange
        mock_kafka.side_effect = KafkaError("Connection failed")
        mock_qdrant.side_effect = ResponseHandlingException("Connection failed")

        # Act
        result = health_checker.is_healthy()

        # Assert
        assert result is False

    @patch("embedder.health.QdrantClient")
    @patch("embedder.health.KafkaConsumer")
    def test_check_kafka_uses_correct_timeout(
        self, mock_kafka, mock_qdrant, health_checker
    ):
        """Test Kafka check uses correct timeout values."""
        # Arrange
        mock_kafka_instance = Mock()
        mock_kafka.return_value = mock_kafka_instance

        # Act
        health_checker.check_kafka()

        # Assert
        call_kwargs = mock_kafka.call_args[1]
        assert call_kwargs["request_timeout_ms"] == 5000
        assert call_kwargs["api_version_auto_timeout_ms"] == 5000

    @patch("embedder.health.QdrantClient")
    def test_check_qdrant_uses_correct_timeout(
        self, mock_qdrant, health_checker
    ):
        """Test Qdrant check uses correct timeout value."""
        # Arrange
        mock_qdrant_instance = Mock()
        mock_qdrant.return_value = mock_qdrant_instance

        # Act
        health_checker.check_qdrant()

        # Assert
        call_kwargs = mock_qdrant.call_args
        assert call_kwargs[1]["timeout"] == 5.0


class TestHealthCheckMain:
    """Test suite for health check main function."""

    @patch("embedder.health.Config")
    @patch("embedder.health.HealthChecker")
    def test_main_success_exit_code_0(self, mock_checker_class, mock_config_class):
        """Test main exits with code 0 when healthy."""
        # Arrange
        mock_config = Mock()
        mock_config_class.from_env.return_value = mock_config

        mock_checker = Mock()
        mock_checker.is_healthy.return_value = True
        mock_checker_class.return_value = mock_checker

        # Act & Assert
        from embedder.health import main

        with pytest.raises(SystemExit) as exc_info:
            main()

        assert exc_info.value.code == 0

    @patch("embedder.health.Config")
    @patch("embedder.health.HealthChecker")
    def test_main_unhealthy_exit_code_1(self, mock_checker_class, mock_config_class):
        """Test main exits with code 1 when unhealthy."""
        # Arrange
        mock_config = Mock()
        mock_config_class.from_env.return_value = mock_config

        mock_checker = Mock()
        mock_checker.is_healthy.return_value = False
        mock_checker_class.return_value = mock_checker

        # Act & Assert
        from embedder.health import main

        with pytest.raises(SystemExit) as exc_info:
            main()

        assert exc_info.value.code == 1

    @patch("embedder.health.Config")
    def test_main_exception_exit_code_1(self, mock_config_class):
        """Test main exits with code 1 on exception."""
        # Arrange
        mock_config_class.from_env.side_effect = Exception("Config error")

        # Act & Assert
        from embedder.health import main

        with pytest.raises(SystemExit) as exc_info:
            main()

        assert exc_info.value.code == 1


class TestHealthCheckEdgeCases:
    """Test edge cases and boundary conditions for enhanced coverage."""

    @pytest.fixture
    def config(self):
        """Create mock config."""
        config = Mock(spec=Config)
        config.kafka_brokers = "localhost:9092"
        config.qdrant_url = "http://localhost:6333"
        return config

    @patch("embedder.health.KafkaConsumer")
    def test_kafka_check_with_multiple_brokers(self, mock_consumer_class):
        """Test Kafka health check with multiple broker addresses."""
        # Arrange
        config = Mock(spec=Config)
        config.kafka_brokers = "broker1:9092,broker2:9092,broker3:9092"
        config.qdrant_url = "http://localhost:6333"
        health_checker = HealthChecker(config)

        mock_consumer = Mock()
        mock_consumer.topics.return_value = []
        mock_consumer_class.return_value = mock_consumer

        # Act
        result = health_checker.check_kafka()

        # Assert
        assert result is True
        call_kwargs = mock_consumer_class.call_args[1]
        assert call_kwargs["bootstrap_servers"] == [
            "broker1:9092",
            "broker2:9092",
            "broker3:9092",
        ]

    @patch("embedder.health.QdrantClient")
    def test_qdrant_check_with_ssl_url(self, mock_client_class):
        """Test Qdrant health check with HTTPS URL."""
        # Arrange
        config = Mock(spec=Config)
        config.kafka_brokers = "localhost:9092"
        config.qdrant_url = "https://qdrant.example.com:6333"
        health_checker = HealthChecker(config)

        mock_client = Mock()
        mock_client.get_collections.return_value = []
        mock_client_class.return_value = mock_client

        # Act
        result = health_checker.check_qdrant()

        # Assert
        assert result is True
        assert mock_client_class.call_args[1]["url"] == "https://qdrant.example.com:6333"
