"""
Notification Service for Saga workflows.

Provides abstraction for sending notifications via multiple channels:
- Email (SMTP)
- Slack (Webhook)
- Extensible for other providers
"""

import structlog
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from email.message import EmailMessage
import aiosmtplib
import httpx

logger = structlog.get_logger()


@dataclass
class NotificationConfig:
    """Configuration for notification providers."""

    # Email settings
    email_enabled: bool = False
    smtp_host: str = "localhost"
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    from_address: str = "noreply@example.com"
    use_tls: bool = True

    # Slack settings
    slack_enabled: bool = False
    slack_webhook_url: str = ""

    # General settings
    timeout_seconds: int = 10


class NotificationProvider(ABC):
    """Abstract base class for notification providers."""

    @abstractmethod
    async def send(self, notification_data: Dict[str, Any]) -> bool:
        """
        Send notification.

        Args:
            notification_data: Notification details including:
                - notification_id: str
                - type: str
                - recipients: List[str]
                - subject: str
                - message: str
                - sent_at: str (ISO datetime)

        Returns:
            True if successful, False otherwise
        """
        pass


class EmailNotificationProvider(NotificationProvider):
    """Email notification provider using SMTP."""

    def __init__(self, config: NotificationConfig):
        self.config = config

    async def send(self, notification_data: Dict[str, Any]) -> bool:
        """Send email notification."""
        try:
            recipients = notification_data.get("recipients", [])
            subject = notification_data.get("subject", "Notification")
            message = notification_data.get("message", "")
            notification_id = notification_data.get("notification_id", "unknown")

            if not recipients:
                logger.warning(
                    "email_notification.no_recipients",
                    notification_id=notification_id,
                )
                return False

            # Create email message
            msg = EmailMessage()
            msg["From"] = self.config.from_address
            msg["To"] = ", ".join(recipients)
            msg["Subject"] = subject
            msg.set_content(message)

            # Add metadata headers
            msg["X-Notification-ID"] = notification_id
            msg["X-Notification-Type"] = notification_data.get("type", "unknown")

            # Send via SMTP
            async with aiosmtplib.SMTP(
                hostname=self.config.smtp_host,
                port=self.config.smtp_port,
                timeout=self.config.timeout_seconds,
            ) as smtp:
                if self.config.use_tls:
                    await smtp.starttls()

                if self.config.smtp_user and self.config.smtp_password:
                    await smtp.login(self.config.smtp_user, self.config.smtp_password)

                await smtp.send_message(msg)

            logger.info(
                "email_notification.sent",
                notification_id=notification_id,
                recipients=recipients,
                subject=subject,
            )

            return True

        except Exception as e:
            logger.error(
                "email_notification.failed",
                notification_id=notification_data.get("notification_id", "unknown"),
                error=str(e),
                exc_info=True,
            )
            return False


class SlackNotificationProvider(NotificationProvider):
    """Slack notification provider using webhooks."""

    def __init__(self, config: NotificationConfig):
        self.config = config

    async def send(self, notification_data: Dict[str, Any]) -> bool:
        """Send Slack notification."""
        try:
            subject = notification_data.get("subject", "Notification")
            message = notification_data.get("message", "")
            notification_id = notification_data.get("notification_id", "unknown")
            notification_type = notification_data.get("type", "unknown")

            # Build Slack message payload
            payload = {
                "blocks": [
                    {
                        "type": "header",
                        "text": {
                            "type": "plain_text",
                            "text": subject,
                        },
                    },
                    {
                        "type": "section",
                        "text": {
                            "type": "mrkdwn",
                            "text": message,
                        },
                    },
                    {
                        "type": "context",
                        "elements": [
                            {
                                "type": "mrkdwn",
                                "text": f"*Type:* {notification_type} | *ID:* {notification_id[:8]}...",
                            }
                        ],
                    },
                ]
            }

            # Send to Slack webhook
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                response = await client.post(
                    self.config.slack_webhook_url,
                    json=payload,
                )

                if response.status_code == 200:
                    logger.info(
                        "slack_notification.sent",
                        notification_id=notification_id,
                        subject=subject,
                    )
                    return True
                else:
                    logger.warning(
                        "slack_notification.failed",
                        notification_id=notification_id,
                        status_code=response.status_code,
                        response=response.text,
                    )
                    return False

        except Exception as e:
            logger.error(
                "slack_notification.failed",
                notification_id=notification_data.get("notification_id", "unknown"),
                error=str(e),
                exc_info=True,
            )
            return False


class CompositeNotificationProvider(NotificationProvider):
    """Composite provider that sends via multiple channels."""

    def __init__(self, providers: List[NotificationProvider]):
        self.providers = providers

    async def send(self, notification_data: Dict[str, Any]) -> bool:
        """Send notification via all providers."""
        results = []
        for provider in self.providers:
            try:
                result = await provider.send(notification_data)
                results.append(result)
            except Exception as e:
                logger.error(
                    "composite_notification.provider_error",
                    provider=provider.__class__.__name__,
                    error=str(e),
                )
                results.append(False)

        # Return True if at least one provider succeeded
        return any(results)


class NotificationService:
    """Factory for creating notification services."""

    @staticmethod
    def create(config: NotificationConfig) -> Optional[NotificationProvider]:
        """
        Create notification provider based on configuration.

        Args:
            config: Notification configuration

        Returns:
            NotificationProvider instance or None if no providers enabled
        """
        providers: List[NotificationProvider] = []

        if config.email_enabled:
            providers.append(EmailNotificationProvider(config))
            logger.info("notification_service.email_enabled")

        if config.slack_enabled:
            providers.append(SlackNotificationProvider(config))
            logger.info("notification_service.slack_enabled")

        if not providers:
            logger.warning("notification_service.no_providers_enabled")
            return None

        if len(providers) == 1:
            return providers[0]

        return CompositeNotificationProvider(providers)


__all__ = [
    "NotificationService",
    "NotificationConfig",
    "NotificationProvider",
    "EmailNotificationProvider",
    "SlackNotificationProvider",
    "CompositeNotificationProvider",
]
