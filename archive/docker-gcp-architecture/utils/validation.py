"""
JSON Schema validation utilities.

This module provides pure functions for validating data against JSON schemas,
with detailed error reporting and schema loading capabilities.

Key principles:
- Pure validation functions (no side effects)
- Detailed error messages for debugging
- Schema caching for performance
- Type-safe validation results
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Union, Callable

import jsonschema
from jsonschema import Draft7Validator, ValidationError
from jsonschema.exceptions import SchemaError


# ============================================================================
# Pure Data Types (Validation Results)
# ============================================================================

@dataclass(frozen=True)
class ValidationResult:
    """
    Immutable result of validation operation.

    Attributes:
        is_valid: Whether validation passed
        errors: List of validation error messages
        data: The validated data (if valid)
    """
    is_valid: bool
    errors: List[str]
    data: Optional[Any] = None

    @property
    def error_message(self) -> str:
        """
        Get formatted error message combining all errors.

        Returns:
            Single string with all errors, or empty string if valid
        """
        if self.is_valid:
            return ""
        return "; ".join(self.errors)


@dataclass(frozen=True)
class SchemaValidationError:
    """
    Detailed error information from schema validation.

    Attributes:
        message: Human-readable error message
        path: JSON path to the invalid field (e.g., "data.items[0].name")
        validator: Name of the validator that failed (e.g., "required", "type")
        schema_path: Path within the schema to the failing validation rule
    """
    message: str
    path: str
    validator: str
    schema_path: str

    def __str__(self) -> str:
        """Format error as human-readable string."""
        if self.path:
            return f"{self.path}: {self.message}"
        return self.message


# ============================================================================
# Pure Validation Functions
# ============================================================================

def parse_validation_error(error: ValidationError) -> SchemaValidationError:
    """
    Parse jsonschema ValidationError into structured error information.

    Pure function with no side effects.

    Args:
        error: ValidationError from jsonschema

    Returns:
        Structured error information

    Example:
        >>> from jsonschema import ValidationError
        >>> error = ValidationError("'name' is a required property")
        >>> result = parse_validation_error(error)
        >>> result.message
        "'name' is a required property"
    """
    # Format JSON path (e.g., "data.items[0].name")
    path = ".".join(str(p) for p in error.absolute_path) if error.absolute_path else ""

    # Format schema path
    schema_path = ".".join(str(p) for p in error.absolute_schema_path) if error.absolute_schema_path else ""

    return SchemaValidationError(
        message=error.message,
        path=path,
        validator=error.validator,
        schema_path=schema_path
    )


def validate_against_schema(
    data: Any,
    schema: Dict[str, Any],
    return_data: bool = True
) -> ValidationResult:
    """
    Validate data against a JSON schema.

    Pure function that validates data without side effects.

    Args:
        data: Data to validate (dict, list, or primitive)
        schema: JSON schema dictionary
        return_data: If True, include data in result (useful for type checking)

    Returns:
        ValidationResult with validation outcome

    Example:
        >>> schema = {
        ...     "type": "object",
        ...     "required": ["name"],
        ...     "properties": {
        ...         "name": {"type": "string"},
        ...         "age": {"type": "integer"}
        ...     }
        ... }
        >>> data = {"name": "Alice", "age": 30}
        >>> result = validate_against_schema(data, schema)
        >>> result.is_valid
        True
        >>> bad_data = {"age": "thirty"}
        >>> result = validate_against_schema(bad_data, schema)
        >>> result.is_valid
        False
        >>> "name" in result.error_message
        True
    """
    try:
        # Create validator
        validator = Draft7Validator(schema)

        # Validate and collect errors
        errors = list(validator.iter_errors(data))

        if errors:
            # Parse all errors into structured format
            parsed_errors = [parse_validation_error(err) for err in errors]
            error_messages = [str(err) for err in parsed_errors]

            return ValidationResult(
                is_valid=False,
                errors=error_messages,
                data=None
            )
        else:
            return ValidationResult(
                is_valid=True,
                errors=[],
                data=data if return_data else None
            )

    except SchemaError as e:
        # Schema itself is invalid
        return ValidationResult(
            is_valid=False,
            errors=[f"Invalid schema: {str(e)}"],
            data=None
        )
    except Exception as e:
        # Unexpected error during validation
        return ValidationResult(
            is_valid=False,
            errors=[f"Validation error: {str(e)}"],
            data=None
        )


def validate_required_fields(
    data: Dict[str, Any],
    required_fields: List[str]
) -> ValidationResult:
    """
    Simple validation that checks for required fields.

    Pure function for basic field validation without full JSON schema.

    Args:
        data: Dictionary to validate
        required_fields: List of required field names

    Returns:
        ValidationResult

    Example:
        >>> data = {"name": "Alice", "email": "alice@example.com"}
        >>> result = validate_required_fields(data, ["name", "email"])
        >>> result.is_valid
        True
        >>> result = validate_required_fields(data, ["name", "phone"])
        >>> result.is_valid
        False
        >>> "phone" in result.error_message
        True
    """
    missing_fields = [field for field in required_fields if field not in data]

    if missing_fields:
        errors = [f"Missing required field: {field}" for field in missing_fields]
        return ValidationResult(
            is_valid=False,
            errors=errors,
            data=None
        )

    return ValidationResult(
        is_valid=True,
        errors=[],
        data=data
    )


def validate_field_types(
    data: Dict[str, Any],
    field_types: Dict[str, type]
) -> ValidationResult:
    """
    Validate that fields have expected Python types.

    Pure function for simple type checking.

    Args:
        data: Dictionary to validate
        field_types: Mapping of field names to expected types

    Returns:
        ValidationResult

    Example:
        >>> data = {"name": "Alice", "age": 30, "active": True}
        >>> types = {"name": str, "age": int, "active": bool}
        >>> result = validate_field_types(data, types)
        >>> result.is_valid
        True
        >>> bad_data = {"name": "Bob", "age": "thirty"}
        >>> result = validate_field_types(bad_data, {"age": int})
        >>> result.is_valid
        False
    """
    errors = []

    for field, expected_type in field_types.items():
        if field in data:
            value = data[field]
            if not isinstance(value, expected_type):
                actual_type = type(value).__name__
                expected_name = expected_type.__name__
                errors.append(
                    f"Field '{field}' has type {actual_type}, expected {expected_name}"
                )

    if errors:
        return ValidationResult(
            is_valid=False,
            errors=errors,
            data=None
        )

    return ValidationResult(
        is_valid=True,
        errors=[],
        data=data
    )


# ============================================================================
# Schema Loading Functions (Effectful but Isolated)
# ============================================================================

def load_schema_from_file(file_path: Union[str, Path]) -> Dict[str, Any]:
    """
    Load JSON schema from a file.

    This function has side effects (file I/O) but is isolated.

    Args:
        file_path: Path to JSON schema file

    Returns:
        Parsed schema dictionary

    Raises:
        FileNotFoundError: If file doesn't exist
        json.JSONDecodeError: If file contains invalid JSON
        SchemaError: If schema is invalid

    Example:
        >>> schema = load_schema_from_file("schemas/user.json")
        >>> "type" in schema
        True
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"Schema file not found: {file_path}")

    with path.open('r', encoding='utf-8') as f:
        schema = json.load(f)

    # Validate that schema itself is valid
    try:
        Draft7Validator.check_schema(schema)
    except SchemaError as e:
        raise SchemaError(f"Invalid schema in {file_path}: {e}")

    return schema


def load_schema_from_string(schema_str: str) -> Dict[str, Any]:
    """
    Load JSON schema from a string.

    Args:
        schema_str: JSON schema as string

    Returns:
        Parsed schema dictionary

    Raises:
        json.JSONDecodeError: If string contains invalid JSON
        SchemaError: If schema is invalid

    Example:
        >>> schema_str = '{"type": "object", "properties": {"name": {"type": "string"}}}'
        >>> schema = load_schema_from_string(schema_str)
        >>> schema["type"]
        'object'
    """
    schema = json.loads(schema_str)

    # Validate that schema itself is valid
    try:
        Draft7Validator.check_schema(schema)
    except SchemaError as e:
        raise SchemaError(f"Invalid schema: {e}")

    return schema


# ============================================================================
# Schema Cache (Memoization for Performance)
# ============================================================================

class SchemaCache:
    """
    Simple in-memory cache for loaded schemas.

    Prevents reloading the same schema file multiple times.
    """

    def __init__(self):
        self._cache: Dict[str, Dict[str, Any]] = {}

    def get(self, file_path: Union[str, Path]) -> Optional[Dict[str, Any]]:
        """Get schema from cache."""
        return self._cache.get(str(file_path))

    def set(self, file_path: Union[str, Path], schema: Dict[str, Any]) -> None:
        """Store schema in cache."""
        self._cache[str(file_path)] = schema

    def clear(self) -> None:
        """Clear all cached schemas."""
        self._cache.clear()

    def load_schema(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """
        Load schema with caching.

        Args:
            file_path: Path to schema file

        Returns:
            Schema dictionary (from cache or newly loaded)
        """
        # Check cache first
        schema = self.get(file_path)
        if schema is not None:
            return schema

        # Load from file
        schema = load_schema_from_file(file_path)

        # Cache for future use
        self.set(file_path, schema)

        return schema


# Global schema cache instance
_schema_cache = SchemaCache()


def get_schema_cache() -> SchemaCache:
    """
    Get global schema cache instance.

    Returns:
        SchemaCache instance
    """
    return _schema_cache


# ============================================================================
# High-Level Validation Functions
# ============================================================================

def validate_event(
    event: Dict[str, Any],
    schema_path: Union[str, Path],
    use_cache: bool = True
) -> ValidationResult:
    """
    Validate an event against a schema file.

    This is a convenience function that combines schema loading and validation.

    Args:
        event: Event data to validate
        schema_path: Path to JSON schema file
        use_cache: If True, use schema cache for better performance

    Returns:
        ValidationResult

    Example:
        >>> event = {
        ...     "event_type": "ItemCreated",
        ...     "id": "123",
        ...     "path": "/docs/readme.md",
        ...     "version": 1
        ... }
        >>> result = validate_event(event, "schemas/item_event.json")
        >>> result.is_valid
        True
    """
    try:
        # Load schema (with or without cache)
        if use_cache:
            schema = _schema_cache.load_schema(schema_path)
        else:
            schema = load_schema_from_file(schema_path)

        # Validate event
        return validate_against_schema(event, schema)

    except FileNotFoundError as e:
        return ValidationResult(
            is_valid=False,
            errors=[str(e)],
            data=None
        )
    except (json.JSONDecodeError, SchemaError) as e:
        return ValidationResult(
            is_valid=False,
            errors=[f"Schema error: {str(e)}"],
            data=None
        )


def create_validator(schema_path: Union[str, Path]) -> Callable[[Dict[str, Any]], ValidationResult]:
    """
    Create a validator function for a specific schema.

    This factory function loads the schema once and returns a validator
    that can be used multiple times.

    Args:
        schema_path: Path to JSON schema file

    Returns:
        Validator function that takes data and returns ValidationResult

    Example:
        >>> validate_user = create_validator("schemas/user.json")
        >>> result = validate_user({"name": "Alice", "age": 30})
        >>> result.is_valid
        True
    """
    # Load schema once
    schema = load_schema_from_file(schema_path)

    # Return closure that validates against this schema
    def validator(data: Dict[str, Any]) -> ValidationResult:
        return validate_against_schema(data, schema)

    return validator
