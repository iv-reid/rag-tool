"""
Unit tests for configuration utilities.

Tests pure parsing functions and configuration loading from environment.
"""

import os
import pytest
from unittest.mock import patch

from utils.config import (
    parse_bool,
    parse_int,
    parse_float,
    parse_list,
    parse_dict,
    get_env,
    get_env_typed,
    ConfigurationError,
    RedpandaConfig,
    MaterializeConfig,
    QdrantConfig,
    OllamaConfig,
    ObservabilityConfig,
    EmbedderConfig,
    APIConfig,
    RAGConfig,
    ServiceConfig
)


class TestParseBool:
    """Test boolean parsing function."""

    def test_parse_true_values(self):
        """Test parsing various true representations."""
        true_values = ["true", "True", "TRUE", "1", "yes", "YES", "on", "ON", "t", "y"]
        for value in true_values:
            assert parse_bool(value) is True

    def test_parse_false_values(self):
        """Test parsing various false representations."""
        false_values = ["false", "False", "FALSE", "0", "no", "NO", "off", "OFF", "f", "n"]
        for value in false_values:
            assert parse_bool(value) is False

    def test_parse_with_whitespace(self):
        """Test parsing with surrounding whitespace."""
        assert parse_bool("  true  ") is True
        assert parse_bool("  false  ") is False

    def test_invalid_value_raises_error(self):
        """Test that invalid values raise ValueError."""
        with pytest.raises(ValueError):
            parse_bool("maybe")
        with pytest.raises(ValueError):
            parse_bool("2")


class TestParseInt:
    """Test integer parsing function."""

    def test_parse_valid_int(self):
        """Test parsing valid integers."""
        assert parse_int("42") == 42
        assert parse_int("0") == 0
        assert parse_int("-10") == -10

    def test_parse_with_whitespace(self):
        """Test parsing with whitespace."""
        assert parse_int("  123  ") == 123

    def test_invalid_value_raises_error(self):
        """Test that invalid values raise ValueError."""
        with pytest.raises(ValueError):
            parse_int("not a number")
        with pytest.raises(ValueError):
            parse_int("3.14")


class TestParseFloat:
    """Test float parsing function."""

    def test_parse_valid_float(self):
        """Test parsing valid floats."""
        assert parse_float("3.14") == 3.14
        assert parse_float("42") == 42.0
        assert parse_float("-0.5") == -0.5

    def test_parse_with_whitespace(self):
        """Test parsing with whitespace."""
        assert parse_float("  2.5  ") == 2.5

    def test_invalid_value_raises_error(self):
        """Test that invalid values raise ValueError."""
        with pytest.raises(ValueError):
            parse_float("not a number")


class TestParseList:
    """Test list parsing function."""

    def test_parse_comma_separated(self):
        """Test parsing comma-separated values."""
        result = parse_list("a,b,c")
        assert result == ["a", "b", "c"]

    def test_parse_with_whitespace(self):
        """Test parsing with whitespace around values."""
        result = parse_list("  a , b  ,  c  ")
        assert result == ["a", "b", "c"]

    def test_parse_empty_string(self):
        """Test parsing empty string."""
        result = parse_list("")
        assert result == []

    def test_parse_custom_separator(self):
        """Test parsing with custom separator."""
        result = parse_list("a;b;c", separator=";")
        assert result == ["a", "b", "c"]

    def test_parse_ignores_empty_items(self):
        """Test that empty items are ignored."""
        result = parse_list("a,,b,,,c")
        assert result == ["a", "b", "c"]


class TestParseDict:
    """Test dictionary parsing function."""

    def test_parse_key_value_pairs(self):
        """Test parsing key-value pairs."""
        result = parse_dict("name=Alice,age=30")
        assert result == {"name": "Alice", "age": "30"}

    def test_parse_with_whitespace(self):
        """Test parsing with whitespace."""
        result = parse_dict("  name = Alice , age = 30  ")
        assert result == {"name": "Alice", "age": "30"}

    def test_parse_empty_string(self):
        """Test parsing empty string."""
        result = parse_dict("")
        assert result == {}

    def test_parse_custom_separators(self):
        """Test parsing with custom separators."""
        result = parse_dict("a:1;b:2", item_sep=";", key_val_sep=":")
        assert result == {"a": "1", "b": "2"}

    def test_invalid_format_raises_error(self):
        """Test that invalid format raises ValueError."""
        with pytest.raises(ValueError):
            parse_dict("invalid_no_equals")


class TestGetEnv:
    """Test environment variable access."""

    def test_get_existing_env(self):
        """Test getting existing environment variable."""
        with patch.dict(os.environ, {"TEST_VAR": "value"}):
            result = get_env("TEST_VAR")
            assert result == "value"

    def test_get_missing_with_default(self):
        """Test getting missing variable with default."""
        with patch.dict(os.environ, {}, clear=True):
            result = get_env("MISSING_VAR", default="fallback")
            assert result == "fallback"

    def test_get_missing_required_raises_error(self):
        """Test that required missing variable raises error."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(ConfigurationError):
                get_env("REQUIRED_VAR", required=True)

    def test_get_missing_not_required_returns_none(self):
        """Test that non-required missing variable returns None."""
        with patch.dict(os.environ, {}, clear=True):
            result = get_env("OPTIONAL_VAR")
            assert result is None


class TestGetEnvTyped:
    """Test typed environment variable access."""

    def test_get_typed_int(self):
        """Test getting integer from environment."""
        with patch.dict(os.environ, {"PORT": "8080"}):
            result = get_env_typed("PORT", parse_int)
            assert result == 8080

    def test_get_typed_bool(self):
        """Test getting boolean from environment."""
        with patch.dict(os.environ, {"ENABLED": "true"}):
            result = get_env_typed("ENABLED", parse_bool)
            assert result is True

    def test_get_typed_with_default(self):
        """Test typed with default value."""
        with patch.dict(os.environ, {}, clear=True):
            result = get_env_typed("MISSING", parse_int, default=3000)
            assert result == 3000

    def test_invalid_value_raises_config_error(self):
        """Test that invalid value raises ConfigurationError."""
        with patch.dict(os.environ, {"PORT": "not_a_number"}):
            with pytest.raises(ConfigurationError):
                get_env_typed("PORT", parse_int)


class TestRedpandaConfig:
    """Test RedpandaConfig dataclass."""

    def test_default_values(self):
        """Test default configuration values."""
        config = RedpandaConfig()
        assert config.bootstrap_servers == "localhost:9092"
        assert config.topic_prefix == ""
        assert config.consumer_group == "default-group"

    def test_from_env_with_values(self):
        """Test loading from environment variables."""
        env = {
            "REDPANDA_BOOTSTRAP_SERVERS": "kafka:9092",
            "REDPANDA_TOPIC_PREFIX": "prod_",
            "REDPANDA_CONSUMER_GROUP": "my-group",
            "REDPANDA_ENABLE_AUTO_COMMIT": "false"
        }
        with patch.dict(os.environ, env, clear=True):
            config = RedpandaConfig.from_env()
            assert config.bootstrap_servers == "kafka:9092"
            assert config.topic_prefix == "prod_"
            assert config.consumer_group == "my-group"
            assert config.enable_auto_commit is False

    def test_from_env_with_defaults(self):
        """Test loading with missing environment variables."""
        with patch.dict(os.environ, {}, clear=True):
            config = RedpandaConfig.from_env()
            assert config.bootstrap_servers == "localhost:9092"
            assert config.consumer_group == "default-group"


class TestMaterializeConfig:
    """Test MaterializeConfig dataclass."""

    def test_connection_string(self):
        """Test connection string generation."""
        config = MaterializeConfig(
            host="mz.example.com",
            port=6875,
            user="app_user",
            database="prod"
        )
        conn_str = config.connection_string
        assert "mz.example.com" in conn_str
        assert "6875" in conn_str
        assert "app_user" in conn_str
        assert "prod" in conn_str

    def test_from_env(self):
        """Test loading from environment."""
        env = {
            "MATERIALIZE_HOST": "mz.local",
            "MATERIALIZE_PORT": "6876",
            "MATERIALIZE_USER": "test_user"
        }
        with patch.dict(os.environ, env, clear=True):
            config = MaterializeConfig.from_env()
            assert config.host == "mz.local"
            assert config.port == 6876
            assert config.user == "test_user"


class TestQdrantConfig:
    """Test QdrantConfig dataclass."""

    def test_default_values(self):
        """Test default configuration."""
        config = QdrantConfig()
        assert config.host == "localhost"
        assert config.port == 6333
        assert config.collection_name == "items"
        assert config.vector_size == 768

    def test_from_env(self):
        """Test loading from environment."""
        env = {
            "QDRANT_HOST": "qdrant.local",
            "QDRANT_PORT": "6334",
            "QDRANT_COLLECTION_NAME": "documents",
            "QDRANT_VECTOR_SIZE": "384"
        }
        with patch.dict(os.environ, env, clear=True):
            config = QdrantConfig.from_env()
            assert config.host == "qdrant.local"
            assert config.port == 6334
            assert config.collection_name == "documents"
            assert config.vector_size == 384


class TestOllamaConfig:
    """Test OllamaConfig dataclass."""

    def test_default_values(self):
        """Test default configuration."""
        config = OllamaConfig()
        assert config.base_url == "http://localhost:11434"
        assert config.model_name == "llama2"
        assert config.temperature == 0.7

    def test_from_env(self):
        """Test loading from environment."""
        env = {
            "OLLAMA_BASE_URL": "http://ollama:11434",
            "OLLAMA_MODEL_NAME": "mistral",
            "OLLAMA_TEMPERATURE": "0.5",
            "OLLAMA_MAX_CONCURRENT_REQUESTS": "8"
        }
        with patch.dict(os.environ, env, clear=True):
            config = OllamaConfig.from_env()
            assert config.base_url == "http://ollama:11434"
            assert config.model_name == "mistral"
            assert config.temperature == 0.5
            assert config.max_concurrent_requests == 8


class TestObservabilityConfig:
    """Test ObservabilityConfig dataclass."""

    def test_from_env(self):
        """Test loading from environment."""
        env = {
            "OTEL_SERVICE_VERSION": "2.0.0",
            "OTEL_EXPORTER_OTLP_ENDPOINT": "http://jaeger:4317",
            "OTEL_ENABLE_TRACING": "true",
            "OTEL_CONSOLE_EXPORT": "false"
        }
        with patch.dict(os.environ, env, clear=True):
            config = ObservabilityConfig.from_env("test-service")
            assert config.service_name == "test-service"
            assert config.service_version == "2.0.0"
            assert config.otlp_endpoint == "http://jaeger:4317"
            assert config.enable_tracing is True


class TestEmbedderConfig:
    """Test EmbedderConfig dataclass."""

    def test_default_values(self):
        """Test default configuration."""
        config = EmbedderConfig()
        assert config.chunk_size == 512
        assert config.chunk_overlap == 50
        assert config.batch_size == 10

    def test_from_env(self):
        """Test loading from environment."""
        env = {
            "EMBEDDER_CHUNK_SIZE": "1024",
            "EMBEDDER_CHUNK_OVERLAP": "100",
            "EMBEDDER_BATCH_SIZE": "20"
        }
        with patch.dict(os.environ, env, clear=True):
            config = EmbedderConfig.from_env()
            assert config.chunk_size == 1024
            assert config.chunk_overlap == 100
            assert config.batch_size == 20


class TestAPIConfig:
    """Test APIConfig dataclass."""

    def test_default_values(self):
        """Test default configuration."""
        config = APIConfig()
        assert config.host == "0.0.0.0"
        assert config.port == 8000
        assert config.cors_origins == ["*"]

    def test_from_env(self):
        """Test loading from environment."""
        env = {
            "API_HOST": "127.0.0.1",
            "API_PORT": "8080",
            "API_LOG_LEVEL": "DEBUG",
            "API_CORS_ORIGINS": "http://localhost:3000,http://app.example.com"
        }
        with patch.dict(os.environ, env, clear=True):
            config = APIConfig.from_env()
            assert config.host == "127.0.0.1"
            assert config.port == 8080
            assert config.log_level == "DEBUG"
            assert "http://localhost:3000" in config.cors_origins


class TestRAGConfig:
    """Test RAGConfig dataclass."""

    def test_default_values(self):
        """Test default configuration."""
        config = RAGConfig()
        assert config.top_k == 5
        assert config.score_threshold == 0.7
        assert config.include_citations is True

    def test_from_env(self):
        """Test loading from environment."""
        env = {
            "RAG_TOP_K": "10",
            "RAG_SCORE_THRESHOLD": "0.8",
            "RAG_INCLUDE_CITATIONS": "false"
        }
        with patch.dict(os.environ, env, clear=True):
            config = RAGConfig.from_env()
            assert config.top_k == 10
            assert config.score_threshold == 0.8
            assert config.include_citations is False


class TestServiceConfig:
    """Test ServiceConfig aggregate."""

    def test_from_env_loads_all_sections(self):
        """Test that all configuration sections are loaded."""
        env = {
            "API_PORT": "8080",
            "REDPANDA_BOOTSTRAP_SERVERS": "kafka:9092",
            "QDRANT_HOST": "qdrant.local"
        }
        with patch.dict(os.environ, env, clear=True):
            config = ServiceConfig.from_env("test-service")

            assert config.service_name == "test-service"
            assert config.api.port == 8080
            assert config.redpanda.bootstrap_servers == "kafka:9092"
            assert config.qdrant.host == "qdrant.local"
            assert config.observability.service_name == "test-service"
