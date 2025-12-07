.PHONY: help install test test-unit test-integration coverage lint format typecheck security clean run

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  %-20s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install dependencies
	pip install -r requirements.txt

test: ## Run all tests
	pytest -v

test-unit: ## Run unit tests only
	pytest tests/unit/ -v

test-integration: ## Run integration tests only
	pytest tests/integration/ -v

coverage: ## Run tests with coverage report
	pytest --cov=embedder --cov-report=term-missing --cov-report=html

lint: ## Run linting checks
	ruff check embedder/ tests/
	black --check embedder/ tests/
	isort --check embedder/ tests/

format: ## Format code
	black embedder/ tests/
	isort embedder/ tests/
	ruff check embedder/ tests/ --fix

typecheck: ## Run mypy type checking
	mypy embedder/

security: ## Run security scans
	bandit -r embedder/
	pip-audit

clean: ## Clean up generated files
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name htmlcov -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name .coverage -delete

run: ## Run the worker
	python -m embedder.worker

docker-build: ## Build Docker image
	docker build -t embedder:latest .

docker-run: ## Run Docker container
	docker run --env-file .env embedder:latest

ci: lint typecheck test security ## Run all CI checks
	@echo "All CI checks passed!"
