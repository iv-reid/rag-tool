"""
Environment configuration management with type safety.

This module provides type-safe configuration dataclasses that load from
environment variables with validation and sensible defaults.

Key principles:
- Immutable configuration dataclasses
- Pure functions for parsing and validation
- Clear error messages for missing/invalid config
- Environment variable isolation at module boundaries
"""

import os
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, TypeVar, Type, Callable
from enum import Enum


# ============================================================================
# Pure Parsing Functions
# ============================================================================

def parse_bool(value: str) -> bool:
    """
    Parse boolean from string.

    Pure function with well-defined behavior for common boolean strings.

    Args:
        value: String to parse

    Returns:
        Boolean value

    Raises:
        ValueError: If value cannot be parsed as boolean

    Example:
        >>> parse_bool("true")
        True
        >>> parse_bool("1")
        True
        >>> parse_bool("false")
        False
        >>> parse_bool("no")
        False
    """
    value_lower = value.lower().strip()

    if value_lower in ('true', '1', 'yes', 'on', 't', 'y'):
        return True
    elif value_lower in ('false', '0', 'no', 'off', 'f', 'n'):
        return False
    else:
        raise ValueError(f"Cannot parse '{value}' as boolean")


def parse_int(value: str) -> int:
    """
    Parse integer from string.

    Pure function with clear error handling.

    Args:
        value: String to parse

    Returns:
        Integer value

    Raises:
        ValueError: If value cannot be parsed as integer

    Example:
        >>> parse_int("42")
        42
        >>> parse_int("  123  ")
        123
    """
    try:
        return int(value.strip())
    except ValueError as e:
        raise ValueError(f"Cannot parse '{value}' as integer: {e}")


def parse_float(value: str) -> float:
    """
    Parse float from string.

    Pure function with clear error handling.

    Args:
        value: String to parse

    Returns:
        Float value

    Raises:
        ValueError: If value cannot be parsed as float

    Example:
        >>> parse_float("3.14")
        3.14
        >>> parse_float("42")
        42.0
    """
    try:
        return float(value.strip())
    except ValueError as e:
        raise ValueError(f"Cannot parse '{value}' as float: {e}")


def parse_list(value: str, separator: str = ',') -> List[str]:
    """
    Parse list from delimited string.

    Pure function that splits and strips whitespace.

    Args:
        value: String to parse
        separator: Delimiter character (default: comma)

    Returns:
        List of strings

    Example:
        >>> parse_list("a,b,c")
        ['a', 'b', 'c']
        >>> parse_list("  foo , bar  , baz  ")
        ['foo', 'bar', 'baz']
        >>> parse_list("")
        []
    """
    if not value.strip():
        return []

    return [item.strip() for item in value.split(separator) if item.strip()]


def parse_dict(value: str, item_sep: str = ',', key_val_sep: str = '=') -> Dict[str, str]:
    """
    Parse dictionary from string.

    Pure function for parsing key-value pairs.

    Args:
        value: String to parse (e.g., "key1=val1,key2=val2")
        item_sep: Separator between items (default: comma)
        key_val_sep: Separator between key and value (default: equals)

    Returns:
        Dictionary of string keys and values

    Example:
        >>> parse_dict("name=Alice,age=30")
        {'name': 'Alice', 'age': '30'}
        >>> parse_dict("a=1;b=2", item_sep=';')
        {'a': '1', 'b': '2'}
        >>> parse_dict("")
        {}
    """
    if not value.strip():
        return {}

    result = {}
    for item in value.split(item_sep):
        item = item.strip()
        if not item:
            continue

        if key_val_sep not in item:
            raise ValueError(f"Invalid key-value pair: '{item}' (missing '{key_val_sep}')")

        key, val = item.split(key_val_sep, 1)
        result[key.strip()] = val.strip()

    return result


# ============================================================================
# Configuration Error
# ============================================================================

class ConfigurationError(Exception):
    """Raised when configuration is invalid or missing."""
    pass


# ============================================================================
# Environment Variable Access (Side Effects Isolated)
# ============================================================================

def get_env(
    key: str,
    default: Optional[str] = None,
    required: bool = False
) -> Optional[str]:
    """
    Get environment variable with optional default and validation.

    Side effect: reads from os.environ

    Args:
        key: Environment variable name
        default: Default value if not set
        required: If True, raise error if not set and no default

    Returns:
        Environment variable value or default

    Raises:
        ConfigurationError: If required but not set and no default

    Example:
        >>> os.environ["TEST_VAR"] = "hello"
        >>> get_env("TEST_VAR")
        'hello'
        >>> get_env("MISSING_VAR", default="fallback")
        'fallback'
    """
    value = os.environ.get(key)

    if value is None:
        if required and default is None:
            raise ConfigurationError(f"Required environment variable not set: {key}")
        return default

    return value


T = TypeVar('T')


def get_env_typed(
    key: str,
    parser: Callable[[str], T],
    default: Optional[T] = None,
    required: bool = False
) -> Optional[T]:
    """
    Get typed environment variable with parsing.

    Side effect: reads from os.environ

    Args:
        key: Environment variable name
        parser: Function to parse string value
        default: Default value if not set
        required: If True, raise error if not set and no default

    Returns:
        Parsed value or default

    Raises:
        ConfigurationError: If required but not set, or parsing fails

    Example:
        >>> os.environ["PORT"] = "8080"
        >>> get_env_typed("PORT", parse_int)
        8080
        >>> get_env_typed("MISSING_PORT", parse_int, default=3000)
        3000
    """
    value = get_env(key, required=required)

    if value is None:
        return default

    try:
        return parser(value)
    except ValueError as e:
        raise ConfigurationError(f"Invalid value for {key}: {e}")


# ============================================================================
# Common Configuration Dataclasses
# ============================================================================

@dataclass(frozen=True)
class RedpandaConfig:
    """
    Configuration for Redpanda/Kafka connection.

    Immutable configuration loaded from environment variables.
    """
    bootstrap_servers: str = "localhost:9092"
    topic_prefix: str = ""
    consumer_group: str = "default-group"
    auto_offset_reset: str = "earliest"
    enable_auto_commit: bool = True

    @classmethod
    def from_env(cls, prefix: str = "REDPANDA_") -> "RedpandaConfig":
        """
        Load configuration from environment variables.

        Args:
            prefix: Prefix for environment variable names

        Returns:
            RedpandaConfig instance

        Example:
            >>> os.environ["REDPANDA_BOOTSTRAP_SERVERS"] = "kafka:9092"
            >>> config = RedpandaConfig.from_env()
            >>> config.bootstrap_servers
            'kafka:9092'
        """
        return cls(
            bootstrap_servers=get_env(
                f"{prefix}BOOTSTRAP_SERVERS",
                default="localhost:9092"
            ) or "localhost:9092",
            topic_prefix=get_env(f"{prefix}TOPIC_PREFIX", default="") or "",
            consumer_group=get_env(
                f"{prefix}CONSUMER_GROUP",
                default="default-group"
            ) or "default-group",
            auto_offset_reset=get_env(
                f"{prefix}AUTO_OFFSET_RESET",
                default="earliest"
            ) or "earliest",
            enable_auto_commit=(
                get_env_typed(f"{prefix}ENABLE_AUTO_COMMIT", parse_bool, default=True)
            )
        )


@dataclass(frozen=True)
class MaterializeConfig:
    """Configuration for Materialize database connection."""
    host: str = "localhost"
    port: int = 6875
    user: str = "materialize"
    database: str = "materialize"
    ssl_mode: str = "disable"

    @classmethod
    def from_env(cls, prefix: str = "MATERIALIZE_") -> "MaterializeConfig":
        """Load configuration from environment variables."""
        return cls(
            host=get_env(f"{prefix}HOST", default="localhost") or "localhost",
            port=get_env_typed(f"{prefix}PORT", parse_int, default=6875) or 6875,
            user=get_env(f"{prefix}USER", default="materialize") or "materialize",
            database=get_env(f"{prefix}DATABASE", default="materialize") or "materialize",
            ssl_mode=get_env(f"{prefix}SSL_MODE", default="disable") or "disable"
        )

    @property
    def connection_string(self) -> str:
        """Get PostgreSQL connection string."""
        return (
            f"postgresql://{self.user}@{self.host}:{self.port}/{self.database}"
            f"?sslmode={self.ssl_mode}"
        )


@dataclass(frozen=True)
class QdrantConfig:
    """Configuration for Qdrant vector database."""
    host: str = "localhost"
    port: int = 6333
    collection_name: str = "items"
    vector_size: int = 768
    distance_metric: str = "Cosine"
    timeout: float = 30.0

    @classmethod
    def from_env(cls, prefix: str = "QDRANT_") -> "QdrantConfig":
        """Load configuration from environment variables."""
        return cls(
            host=get_env(f"{prefix}HOST", default="localhost") or "localhost",
            port=get_env_typed(f"{prefix}PORT", parse_int, default=6333) or 6333,
            collection_name=get_env(
                f"{prefix}COLLECTION_NAME",
                default="items"
            ) or "items",
            vector_size=get_env_typed(
                f"{prefix}VECTOR_SIZE",
                parse_int,
                default=768
            ) or 768,
            distance_metric=get_env(
                f"{prefix}DISTANCE_METRIC",
                default="Cosine"
            ) or "Cosine",
            timeout=get_env_typed(
                f"{prefix}TIMEOUT",
                parse_float,
                default=30.0
            ) or 30.0
        )


@dataclass(frozen=True)
class OllamaConfig:
    """Configuration for Ollama LLM service."""
    base_url: str = "http://localhost:11434"
    model_name: str = "llama2"
    temperature: float = 0.7
    timeout: float = 120.0
    max_concurrent_requests: int = 4

    @classmethod
    def from_env(cls, prefix: str = "OLLAMA_") -> "OllamaConfig":
        """Load configuration from environment variables."""
        return cls(
            base_url=get_env(
                f"{prefix}BASE_URL",
                default="http://localhost:11434"
            ) or "http://localhost:11434",
            model_name=get_env(f"{prefix}MODEL_NAME", default="llama2") or "llama2",
            temperature=get_env_typed(
                f"{prefix}TEMPERATURE",
                parse_float,
                default=0.7
            ) or 0.7,
            timeout=get_env_typed(
                f"{prefix}TIMEOUT",
                parse_float,
                default=120.0
            ) or 120.0,
            max_concurrent_requests=get_env_typed(
                f"{prefix}MAX_CONCURRENT_REQUESTS",
                parse_int,
                default=4
            ) or 4
        )


@dataclass(frozen=True)
class ObservabilityConfig:
    """Configuration for observability (tracing, metrics)."""
    service_name: str
    service_version: str = "1.0.0"
    otlp_endpoint: Optional[str] = None
    enable_tracing: bool = True
    enable_console_export: bool = False

    @classmethod
    def from_env(cls, service_name: str, prefix: str = "OTEL_") -> "ObservabilityConfig":
        """
        Load configuration from environment variables.

        Args:
            service_name: Name of the service (required)
            prefix: Prefix for environment variable names
        """
        return cls(
            service_name=service_name,
            service_version=get_env(
                f"{prefix}SERVICE_VERSION",
                default="1.0.0"
            ) or "1.0.0",
            otlp_endpoint=get_env(f"{prefix}EXPORTER_OTLP_ENDPOINT"),
            enable_tracing=get_env_typed(
                f"{prefix}ENABLE_TRACING",
                parse_bool,
                default=True
            ),
            enable_console_export=get_env_typed(
                f"{prefix}CONSOLE_EXPORT",
                parse_bool,
                default=False
            )
        )


@dataclass(frozen=True)
class EmbedderConfig:
    """Configuration for embedder service."""
    chunk_size: int = 512
    chunk_overlap: int = 50
    batch_size: int = 10
    max_retries: int = 3
    retry_base_delay: float = 1.0

    @classmethod
    def from_env(cls, prefix: str = "EMBEDDER_") -> "EmbedderConfig":
        """Load configuration from environment variables."""
        return cls(
            chunk_size=get_env_typed(
                f"{prefix}CHUNK_SIZE",
                parse_int,
                default=512
            ) or 512,
            chunk_overlap=get_env_typed(
                f"{prefix}CHUNK_OVERLAP",
                parse_int,
                default=50
            ) or 50,
            batch_size=get_env_typed(
                f"{prefix}BATCH_SIZE",
                parse_int,
                default=10
            ) or 10,
            max_retries=get_env_typed(
                f"{prefix}MAX_RETRIES",
                parse_int,
                default=3
            ) or 3,
            retry_base_delay=get_env_typed(
                f"{prefix}RETRY_BASE_DELAY",
                parse_float,
                default=1.0
            ) or 1.0
        )


@dataclass(frozen=True)
class APIConfig:
    """Configuration for API service."""
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"
    cors_origins: List[str] = field(default_factory=lambda: ["*"])
    max_query_limit: int = 100

    @classmethod
    def from_env(cls, prefix: str = "API_") -> "APIConfig":
        """Load configuration from environment variables."""
        return cls(
            host=get_env(f"{prefix}HOST", default="0.0.0.0") or "0.0.0.0",
            port=get_env_typed(f"{prefix}PORT", parse_int, default=8000) or 8000,
            log_level=get_env(f"{prefix}LOG_LEVEL", default="INFO") or "INFO",
            cors_origins=get_env_typed(
                f"{prefix}CORS_ORIGINS",
                parse_list,
                default=["*"]
            ) or ["*"],
            max_query_limit=get_env_typed(
                f"{prefix}MAX_QUERY_LIMIT",
                parse_int,
                default=100
            ) or 100
        )


@dataclass(frozen=True)
class RAGConfig:
    """Configuration for RAG service."""
    top_k: int = 5
    score_threshold: float = 0.7
    max_context_length: int = 2000
    include_citations: bool = True

    @classmethod
    def from_env(cls, prefix: str = "RAG_") -> "RAGConfig":
        """Load configuration from environment variables."""
        return cls(
            top_k=get_env_typed(f"{prefix}TOP_K", parse_int, default=5) or 5,
            score_threshold=get_env_typed(
                f"{prefix}SCORE_THRESHOLD",
                parse_float,
                default=0.7
            ) or 0.7,
            max_context_length=get_env_typed(
                f"{prefix}MAX_CONTEXT_LENGTH",
                parse_int,
                default=2000
            ) or 2000,
            include_citations=get_env_typed(
                f"{prefix}INCLUDE_CITATIONS",
                parse_bool,
                default=True
            ) or True
        )


# ============================================================================
# Aggregate Configuration
# ============================================================================

@dataclass(frozen=True)
class ServiceConfig:
    """
    Complete configuration for a service.

    Aggregates all configuration sections into one immutable structure.
    """
    service_name: str
    api: APIConfig
    redpanda: RedpandaConfig
    materialize: MaterializeConfig
    qdrant: QdrantConfig
    ollama: OllamaConfig
    embedder: EmbedderConfig
    rag: RAGConfig
    observability: ObservabilityConfig

    @classmethod
    def from_env(cls, service_name: str) -> "ServiceConfig":
        """
        Load complete service configuration from environment.

        Args:
            service_name: Name of the service

        Returns:
            ServiceConfig instance with all sections loaded

        Example:
            >>> config = ServiceConfig.from_env("api-service")
            >>> config.api.port
            8000
            >>> config.redpanda.bootstrap_servers
            'localhost:9092'
        """
        return cls(
            service_name=service_name,
            api=APIConfig.from_env(),
            redpanda=RedpandaConfig.from_env(),
            materialize=MaterializeConfig.from_env(),
            qdrant=QdrantConfig.from_env(),
            ollama=OllamaConfig.from_env(),
            embedder=EmbedderConfig.from_env(),
            rag=RAGConfig.from_env(),
            observability=ObservabilityConfig.from_env(service_name)
        )
