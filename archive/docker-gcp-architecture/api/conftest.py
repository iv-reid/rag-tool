"""
Shared pytest configuration and fixtures for API service tests.

This file provides:
- Path configuration for proper module imports
- Common fixtures shared across test modules
- Pytest configuration hooks
"""

import sys
from pathlib import Path

# Add the parent directory to Python path for proper imports
api_dir = Path(__file__).parent
if str(api_dir) not in sys.path:
    sys.path.insert(0, str(api_dir))
