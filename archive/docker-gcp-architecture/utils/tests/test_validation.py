"""
Unit tests for validation utilities.

Tests pure validation functions and schema loading.
"""

import json
import pytest
from pathlib import Path
from unittest.mock import Mock, patch

from utils.validation import (
    ValidationResult,
    SchemaValidationError,
    parse_validation_error,
    validate_against_schema,
    validate_required_fields,
    validate_field_types,
    load_schema_from_file,
    load_schema_from_string,
    validate_event,
    create_validator,
    get_schema_cache
)


class TestValidationResult:
    """Test ValidationResult dataclass."""

    def test_valid_result(self):
        """Test valid validation result."""
        result = ValidationResult(
            is_valid=True,
            errors=[],
            data={"name": "Alice"}
        )
        assert result.is_valid is True
        assert result.errors == []
        assert result.data == {"name": "Alice"}
        assert result.error_message == ""

    def test_invalid_result(self):
        """Test invalid validation result."""
        result = ValidationResult(
            is_valid=False,
            errors=["Error 1", "Error 2"],
            data=None
        )
        assert result.is_valid is False
        assert len(result.errors) == 2
        assert result.error_message == "Error 1; Error 2"


class TestValidateAgainstSchema:
    """Test schema validation function."""

    def test_valid_data(self):
        """Test validation of valid data."""
        schema = {
            "type": "object",
            "required": ["name"],
            "properties": {
                "name": {"type": "string"},
                "age": {"type": "integer"}
            }
        }
        data = {"name": "Alice", "age": 30}

        result = validate_against_schema(data, schema)

        assert result.is_valid is True
        assert result.errors == []
        assert result.data == data

    def test_missing_required_field(self):
        """Test validation fails on missing required field."""
        schema = {
            "type": "object",
            "required": ["name", "email"],
            "properties": {
                "name": {"type": "string"},
                "email": {"type": "string"}
            }
        }
        data = {"name": "Alice"}

        result = validate_against_schema(data, schema)

        assert result.is_valid is False
        assert len(result.errors) > 0
        assert any("email" in err.lower() for err in result.errors)

    def test_wrong_type(self):
        """Test validation fails on wrong type."""
        schema = {
            "type": "object",
            "properties": {
                "age": {"type": "integer"}
            }
        }
        data = {"age": "thirty"}

        result = validate_against_schema(data, schema)

        assert result.is_valid is False
        assert any("age" in err.lower() for err in result.errors)

    def test_additional_properties_not_allowed(self):
        """Test validation with additionalProperties false."""
        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"}
            },
            "additionalProperties": False
        }
        data = {"name": "Alice", "extra": "field"}

        result = validate_against_schema(data, schema)

        assert result.is_valid is False

    def test_array_validation(self):
        """Test validation of arrays."""
        schema = {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 1
        }
        data = ["a", "b", "c"]

        result = validate_against_schema(data, schema)

        assert result.is_valid is True

    def test_nested_object_validation(self):
        """Test validation of nested objects."""
        schema = {
            "type": "object",
            "properties": {
                "user": {
                    "type": "object",
                    "required": ["name"],
                    "properties": {
                        "name": {"type": "string"}
                    }
                }
            }
        }
        data = {"user": {"name": "Alice"}}

        result = validate_against_schema(data, schema)

        assert result.is_valid is True

    def test_return_data_option(self):
        """Test return_data parameter."""
        schema = {"type": "string"}
        data = "test"

        # With return_data=True
        result = validate_against_schema(data, schema, return_data=True)
        assert result.data == "test"

        # With return_data=False
        result = validate_against_schema(data, schema, return_data=False)
        assert result.data is None


class TestValidateRequiredFields:
    """Test required fields validation."""

    def test_all_fields_present(self):
        """Test validation passes when all fields present."""
        data = {"name": "Alice", "email": "alice@example.com"}
        required = ["name", "email"]

        result = validate_required_fields(data, required)

        assert result.is_valid is True
        assert result.data == data

    def test_missing_fields(self):
        """Test validation fails on missing fields."""
        data = {"name": "Alice"}
        required = ["name", "email", "phone"]

        result = validate_required_fields(data, required)

        assert result.is_valid is False
        assert len(result.errors) == 2
        assert any("email" in err for err in result.errors)
        assert any("phone" in err for err in result.errors)

    def test_empty_required_list(self):
        """Test validation passes with no required fields."""
        data = {"name": "Alice"}
        required = []

        result = validate_required_fields(data, required)

        assert result.is_valid is True


class TestValidateFieldTypes:
    """Test field type validation."""

    def test_correct_types(self):
        """Test validation passes with correct types."""
        data = {
            "name": "Alice",
            "age": 30,
            "active": True
        }
        types = {
            "name": str,
            "age": int,
            "active": bool
        }

        result = validate_field_types(data, types)

        assert result.is_valid is True

    def test_wrong_types(self):
        """Test validation fails with wrong types."""
        data = {
            "name": "Alice",
            "age": "thirty",
            "active": "yes"
        }
        types = {
            "age": int,
            "active": bool
        }

        result = validate_field_types(data, types)

        assert result.is_valid is False
        assert len(result.errors) == 2
        assert any("age" in err for err in result.errors)
        assert any("active" in err for err in result.errors)

    def test_missing_field_not_error(self):
        """Test that missing fields don't cause type errors."""
        data = {"name": "Alice"}
        types = {
            "name": str,
            "age": int  # Not present in data
        }

        result = validate_field_types(data, types)

        assert result.is_valid is True


class TestLoadSchemaFromString:
    """Test loading schema from string."""

    def test_valid_schema_string(self):
        """Test loading valid schema."""
        schema_str = json.dumps({
            "type": "object",
            "properties": {
                "name": {"type": "string"}
            }
        })

        schema = load_schema_from_string(schema_str)

        assert schema["type"] == "object"
        assert "name" in schema["properties"]

    def test_invalid_json(self):
        """Test error on invalid JSON."""
        schema_str = "not valid json"

        with pytest.raises(json.JSONDecodeError):
            load_schema_from_string(schema_str)


class TestValidateEvent:
    """Test event validation with schema file."""

    def test_validate_item_event(self):
        """Test validation of item event against schema."""
        # Create a valid event
        event = {
            "event_type": "ItemCreated",
            "id": "test-123",
            "parent_id": None,
            "path": "/test/path",
            "kind": "page",
            "metadata": None,
            "data": None,
            "version": 1,
            "ts": "2025-01-15T10:30:00Z",
            "schema_version": 1
        }

        # Get schema path
        schema_path = Path(__file__).parent.parent.parent / "schemas" / "item_event.json"

        if schema_path.exists():
            result = validate_event(event, schema_path)
            assert result.is_valid is True
        else:
            # Skip if schema file doesn't exist yet
            pytest.skip("Schema file not found")


class TestCreateValidator:
    """Test validator factory function."""

    def test_creates_reusable_validator(self):
        """Test that created validator can be reused."""
        # Create a simple schema file in memory
        schema = {
            "type": "object",
            "required": ["name"],
            "properties": {
                "name": {"type": "string"}
            }
        }

        # Mock file loading
        with patch('utils.validation.load_schema_from_file', return_value=schema):
            validator = create_validator("fake_path.json")

            # Use validator multiple times
            result1 = validator({"name": "Alice"})
            assert result1.is_valid is True

            result2 = validator({"name": "Bob"})
            assert result2.is_valid is True

            result3 = validator({"age": 30})
            assert result3.is_valid is False


class TestSchemaCache:
    """Test schema caching."""

    def test_cache_stores_and_retrieves(self):
        """Test basic cache operations."""
        cache = get_schema_cache()
        cache.clear()

        schema = {"type": "object"}
        cache.set("test.json", schema)

        cached = cache.get("test.json")
        assert cached == schema

    def test_cache_returns_none_for_missing(self):
        """Test cache returns None for missing schemas."""
        cache = get_schema_cache()
        cache.clear()

        cached = cache.get("missing.json")
        assert cached is None

    def test_load_schema_uses_cache(self):
        """Test that load_schema uses cache."""
        cache = get_schema_cache()
        cache.clear()

        schema = {
            "type": "object",
            "properties": {
                "name": {"type": "string"}
            }
        }

        # Mock file loading
        with patch('utils.validation.load_schema_from_file', return_value=schema) as mock_load:
            # First call should load from file
            result1 = cache.load_schema("test.json")
            assert result1 == schema
            assert mock_load.call_count == 1

            # Second call should use cache
            result2 = cache.load_schema("test.json")
            assert result2 == schema
            assert mock_load.call_count == 1  # Not called again
