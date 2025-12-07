from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.jaeger.thrift import JaegerExporter


def init_tracing(service_name: str = "stream-lakehouse-rag", jaeger_host: str = "jaeger", jaeger_port: int = 6831):
    resource = Resource.create({"service.name": service_name})
    provider = TracerProvider(resource=resource)
    exporter = JaegerExporter(agent_host_name=jaeger_host, agent_port=jaeger_port)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    return trace.get_tracer(service_name)


# Usage example:
# tracer = init_tracing("api")
# with tracer.start_as_current_span("handle_request"):
#     ...
