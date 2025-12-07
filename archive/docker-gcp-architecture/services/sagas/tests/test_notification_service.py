"""
Tests for notification service.

Following TDD: Write failing tests first, then implement.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timezone
from uuid import uuid4

from services.sagas.notification_service import (
    NotificationService,
    NotificationConfig,
    EmailNotificationProvider,
    SlackNotificationProvider,
    CompositeNotificationProvider,
)


class TestNotificationService:
    """Test notification service abstraction."""

    @pytest.mark.asyncio
    async def test_send_notification_with_email_provider(self):
        """Test sending notification via email provider."""
        # Arrange
        config = NotificationConfig(
            email_enabled=True,
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_user="test@example.com",
            smtp_password="password",
            from_address="noreply@example.com",
        )
        provider = EmailNotificationProvider(config)

        notification_data = {
            "notification_id": f"ntf_{uuid4().hex}",
            "type": "project_started",
            "recipients": ["team@example.com"],
            "subject": "New Project Started",
            "message": "A new project has been created",
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }

        # Mock SMTP
        with patch("services.sagas.notification_service.aiosmtplib.SMTP") as mock_smtp:
            mock_smtp_instance = AsyncMock()
            mock_smtp.return_value.__aenter__.return_value = mock_smtp_instance

            # Act
            result = await provider.send(notification_data)

            # Assert
            assert result is True
            mock_smtp_instance.send_message.assert_called_once()

    @pytest.mark.asyncio
    async def test_send_notification_with_slack_provider(self):
        """Test sending notification via Slack provider."""
        # Arrange
        config = NotificationConfig(
            slack_enabled=True,
            slack_webhook_url="https://hooks.slack.com/services/TEST/WEBHOOK",
        )
        provider = SlackNotificationProvider(config)

        notification_data = {
            "notification_id": f"ntf_{uuid4().hex}",
            "type": "deliverable_submitted",
            "recipients": ["#general"],
            "subject": "Deliverable Ready",
            "message": "A deliverable has been submitted for review",
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }

        # Mock httpx
        with patch("services.sagas.notification_service.httpx.AsyncClient") as mock_client:
            mock_client_instance = AsyncMock()
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            mock_response = Mock()
            mock_response.status_code = 200
            mock_client_instance.post.return_value = mock_response

            # Act
            result = await provider.send(notification_data)

            # Assert
            assert result is True
            mock_client_instance.post.assert_called_once()

    @pytest.mark.asyncio
    async def test_composite_provider_sends_to_all(self):
        """Test composite provider sends to all enabled providers."""
        # Arrange
        email_provider = Mock()
        email_provider.send = AsyncMock(return_value=True)

        slack_provider = Mock()
        slack_provider.send = AsyncMock(return_value=True)

        composite = CompositeNotificationProvider([email_provider, slack_provider])

        notification_data = {
            "notification_id": f"ntf_{uuid4().hex}",
            "type": "project_canceled",
            "recipients": ["team@example.com"],
            "subject": "Project Canceled",
            "message": "Project creation was rolled back",
        }

        # Act
        result = await composite.send(notification_data)

        # Assert
        assert result is True
        email_provider.send.assert_called_once_with(notification_data)
        slack_provider.send.assert_called_once_with(notification_data)

    @pytest.mark.asyncio
    async def test_notification_service_factory(self):
        """Test notification service factory creates correct providers."""
        # Arrange
        config = NotificationConfig(
            email_enabled=True,
            slack_enabled=True,
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_user="test@example.com",
            smtp_password="password",
            from_address="noreply@example.com",
            slack_webhook_url="https://hooks.slack.com/services/TEST",
        )

        # Act
        service = NotificationService.create(config)

        # Assert
        assert isinstance(service, CompositeNotificationProvider)
        assert len(service.providers) == 2

    @pytest.mark.asyncio
    async def test_email_provider_handles_multiple_recipients(self):
        """Test email provider sends to multiple recipients."""
        # Arrange
        config = NotificationConfig(
            email_enabled=True,
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_user="test@example.com",
            smtp_password="password",
            from_address="noreply@example.com",
        )
        provider = EmailNotificationProvider(config)

        notification_data = {
            "notification_id": f"ntf_{uuid4().hex}",
            "type": "deliverable_approved",
            "recipients": ["pm@example.com", "team@example.com", "client@example.com"],
            "subject": "Deliverable Approved",
            "message": "The deliverable has been approved",
        }

        # Mock SMTP
        with patch("services.sagas.notification_service.aiosmtplib.SMTP") as mock_smtp:
            mock_smtp_instance = AsyncMock()
            mock_smtp.return_value.__aenter__.return_value = mock_smtp_instance

            # Act
            result = await provider.send(notification_data)

            # Assert
            assert result is True
            assert mock_smtp_instance.send_message.call_count == 1

    @pytest.mark.asyncio
    async def test_notification_service_handles_disabled_providers(self):
        """Test notification service with all providers disabled returns None."""
        # Arrange
        config = NotificationConfig(
            email_enabled=False,
            slack_enabled=False,
        )

        # Act
        service = NotificationService.create(config)

        # Assert
        assert service is None

    @pytest.mark.asyncio
    async def test_email_provider_error_handling(self):
        """Test email provider handles errors gracefully."""
        # Arrange
        config = NotificationConfig(
            email_enabled=True,
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_user="test@example.com",
            smtp_password="password",
            from_address="noreply@example.com",
        )
        provider = EmailNotificationProvider(config)

        notification_data = {
            "notification_id": f"ntf_{uuid4().hex}",
            "type": "test",
            "recipients": ["test@example.com"],
            "subject": "Test",
            "message": "Test message",
        }

        # Mock SMTP to raise exception
        with patch("services.sagas.notification_service.aiosmtplib.SMTP") as mock_smtp:
            mock_smtp.return_value.__aenter__.side_effect = Exception("SMTP connection failed")

            # Act
            result = await provider.send(notification_data)

            # Assert
            assert result is False

    @pytest.mark.asyncio
    async def test_slack_provider_error_handling(self):
        """Test Slack provider handles errors gracefully."""
        # Arrange
        config = NotificationConfig(
            slack_enabled=True,
            slack_webhook_url="https://hooks.slack.com/services/INVALID",
        )
        provider = SlackNotificationProvider(config)

        notification_data = {
            "notification_id": f"ntf_{uuid4().hex}",
            "type": "test",
            "recipients": ["#general"],
            "subject": "Test",
            "message": "Test message",
        }

        # Mock httpx to raise exception
        with patch("services.sagas.notification_service.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.side_effect = Exception("HTTP request failed")

            # Act
            result = await provider.send(notification_data)

            # Assert
            assert result is False

    @pytest.mark.asyncio
    async def test_composite_provider_continues_on_partial_failure(self):
        """Test composite provider continues even if one provider fails."""
        # Arrange
        email_provider = Mock()
        email_provider.send = AsyncMock(return_value=False)  # Fails

        slack_provider = Mock()
        slack_provider.send = AsyncMock(return_value=True)  # Succeeds

        composite = CompositeNotificationProvider([email_provider, slack_provider])

        notification_data = {
            "notification_id": f"ntf_{uuid4().hex}",
            "type": "test",
            "recipients": ["test@example.com"],
            "subject": "Test",
            "message": "Test message",
        }

        # Act
        result = await composite.send(notification_data)

        # Assert
        # Should return True because at least one provider succeeded
        assert result is True
        email_provider.send.assert_called_once()
        slack_provider.send.assert_called_once()
