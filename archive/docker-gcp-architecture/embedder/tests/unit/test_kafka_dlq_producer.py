"""Unit tests for Kafka DLQ producer adapter."""
import pytest
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch, ANY
from kafka.errors import KafkaError

from embedder.adapters.kafka_dlq_producer import KafkaDLQProducer
from embedder.ports.dlq_producer import DLQProducerError


class TestKafkaDLQProducer:
    """Test suite for KafkaDLQProducer adapter."""

    @pytest.fixture
    def mock_kafka_producer(self):
        """Create mock Kafka producer."""
        with patch("embedder.adapters.kafka_dlq_producer.KafkaProducer") as mock:
            yield mock

    @pytest.fixture
    def dlq_producer(self, mock_kafka_producer):
        """Create KafkaDLQProducer with mocked producer."""
        return KafkaDLQProducer(
            brokers="localhost:9092", dlq_topic="test-dlq"
        )

    def test_init_success(self, mock_kafka_producer):
        """Test successful DLQ producer initialization."""
        # Act
        producer = KafkaDLQProducer(
            brokers="broker1:9092,broker2:9092", dlq_topic="items-dlq"
        )

        # Assert
        mock_kafka_producer.assert_called_once()
        call_kwargs = mock_kafka_producer.call_args[1]
        assert call_kwargs["bootstrap_servers"] == ["broker1:9092", "broker2:9092"]

    def test_init_failure_raises_error(self, mock_kafka_producer):
        """Test initialization failure raises DLQProducerError."""
        # Arrange
        mock_kafka_producer.side_effect = KafkaError("Connection failed")

        # Act & Assert
        with pytest.raises(DLQProducerError, match="Failed to initialize"):
            KafkaDLQProducer(brokers="invalid:9092", dlq_topic="dlq")

    def test_send_success(self, dlq_producer):
        """Test successful DLQ event send."""
        # Arrange
        event = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "path": "/test",
            "kind": "page",
        }
        error = "Vector store connection failed"
        retry_count = 3

        mock_future = Mock()
        dlq_producer._producer.send.return_value = mock_future

        # Act
        dlq_producer.send(event, error, retry_count)

        # Assert
        dlq_producer._producer.send.assert_called_once()
        call_args = dlq_producer._producer.send.call_args
        assert call_args[0][0] == "test-dlq"

        dlq_event = call_args[1]["value"]
        assert dlq_event["original_event"] == event
        assert dlq_event["error"] == error
        assert dlq_event["retry_count"] == 3
        assert "failed_at" in dlq_event
        mock_future.get.assert_called_once_with(timeout=10)

    @patch("embedder.adapters.kafka_dlq_producer.datetime")
    def test_send_includes_timestamp(self, mock_datetime, dlq_producer):
        """Test DLQ event includes failed_at timestamp."""
        # Arrange
        mock_now = datetime(2025, 10, 19, 12, 30, 45)
        mock_datetime.utcnow.return_value = mock_now

        event = {"id": "test-1"}
        mock_future = Mock()
        dlq_producer._producer.send.return_value = mock_future

        # Act
        dlq_producer.send(event, "Error", 1)

        # Assert
        call_args = dlq_producer._producer.send.call_args
        dlq_event = call_args[1]["value"]
        assert dlq_event["failed_at"] == "2025-10-19T12:30:45"

    def test_send_failure_raises_error(self, dlq_producer):
        """Test send failure raises DLQProducerError."""
        # Arrange
        event = {"id": "test-1"}
        dlq_producer._producer.send.side_effect = KafkaError("Send failed")

        # Act & Assert
        with pytest.raises(DLQProducerError, match="Failed to send event to DLQ"):
            dlq_producer.send(event, "Error", 1)

    def test_send_timeout_raises_error(self, dlq_producer):
        """Test send timeout raises DLQProducerError."""
        # Arrange
        event = {"id": "test-1"}
        mock_future = Mock()
        mock_future.get.side_effect = KafkaError("Timeout")
        dlq_producer._producer.send.return_value = mock_future

        # Act & Assert
        with pytest.raises(DLQProducerError, match="Failed to send event to DLQ"):
            dlq_producer.send(event, "Error", 1)

    def test_send_with_complex_event_data(self, dlq_producer):
        """Test sending event with complex nested data."""
        # Arrange
        event = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "metadata": {"title": "Test", "tags": ["tag1", "tag2"]},
            "data": {
                "body": "Long text content",
                "nested": {"deep": {"value": 123}},
            },
        }
        mock_future = Mock()
        dlq_producer._producer.send.return_value = mock_future

        # Act
        dlq_producer.send(event, "Processing error", 2)

        # Assert
        call_args = dlq_producer._producer.send.call_args
        dlq_event = call_args[1]["value"]
        assert dlq_event["original_event"]["metadata"]["tags"] == ["tag1", "tag2"]
        assert dlq_event["original_event"]["data"]["nested"]["deep"]["value"] == 123

    def test_send_with_unicode_in_error_message(self, dlq_producer):
        """Test sending with Unicode characters in error message."""
        # Arrange
        event = {"id": "test-1"}
        error = "失败: Connection timeout 🚨"
        mock_future = Mock()
        dlq_producer._producer.send.return_value = mock_future

        # Act
        dlq_producer.send(event, error, 1)

        # Assert
        call_args = dlq_producer._producer.send.call_args
        dlq_event = call_args[1]["value"]
        assert dlq_event["error"] == "失败: Connection timeout 🚨"

    def test_send_with_zero_retry_count(self, dlq_producer):
        """Test sending event with zero retry count."""
        # Arrange
        event = {"id": "test-1"}
        mock_future = Mock()
        dlq_producer._producer.send.return_value = mock_future

        # Act
        dlq_producer.send(event, "Immediate failure", 0)

        # Assert
        call_args = dlq_producer._producer.send.call_args
        dlq_event = call_args[1]["value"]
        assert dlq_event["retry_count"] == 0

    def test_send_with_extremely_long_error_message(self, dlq_producer):
        """Test sending event with extremely long error message (boundary test)."""
        # Arrange
        event = {"id": "test-1"}
        error = "Error: " + "x" * 100000  # 100k chars
        mock_future = Mock()
        dlq_producer._producer.send.return_value = mock_future

        # Act
        dlq_producer.send(event, error, 1)

        # Assert
        call_args = dlq_producer._producer.send.call_args
        dlq_event = call_args[1]["value"]
        assert len(dlq_event["error"]) == 100007

    def test_close_success(self, dlq_producer):
        """Test successful producer close."""
        # Act
        dlq_producer.close()

        # Assert
        dlq_producer._producer.flush.assert_called_once()
        dlq_producer._producer.close.assert_called_once()

    def test_close_flushes_before_closing(self, dlq_producer):
        """Test close flushes pending messages before closing."""
        # Arrange
        call_order = []
        dlq_producer._producer.flush.side_effect = lambda: call_order.append("flush")
        dlq_producer._producer.close.side_effect = lambda: call_order.append("close")

        # Act
        dlq_producer.close()

        # Assert - flush should be called before close
        assert call_order == ["flush", "close"]

    def test_close_handles_flush_exception_gracefully(self, dlq_producer):
        """Test close handles flush exception without raising."""
        # Arrange
        dlq_producer._producer.flush.side_effect = Exception("Flush error")

        # Act - should not raise
        dlq_producer.close()

        # Assert
        dlq_producer._producer.flush.assert_called_once()

    def test_close_handles_close_exception_gracefully(self, dlq_producer):
        """Test close handles close exception without raising."""
        # Arrange
        dlq_producer._producer.close.side_effect = Exception("Close error")

        # Act - should not raise
        dlq_producer.close()

        # Assert
        dlq_producer._producer.close.assert_called_once()

    def test_send_preserves_event_structure(self, dlq_producer):
        """Test send preserves original event structure in DLQ."""
        # Arrange
        original_event = {
            "event_type": "ItemUpdated",
            "id": "item-456",
            "path": "/content/test",
            "kind": "page",
            "version": 2,
            "ts": "2025-10-19T12:00:00Z",
            "metadata": {"title": "Updated"},
            "data": {"body": "New content"},
        }
        mock_future = Mock()
        dlq_producer._producer.send.return_value = mock_future

        # Act
        dlq_producer.send(original_event, "Error", 1)

        # Assert
        call_args = dlq_producer._producer.send.call_args
        dlq_event = call_args[1]["value"]
        assert dlq_event["original_event"] == original_event
        # Verify no fields were added/removed from original event
        assert set(dlq_event["original_event"].keys()) == set(original_event.keys())

    def test_send_with_null_values_in_event(self, dlq_producer):
        """Test sending event with null values."""
        # Arrange
        event = {
            "id": "test-1",
            "metadata": None,
            "data": None,
            "parent_id": None,
        }
        mock_future = Mock()
        dlq_producer._producer.send.return_value = mock_future

        # Act
        dlq_producer.send(event, "Error", 1)

        # Assert
        call_args = dlq_producer._producer.send.call_args
        dlq_event = call_args[1]["value"]
        assert dlq_event["original_event"]["metadata"] is None

    def test_send_verifies_serialization_callable(self, mock_kafka_producer):
        """Test producer is initialized with serialization function."""
        # Act
        KafkaDLQProducer(brokers="localhost:9092", dlq_topic="dlq")

        # Assert
        call_kwargs = mock_kafka_producer.call_args[1]
        assert "value_serializer" in call_kwargs
        assert callable(call_kwargs["value_serializer"])
