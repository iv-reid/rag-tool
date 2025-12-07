"""Unit tests for Kafka consumer adapter."""
import pytest
from datetime import datetime
from unittest.mock import Mock, MagicMock, patch
import orjson
from kafka.errors import KafkaError

from embedder.adapters.kafka_consumer import KafkaEventConsumer
from embedder.ports.event_consumer import EventConsumerError


class TestKafkaEventConsumer:
    """Test suite for KafkaEventConsumer adapter."""

    @pytest.fixture
    def mock_kafka_client(self):
        """Create mock Kafka client."""
        with patch("embedder.adapters.kafka_consumer.KafkaClient") as mock:
            yield mock

    @pytest.fixture
    def consumer(self, mock_kafka_client):
        """Create KafkaEventConsumer with mocked client."""
        return KafkaEventConsumer(
            brokers="localhost:9092",
            topic="items",
            group_id="test-group",
            auto_commit=False,
        )

    def test_init_success(self, mock_kafka_client):
        """Test successful consumer initialization."""
        # Act
        consumer = KafkaEventConsumer(
            brokers="broker1:9092,broker2:9092",
            topic="test-topic",
            group_id="test-group",
        )

        # Assert
        mock_kafka_client.assert_called_once()
        call_kwargs = mock_kafka_client.call_args[1]
        assert call_kwargs["bootstrap_servers"] == ["broker1:9092", "broker2:9092"]
        assert call_kwargs["group_id"] == "test-group"
        assert call_kwargs["enable_auto_commit"] is False

    def test_init_failure_raises_error(self, mock_kafka_client):
        """Test initialization failure raises EventConsumerError."""
        # Arrange
        mock_kafka_client.side_effect = KafkaError("Connection failed")

        # Act & Assert
        with pytest.raises(EventConsumerError, match="Failed to initialize"):
            KafkaEventConsumer(
                brokers="invalid:9092", topic="test", group_id="group"
            )

    def test_deserialize_event_valid_json(self, consumer):
        """Test deserializing valid JSON event."""
        # Arrange
        event_data = {"event_type": "ItemCreated", "id": "test-123"}
        raw_bytes = orjson.dumps(event_data)

        # Act
        result = consumer._deserialize_event(raw_bytes)

        # Assert
        assert result == event_data
        assert result["event_type"] == "ItemCreated"

    def test_deserialize_event_invalid_json_raises_error(self, consumer):
        """Test deserializing invalid JSON raises JSONDecodeError."""
        # Arrange
        invalid_json = b"{invalid json"

        # Act & Assert
        with pytest.raises(orjson.JSONDecodeError):
            consumer._deserialize_event(invalid_json)

    def test_deserialize_event_with_unicode(self, consumer):
        """Test deserializing event with Unicode characters."""
        # Arrange
        event_data = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "metadata": {"title": "Test 测试 🚀"},
        }
        raw_bytes = orjson.dumps(event_data)

        # Act
        result = consumer._deserialize_event(raw_bytes)

        # Assert
        assert result["metadata"]["title"] == "Test 测试 🚀"

    def test_deserialize_event_empty_bytes(self, consumer):
        """Test deserializing empty bytes raises error."""
        # Act & Assert
        with pytest.raises(orjson.JSONDecodeError):
            consumer._deserialize_event(b"")

    def test_parse_event_valid_data(self, consumer):
        """Test parsing valid event data into domain model."""
        # Arrange
        event_data = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "path": "/content/test",
            "kind": "page",
            "version": 1,
            "ts": "2025-10-19T12:00:00Z",
            "parent_id": "root",
            "metadata": {"title": "Test Page"},
            "data": {"body": "Test content"},
        }

        # Act
        event = consumer._parse_event(event_data)

        # Assert
        assert event.event_type == "ItemCreated"
        assert event.id == "test-123"
        assert event.path == "/content/test"
        assert event.kind == "page"
        assert event.version == 1
        assert event.parent_id == "root"
        assert event.metadata == {"title": "Test Page"}
        assert event.data == {"body": "Test content"}

    def test_parse_event_minimal_data(self, consumer):
        """Test parsing event with minimal required fields."""
        # Arrange
        event_data = {
            "event_type": "ItemDeleted",
            "id": "test-456",
            "path": "/test",
            "kind": "item",
            "ts": "2025-10-19T12:00:00+00:00",
        }

        # Act
        event = consumer._parse_event(event_data)

        # Assert
        assert event.event_type == "ItemDeleted"
        assert event.id == "test-456"
        assert event.version == 1  # Default value
        assert event.parent_id is None
        assert event.metadata == {}
        assert event.data == {}

    def test_parse_event_missing_required_field(self, consumer):
        """Test parsing event with missing required field raises error."""
        # Arrange
        event_data = {
            "event_type": "ItemCreated",
            # Missing 'id'
            "path": "/test",
            "kind": "page",
            "ts": "2025-10-19T12:00:00Z",
        }

        # Act & Assert
        with pytest.raises(KeyError):
            consumer._parse_event(event_data)

    def test_parse_event_invalid_version_type(self, consumer):
        """Test parsing event with invalid version type."""
        # Arrange
        event_data = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "path": "/test",
            "kind": "page",
            "version": "not-an-int",  # Invalid type
            "ts": "2025-10-19T12:00:00Z",
        }

        # Act & Assert
        with pytest.raises(ValueError):
            consumer._parse_event(event_data)

    def test_parse_event_invalid_timestamp_format(self, consumer):
        """Test parsing event with invalid timestamp format."""
        # Arrange
        event_data = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "path": "/test",
            "kind": "page",
            "ts": "invalid-timestamp",
        }

        # Act & Assert
        with pytest.raises(ValueError):
            consumer._parse_event(event_data)

    def test_parse_event_null_metadata_and_data(self, consumer):
        """Test parsing event with null metadata and data fields."""
        # Arrange
        event_data = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "path": "/test",
            "kind": "page",
            "ts": "2025-10-19T12:00:00Z",
            "metadata": None,
            "data": None,
        }

        # Act
        event = consumer._parse_event(event_data)

        # Assert
        assert event.metadata == {}
        assert event.data == {}

    def test_consume_yields_valid_events(self, consumer, mock_kafka_client):
        """Test consume yields valid events from Kafka."""
        # Arrange
        mock_message_1 = Mock()
        mock_message_1.value = {
            "event_type": "ItemCreated",
            "id": "item-1",
            "path": "/test/1",
            "kind": "page",
            "ts": "2025-10-19T12:00:00Z",
        }
        mock_message_1.offset = 100

        mock_message_2 = Mock()
        mock_message_2.value = {
            "event_type": "ItemUpdated",
            "id": "item-2",
            "path": "/test/2",
            "kind": "page",
            "ts": "2025-10-19T12:01:00Z",
        }
        mock_message_2.offset = 101

        consumer._consumer = [mock_message_1, mock_message_2]

        # Act
        events = list(consumer.consume())

        # Assert
        assert len(events) == 2
        assert events[0].event_type == "ItemCreated"
        assert events[0].id == "item-1"
        assert events[1].event_type == "ItemUpdated"
        assert events[1].id == "item-2"

    def test_consume_skips_invalid_events(self, consumer, mock_kafka_client):
        """Test consume skips invalid events and continues processing."""
        # Arrange
        valid_message = Mock()
        valid_message.value = {
            "event_type": "ItemCreated",
            "id": "item-1",
            "path": "/test",
            "kind": "page",
            "ts": "2025-10-19T12:00:00Z",
        }
        valid_message.offset = 100

        invalid_message = Mock()
        invalid_message.value = {"invalid": "no required fields"}
        invalid_message.offset = 101

        consumer._consumer = [invalid_message, valid_message]

        # Act
        events = list(consumer.consume())

        # Assert
        assert len(events) == 1
        assert events[0].id == "item-1"

    def test_consume_kafka_error_raises_event_consumer_error(
        self, consumer, mock_kafka_client
    ):
        """Test consume raises EventConsumerError on Kafka errors."""
        # Arrange
        def raise_kafka_error():
            raise KafkaError("Broker connection lost")

        consumer._consumer = Mock()
        consumer._consumer.__iter__ = lambda self: raise_kafka_error()

        # Act & Assert
        with pytest.raises(EventConsumerError, match="Kafka consumption error"):
            list(consumer.consume())

    def test_commit_success(self, consumer, mock_kafka_client):
        """Test successful offset commit."""
        # Arrange
        consumer._consumer = Mock()

        # Act
        consumer.commit()

        # Assert
        consumer._consumer.commit.assert_called_once()

    def test_commit_failure_raises_error(self, consumer, mock_kafka_client):
        """Test commit failure raises EventConsumerError."""
        # Arrange
        consumer._consumer = Mock()
        consumer._consumer.commit.side_effect = KafkaError("Commit failed")

        # Act & Assert
        with pytest.raises(EventConsumerError, match="Failed to commit offset"):
            consumer.commit()

    def test_close_success(self, consumer, mock_kafka_client):
        """Test successful consumer close."""
        # Arrange
        consumer._consumer = Mock()

        # Act
        consumer.close()

        # Assert
        consumer._consumer.close.assert_called_once()

    def test_close_handles_exceptions_gracefully(self, consumer, mock_kafka_client):
        """Test close handles exceptions without raising."""
        # Arrange
        consumer._consumer = Mock()
        consumer._consumer.close.side_effect = Exception("Close error")

        # Act - should not raise
        consumer.close()

        # Assert
        consumer._consumer.close.assert_called_once()

    def test_consume_handles_type_errors(self, consumer):
        """Test consume handles TypeError from malformed events."""
        # Arrange
        malformed_message = Mock()
        malformed_message.value = {"event_type": "ItemCreated", "ts": 12345}  # Wrong type
        malformed_message.offset = 100

        consumer._consumer = [malformed_message]

        # Act
        events = list(consumer.consume())

        # Assert - should skip malformed event
        assert len(events) == 0

    def test_deserialize_event_with_null_bytes(self, consumer):
        """Test deserializing event with null bytes (security test)."""
        # Arrange
        malicious_data = b'{"event_type":"ItemCreated\x00DROP TABLE items"}'

        # Act
        result = consumer._deserialize_event(malicious_data)

        # Assert - orjson handles null bytes, but they're preserved
        assert "\x00" in result["event_type"]

    def test_parse_event_with_extremely_long_strings(self, consumer):
        """Test parsing event with extremely long field values (boundary test)."""
        # Arrange
        event_data = {
            "event_type": "ItemCreated",
            "id": "x" * 100000,  # 100k chars
            "path": "/test",
            "kind": "page",
            "ts": "2025-10-19T12:00:00Z",
        }

        # Act
        event = consumer._parse_event(event_data)

        # Assert - should handle long strings
        assert len(event.id) == 100000
