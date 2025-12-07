"""
Unit tests for PubSubEventBus adapter.

Tests Pub/Sub event bus functionality with mocked GCP clients.
"""
import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from concurrent.futures import TimeoutError as FuturesTimeoutError

from libs.gcp_adapters.pubsub_eventbus import PubSubEventBus


class TestPubSubEventBus:
    """Test PubSubEventBus adapter."""

    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.PublisherClient")
    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.SubscriberClient")
    def test_initialization(
        self,
        mock_subscriber_class,
        mock_publisher_class,
        mock_gcp_project_id,
    ):
        """Test PubSubEventBus initialization."""
        bus = PubSubEventBus(project_id=mock_gcp_project_id)

        assert bus.project_id == mock_gcp_project_id
        assert bus.timeout == 10.0
        assert bus.max_messages == 100
        mock_publisher_class.assert_called_once()
        mock_subscriber_class.assert_called_once()

    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.PublisherClient")
    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.SubscriberClient")
    async def test_publish_success(
        self,
        mock_subscriber_class,
        mock_publisher_class,
        mock_gcp_project_id,
        sample_event_envelope,
    ):
        """Test successful event publish."""
        # Setup mock publisher
        mock_publisher = Mock()
        mock_publisher.topic_path = Mock(
            return_value="projects/test-project/topics/domain-events"
        )

        future = Mock()
        future.result = Mock(return_value="msg-123")
        mock_publisher.publish = Mock(return_value=future)

        mock_publisher_class.return_value = mock_publisher

        # Publish event
        bus = PubSubEventBus(project_id=mock_gcp_project_id)
        message_id = await bus.publish("domain-events", sample_event_envelope)

        # Verify
        assert message_id == "msg-123"
        mock_publisher.publish.assert_called_once()

        # Check published message
        call_args = mock_publisher.publish.call_args
        topic_path = call_args[0][0]
        message_data = call_args[0][1]

        assert "domain-events" in topic_path

        # Verify message data
        event_dict = json.loads(message_data.decode("utf-8"))
        assert event_dict["event_id"] == sample_event_envelope.event_id
        assert event_dict["type"] == sample_event_envelope.type

    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.PublisherClient")
    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.SubscriberClient")
    async def test_publish_with_ordering_key(
        self,
        mock_subscriber_class,
        mock_publisher_class,
        mock_gcp_project_id,
        sample_event_envelope,
    ):
        """Test publish with custom ordering key."""
        mock_publisher = Mock()
        mock_publisher.topic_path = Mock(return_value="projects/test/topics/test")

        future = Mock()
        future.result = Mock(return_value="msg-456")
        mock_publisher.publish = Mock(return_value=future)

        mock_publisher_class.return_value = mock_publisher

        bus = PubSubEventBus(project_id=mock_gcp_project_id)
        await bus.publish(
            "domain-events",
            sample_event_envelope,
            ordering_key="custom-key-123",
        )

        # Verify ordering key was passed
        call_kwargs = mock_publisher.publish.call_args[1]
        assert call_kwargs["ordering_key"] == "custom-key-123"

    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.PublisherClient")
    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.SubscriberClient")
    async def test_publish_timeout(
        self,
        mock_subscriber_class,
        mock_publisher_class,
        mock_gcp_project_id,
        sample_event_envelope,
    ):
        """Test publish timeout handling."""
        mock_publisher = Mock()
        mock_publisher.topic_path = Mock(return_value="projects/test/topics/test")

        # Simulate timeout
        future = Mock()
        future.result = Mock(side_effect=FuturesTimeoutError())
        mock_publisher.publish = Mock(return_value=future)

        mock_publisher_class.return_value = mock_publisher

        bus = PubSubEventBus(project_id=mock_gcp_project_id)

        with pytest.raises(FuturesTimeoutError):
            await bus.publish("domain-events", sample_event_envelope)

    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.PublisherClient")
    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.SubscriberClient")
    def test_subscribe(
        self,
        mock_subscriber_class,
        mock_publisher_class,
        mock_gcp_project_id,
        sample_event_envelope,
    ):
        """Test subscription to Pub/Sub."""
        # Setup mock subscriber
        mock_subscriber = Mock()
        mock_subscriber.subscription_path = Mock(
            return_value="projects/test/subscriptions/test-sub"
        )
        mock_subscriber.subscribe = Mock(return_value=Mock())

        mock_subscriber_class.return_value = mock_subscriber

        # Create callback
        received_events = []

        def callback(event):
            received_events.append(event)

        bus = PubSubEventBus(project_id=mock_gcp_project_id)
        future = bus.subscribe("test-subscription", callback)

        # Verify subscription started
        mock_subscriber.subscribe.assert_called_once()
        assert future is not None

    @patch("libs.gcp_adapters.pubsub_eventbus.EventEnvelope")
    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.PublisherClient")
    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.SubscriberClient")
    def test_pull_once(
        self,
        mock_subscriber_class,
        mock_publisher_class,
        mock_event_envelope_class,
        mock_gcp_project_id,
    ):
        """Test synchronous pull."""
        from tests.libs.gcp_adapters.conftest import sample_event_dict

        # Setup mock subscriber
        mock_subscriber = Mock()
        mock_subscriber.subscription_path = Mock(
            return_value="projects/test/subscriptions/test-sub"
        )

        # Mock received message
        event_dict = sample_event_dict()
        received_message = Mock()
        received_message.message.data = json.dumps(event_dict).encode("utf-8")
        received_message.message.message_id = "msg-789"
        received_message.ack_id = "ack-789"

        pull_response = Mock()
        pull_response.received_messages = [received_message]

        mock_subscriber.pull = Mock(return_value=pull_response)
        mock_subscriber.acknowledge = Mock()

        mock_subscriber_class.return_value = mock_subscriber

        # Mock EventEnvelope validation to return a mock event
        mock_event = Mock()
        mock_event.event_id = event_dict["event_id"]
        mock_event.type = event_dict["type"]
        mock_event_envelope_class.model_validate = Mock(return_value=mock_event)

        # Pull events
        bus = PubSubEventBus(project_id=mock_gcp_project_id)
        events = bus.pull_once("test-subscription", max_messages=10)

        # Verify
        assert len(events) == 1
        assert events[0].event_id == event_dict["event_id"]
        assert events[0].type == event_dict["type"]

        # Verify EventEnvelope.model_validate was called with event_dict
        mock_event_envelope_class.model_validate.assert_called_once_with(event_dict)

        # Verify acknowledgment
        mock_subscriber.acknowledge.assert_called_once()

    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.PublisherClient")
    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.SubscriberClient")
    def test_close(
        self,
        mock_subscriber_class,
        mock_publisher_class,
        mock_gcp_project_id,
    ):
        """Test closing event bus."""
        bus = PubSubEventBus(project_id=mock_gcp_project_id)

        # Add mock subscription
        mock_future = Mock()
        mock_future.cancel = Mock()
        bus._subscriptions["test-sub"] = mock_future

        # Close
        bus.close()

        # Verify subscription was cancelled
        mock_future.cancel.assert_called_once()
        assert len(bus._subscriptions) == 0

    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.PublisherClient")
    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.SubscriberClient")
    def test_context_manager(
        self,
        mock_subscriber_class,
        mock_publisher_class,
        mock_gcp_project_id,
    ):
        """Test context manager support."""
        with PubSubEventBus(project_id=mock_gcp_project_id) as bus:
            assert bus.project_id == mock_gcp_project_id

        # Verify cleanup happened (implicitly through __exit__)

    def test_initialization_without_project_id(self, monkeypatch):
        """Test initialization fails without project ID."""
        monkeypatch.delenv("GCP_PROJECT_ID", raising=False)

        with pytest.raises(ValueError, match="GCP_PROJECT_ID must be set"):
            PubSubEventBus(project_id=None)

    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.PublisherClient")
    @patch("libs.gcp_adapters.pubsub_eventbus.pubsub_v1.SubscriberClient")
    async def test_publish_message_attributes(
        self,
        mock_subscriber_class,
        mock_publisher_class,
        mock_gcp_project_id,
        sample_event_envelope,
    ):
        """Test that event metadata is included as message attributes."""
        mock_publisher = Mock()
        mock_publisher.topic_path = Mock(return_value="projects/test/topics/test")

        future = Mock()
        future.result = Mock(return_value="msg-123")
        mock_publisher.publish = Mock(return_value=future)

        mock_publisher_class.return_value = mock_publisher

        bus = PubSubEventBus(project_id=mock_gcp_project_id)
        await bus.publish("domain-events", sample_event_envelope)

        # Verify attributes
        call_kwargs = mock_publisher.publish.call_args[1]
        assert call_kwargs["event_type"] == "account.created"
        assert call_kwargs["aggregate_type"] == "Account"
        assert call_kwargs["aggregate_id"] == "acc-123"
        assert call_kwargs["account_id"] == "acc-123"
        assert call_kwargs["privacy_level"] == "INTERNAL"
