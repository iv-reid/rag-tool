"""
Embedder Service Entry Point.

This module enables running the embedder as a package:
    python -m embedder

Delegates to the main worker module for execution.
"""
from embedder.worker import main

if __name__ == "__main__":
    main()
