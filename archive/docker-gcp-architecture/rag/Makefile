.PHONY: help install test lint format type-check security clean run docker-build

help:
	@echo "RAG Service - Clean Architecture"
	@echo ""
	@echo "Available targets:"
	@echo "  install      - Install dependencies"
	@echo "  test         - Run all tests with coverage"
	@echo "  test-unit    - Run unit tests only"
	@echo "  lint         - Run linters (ruff)"
	@echo "  format       - Format code (black, isort)"
	@echo "  type-check   - Run mypy type checking"
	@echo "  security     - Run security scans (bandit, pip-audit)"
	@echo "  clean        - Remove build artifacts"
	@echo "  run          - Run service locally"
	@echo "  docker-build - Build Docker image"

install:
	pip install -r requirements.txt

test:
	pytest --cov=rag --cov-report=term-missing --cov-report=html

test-unit:
	pytest tests/unit/ -v

lint:
	ruff check rag/

format:
	black rag/
	isort rag/

type-check:
	mypy rag/domain rag/services --strict
	mypy rag/ --config-file mypy.ini

security:
	bandit -r rag/ -ll
	pip-audit

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	rm -rf htmlcov/ .coverage build/ dist/ *.egg-info

run:
	uvicorn app:app --host 0.0.0.0 --port 9000 --reload

docker-build:
	docker build -t rag-service:latest .

# CI target - runs all checks
ci: format lint type-check test security
	@echo "All CI checks passed!"
