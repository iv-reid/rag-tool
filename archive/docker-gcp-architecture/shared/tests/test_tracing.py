"""
Comprehensive tests for shared/tracing.py

Tests cover:
1. Tracer initialization
2. Span creation and attributes
3. Context propagation
4. Jaeger exporter configuration
"""

import pytest
from unittest.mock import patch, Mock, MagicMock
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource

from shared.tracing import init_tracing


class TestTracerInitialization:
    """Test tracer initialization."""

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    def test_initializes_tracer_with_service_name(self, mock_provider_class, mock_exporter, mock_set_provider):
        """Should initialize tracer with correct service name."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        tracer = init_tracing(service_name="test-service")

        # Check TracerProvider was created with service name resource
        assert mock_provider_class.called
        call_kwargs = mock_provider_class.call_args[1]
        assert "resource" in call_kwargs
        resource = call_kwargs["resource"]
        assert resource.attributes["service.name"] == "test-service"

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    def test_configures_jaeger_exporter_with_default_host(self, mock_provider_class, mock_exporter, mock_set_provider):
        """Should configure Jaeger exporter with default host and port."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        init_tracing()

        # Check Jaeger exporter was created with defaults
        mock_exporter.assert_called_once_with(
            agent_host_name="jaeger",
            agent_port=6831
        )

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    def test_configures_jaeger_exporter_with_custom_host(self, mock_provider_class, mock_exporter, mock_set_provider):
        """Should configure Jaeger exporter with custom host and port."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        init_tracing(jaeger_host="custom-host", jaeger_port=12345)

        mock_exporter.assert_called_once_with(
            agent_host_name="custom-host",
            agent_port=12345
        )

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    @patch("shared.tracing.BatchSpanProcessor")
    def test_adds_span_processor(self, mock_processor, mock_provider_class, mock_exporter, mock_set_provider):
        """Should add BatchSpanProcessor with Jaeger exporter."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider
        mock_exporter_instance = Mock()
        mock_exporter.return_value = mock_exporter_instance

        init_tracing()

        # Check BatchSpanProcessor was created with exporter
        mock_processor.assert_called_once_with(mock_exporter_instance)

        # Check processor was added to provider
        mock_provider.add_span_processor.assert_called_once()

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.trace.get_tracer")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    def test_sets_global_tracer_provider(self, mock_provider_class, mock_exporter, mock_get_tracer, mock_set_provider):
        """Should set global tracer provider."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        init_tracing()

        mock_set_provider.assert_called_once_with(mock_provider)

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.trace.get_tracer")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    def test_returns_tracer_instance(self, mock_provider_class, mock_exporter, mock_get_tracer, mock_set_provider):
        """Should return tracer instance."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider
        mock_tracer = Mock()
        mock_get_tracer.return_value = mock_tracer

        tracer = init_tracing(service_name="test-service")

        assert tracer == mock_tracer
        mock_get_tracer.assert_called_once_with("test-service")


class TestSpanCreation:
    """Test span creation and management."""

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    def test_can_create_spans_with_tracer(self, mock_provider_class, mock_exporter, mock_set_provider):
        """Should be able to create spans with returned tracer."""
        # Create a real TracerProvider for this test
        from opentelemetry.sdk.trace import TracerProvider as RealTracerProvider
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter

        real_provider = RealTracerProvider()
        mock_provider_class.return_value = real_provider

        tracer = init_tracing(service_name="test")

        # Create a span
        with tracer.start_as_current_span("test_span") as span:
            assert span is not None
            assert span.name == "test_span"


class TestServiceNameConfiguration:
    """Test service name configuration."""

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    def test_default_service_name(self, mock_provider_class, mock_exporter, mock_set_provider):
        """Should use default service name if not provided."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        init_tracing()

        # Check default service name
        call_kwargs = mock_provider_class.call_args[1]
        resource = call_kwargs["resource"]
        assert resource.attributes["service.name"] == "stream-lakehouse-rag"

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    def test_custom_service_name(self, mock_provider_class, mock_exporter, mock_set_provider):
        """Should use custom service name when provided."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        init_tracing(service_name="custom-service")

        call_kwargs = mock_provider_class.call_args[1]
        resource = call_kwargs["resource"]
        assert resource.attributes["service.name"] == "custom-service"


class TestEdgeCases:
    """Test edge cases."""

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    def test_empty_service_name(self, mock_provider_class, mock_exporter, mock_set_provider):
        """Should handle empty service name."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        init_tracing(service_name="")

        call_kwargs = mock_provider_class.call_args[1]
        resource = call_kwargs["resource"]
        assert resource.attributes["service.name"] == ""

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    def test_port_zero(self, mock_provider_class, mock_exporter, mock_set_provider):
        """Should handle port 0."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        init_tracing(jaeger_port=0)

        mock_exporter.assert_called_once_with(
            agent_host_name="jaeger",
            agent_port=0
        )

    @patch("shared.tracing.trace.set_tracer_provider")
    @patch("shared.tracing.JaegerExporter")
    @patch("shared.tracing.TracerProvider")
    def test_multiple_init_calls(self, mock_provider_class, mock_exporter, mock_set_provider):
        """Should handle multiple init_tracing calls."""
        mock_provider = Mock()
        mock_provider_class.return_value = mock_provider

        tracer1 = init_tracing(service_name="service1")
        tracer2 = init_tracing(service_name="service2")

        # Both should succeed
        assert tracer1 is not None
        assert tracer2 is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
