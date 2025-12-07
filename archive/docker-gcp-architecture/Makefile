.PHONY: help up down restart logs logs-api logs-rag logs-embedder logs-redpanda logs-materialize
.PHONY: ps status health clean clean-volumes
.PHONY: mz-shell mz-bootstrap mz-views mz-test
.PHONY: seed seed-folder seed-pages seed-all
.PHONY: test test-api test-rag test-embedder test-integration test-e2e
.PHONY: replay replay-topic rebuild-vectors
.PHONY: ollama-pull ollama-list ollama-models
.PHONY: qdrant-info qdrant-collections qdrant-health
.PHONY: redpanda-topics redpanda-consume redpanda-health
.PHONY: lint format type-check security-scan
.PHONY: build build-api build-rag build-embedder
.PHONY: shell-api shell-rag shell-embedder

# Default target
.DEFAULT_GOAL := help

# Colors for output
CYAN := \033[0;36m
GREEN := \033[0;32m
YELLOW := \033[0;33m
RED := \033[0;31m
RESET := \033[0m

# Project configuration
PROJECT_NAME := stream-lakehouse-rag
COMPOSE := docker compose
DOCKER := docker
DOCKER_EXEC := $(DOCKER) exec -it

# Service names
SVC_API := stream-lakehouse-api
SVC_RAG := stream-lakehouse-rag
SVC_EMBEDDER := stream-lakehouse-embedder
SVC_REDPANDA := stream-lakehouse-redpanda
SVC_CONSOLE := stream-lakehouse-console
SVC_MATERIALIZE := stream-lakehouse-materialize
SVC_MZCLI := stream-lakehouse-mzcli
SVC_QDRANT := stream-lakehouse-qdrant
SVC_OLLAMA := stream-lakehouse-ollama

# Configuration
DEFAULT_LLM := llama3.1
TOPIC := items
MZ_BOOTSTRAP_FILE := ./mz/bootstrap.sql

##@ Help

help: ## Display this help message
	@echo "$(CYAN)━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$(RESET)"
	@echo "$(CYAN)  Stream Lakehouse RAG - Makefile Commands$(RESET)"
	@echo "$(CYAN)━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$(RESET)"
	@awk 'BEGIN {FS = ":.*##"; printf "\n"} /^[a-zA-Z_-]+:.*?##/ { printf "  $(GREEN)%-20s$(RESET) %s\n", $$1, $$2 } /^##@/ { printf "\n$(YELLOW)%s$(RESET)\n", substr($$0, 5) } ' $(MAKEFILE_LIST)
	@echo ""

##@ Docker Compose Operations

up: ## Start all services
	@echo "$(CYAN)Starting all services...$(RESET)"
	$(COMPOSE) up -d
	@echo "$(GREEN)All services started!$(RESET)"
	@echo "$(YELLOW)Waiting for services to be healthy...$(RESET)"
	@sleep 5
	@$(MAKE) health

down: ## Stop all services
	@echo "$(CYAN)Stopping all services...$(RESET)"
	$(COMPOSE) down
	@echo "$(GREEN)All services stopped!$(RESET)"

restart: ## Restart all services
	@echo "$(CYAN)Restarting all services...$(RESET)"
	$(COMPOSE) restart
	@echo "$(GREEN)All services restarted!$(RESET)"

ps: ## Show running containers
	@$(COMPOSE) ps

status: ps ## Alias for ps

logs: ## Tail logs for all services
	$(COMPOSE) logs -f --tail=100

logs-api: ## Tail logs for API service
	$(COMPOSE) logs -f --tail=100 api

logs-rag: ## Tail logs for RAG service
	$(COMPOSE) logs -f --tail=100 rag

logs-embedder: ## Tail logs for embedder service
	$(COMPOSE) logs -f --tail=100 embedder

logs-redpanda: ## Tail logs for Redpanda
	$(COMPOSE) logs -f --tail=100 redpanda

logs-materialize: ## Tail logs for Materialize
	$(COMPOSE) logs -f --tail=100 materialize

health: ## Check health of all services
	@echo "$(CYAN)Checking service health...$(RESET)"
	@echo ""
	@echo "$(YELLOW)API Service:$(RESET)"
	@curl -s http://localhost:8000/health | jq . || echo "$(RED)API not responding$(RESET)"
	@echo ""
	@echo "$(YELLOW)RAG Service:$(RESET)"
	@curl -s http://localhost:9000/health | jq . || echo "$(RED)RAG not responding$(RESET)"
	@echo ""
	@echo "$(YELLOW)Redpanda:$(RESET)"
	@$(DOCKER) exec $(SVC_REDPANDA) rpk cluster health 2>/dev/null || echo "$(RED)Redpanda not healthy$(RESET)"
	@echo ""
	@echo "$(YELLOW)Materialize:$(RESET)"
	@$(DOCKER) exec $(SVC_MATERIALIZE) pg_isready -h localhost -p 6875 -U materialize 2>/dev/null || echo "$(RED)Materialize not ready$(RESET)"
	@echo ""
	@echo "$(YELLOW)Qdrant:$(RESET)"
	@curl -s http://localhost:6333/health | jq . || echo "$(RED)Qdrant not responding$(RESET)"
	@echo ""

clean: down ## Stop services and remove containers
	@echo "$(YELLOW)Cleaning up containers...$(RESET)"
	$(COMPOSE) rm -f
	@echo "$(GREEN)Cleanup complete!$(RESET)"

clean-volumes: ## DANGER: Remove all data volumes
	@echo "$(RED)WARNING: This will delete all data!$(RESET)"
	@read -p "Are you sure? [y/N] " -n 1 -r; \
	echo; \
	if [[ $$REPLY =~ ^[Yy]$$ ]]; then \
		$(COMPOSE) down -v; \
		echo "$(GREEN)All volumes removed!$(RESET)"; \
	else \
		echo "$(YELLOW)Cancelled.$(RESET)"; \
	fi

##@ Build Operations

build: build-api build-rag build-embedder ## Build all Docker images

build-api: ## Build API service image
	@echo "$(CYAN)Building API service...$(RESET)"
	$(COMPOSE) build api
	@echo "$(GREEN)API service built!$(RESET)"

build-rag: ## Build RAG service image
	@echo "$(CYAN)Building RAG service...$(RESET)"
	$(COMPOSE) build rag
	@echo "$(GREEN)RAG service built!$(RESET)"

build-embedder: ## Build embedder service image
	@echo "$(CYAN)Building embedder service...$(RESET)"
	$(COMPOSE) build embedder
	@echo "$(GREEN)Embedder service built!$(RESET)"

##@ Materialize Operations

mz-shell: ## Open Materialize SQL shell
	@echo "$(CYAN)Opening Materialize shell...$(RESET)"
	$(DOCKER_EXEC) $(SVC_MZCLI) mzcli -h materialize -p 6875 -U materialize -d materialize

mz-bootstrap: ## Bootstrap Materialize with SQL schema
	@echo "$(CYAN)Bootstrapping Materialize...$(RESET)"
	@if [ ! -f "$(MZ_BOOTSTRAP_FILE)" ]; then \
		echo "$(RED)Error: $(MZ_BOOTSTRAP_FILE) not found!$(RESET)"; \
		exit 1; \
	fi
	$(DOCKER) exec -i $(SVC_MZCLI) mzcli -h materialize -p 6875 -U materialize -d materialize < $(MZ_BOOTSTRAP_FILE)
	@echo "$(GREEN)Materialize bootstrap complete!$(RESET)"

mz-views: ## List all Materialize views
	@echo "$(CYAN)Materialize Views:$(RESET)"
	@$(DOCKER) exec $(SVC_MZCLI) mzcli -h materialize -p 6875 -U materialize -d materialize -c "SHOW VIEWS;"

mz-test: ## Test Materialize connection and views
	@echo "$(CYAN)Testing Materialize...$(RESET)"
	@$(DOCKER) exec $(SVC_MZCLI) mzcli -h materialize -p 6875 -U materialize -d materialize -c "SELECT COUNT(*) as item_count FROM items_latest;"

##@ Seeding & Data Operations

seed: ## Create topic and send minimal sample event
	@echo "$(CYAN)Seeding minimal data...$(RESET)"
	$(DOCKER) exec $(SVC_REDPANDA) rpk topic create $(TOPIC) --brokers localhost:9092 || true
	@echo '{"event_type":"ItemCreated","id":"root","parent_id":null,"path":"/content","kind":"folder","metadata":{},"data":{},"version":1,"ts":"2025-10-19T12:00:00Z"}' | \
		$(DOCKER) exec -i $(SVC_REDPANDA) rpk topic produce $(TOPIC) --brokers localhost:9092
	@echo "$(GREEN)Seed data sent!$(RESET)"

seed-folder: ## Seed folder structure
	@echo "$(CYAN)Seeding folder structure...$(RESET)"
	$(DOCKER) exec $(SVC_REDPANDA) rpk topic create $(TOPIC) --brokers localhost:9092 || true
	@echo '{"event_type":"ItemCreated","id":"root","parent_id":null,"path":"/content","kind":"folder","metadata":{},"data":{},"version":1,"ts":"2025-10-19T12:00:00Z"}' | \
		$(DOCKER) exec -i $(SVC_REDPANDA) rpk topic produce $(TOPIC) --brokers localhost:9092
	@echo '{"event_type":"ItemCreated","id":"docs","parent_id":"root","path":"/content/docs","kind":"folder","metadata":{},"data":{},"version":1,"ts":"2025-10-19T12:01:00Z"}' | \
		$(DOCKER) exec -i $(SVC_REDPANDA) rpk topic produce $(TOPIC) --brokers localhost:9092
	@echo '{"event_type":"ItemCreated","id":"blog","parent_id":"root","path":"/content/blog","kind":"folder","metadata":{},"data":{},"version":1,"ts":"2025-10-19T12:02:00Z"}' | \
		$(DOCKER) exec -i $(SVC_REDPANDA) rpk topic produce $(TOPIC) --brokers localhost:9092
	@echo "$(GREEN)Folder structure seeded!$(RESET)"

seed-pages: ## Seed sample pages
	@echo "$(CYAN)Seeding sample pages...$(RESET)"
	$(DOCKER) exec $(SVC_REDPANDA) rpk topic create $(TOPIC) --brokers localhost:9092 || true
	@echo '{"event_type":"ItemCreated","id":"home","parent_id":"root","path":"/content/home","kind":"page","metadata":{"title":"Welcome Home","lang":"en"},"data":{"body":"<h1>Welcome to Stream Lakehouse RAG</h1><p>This is a demo system combining event streaming, materialized views, and RAG capabilities.</p>"},"version":1,"ts":"2025-10-19T12:10:00Z"}' | \
		$(DOCKER) exec -i $(SVC_REDPANDA) rpk topic produce $(TOPIC) --brokers localhost:9092
	@echo '{"event_type":"ItemCreated","id":"about","parent_id":"root","path":"/content/about","kind":"page","metadata":{"title":"About Us","lang":"en"},"data":{"body":"<h1>About</h1><p>Stream Lakehouse RAG combines Redpanda for event streaming, Materialize for SQL views, Qdrant for vector search, and Ollama for local LLM inference.</p>"},"version":1,"ts":"2025-10-19T12:11:00Z"}' | \
		$(DOCKER) exec -i $(SVC_REDPANDA) rpk topic produce $(TOPIC) --brokers localhost:9092
	@echo '{"event_type":"ItemCreated","id":"getting-started","parent_id":"docs","path":"/content/docs/getting-started","kind":"page","metadata":{"title":"Getting Started","lang":"en"},"data":{"body":"<h1>Getting Started</h1><p>To get started, run make up to start all services. Then run make seed to populate sample data. Finally, query the API at localhost:8000 or ask questions via RAG at localhost:9000.</p>"},"version":1,"ts":"2025-10-19T12:12:00Z"}' | \
		$(DOCKER) exec -i $(SVC_REDPANDA) rpk topic produce $(TOPIC) --brokers localhost:9092
	@echo "$(GREEN)Sample pages seeded!$(RESET)"

seed-all: seed-folder seed-pages ## Seed all sample data
	@echo "$(GREEN)All seed data complete!$(RESET)"

##@ Ollama LLM Operations

ollama-pull: ## Pull default LLM model (llama3.1)
	@echo "$(CYAN)Pulling $(DEFAULT_LLM) model...$(RESET)"
	$(DOCKER_EXEC) $(SVC_OLLAMA) ollama pull $(DEFAULT_LLM)
	@echo "$(GREEN)Model pulled!$(RESET)"

ollama-list: ## List available LLM models
	@echo "$(CYAN)Installed models:$(RESET)"
	$(DOCKER_EXEC) $(SVC_OLLAMA) ollama list

ollama-models: ollama-list ## Alias for ollama-list

##@ Qdrant Vector Database Operations

qdrant-info: ## Get Qdrant cluster info
	@echo "$(CYAN)Qdrant cluster info:$(RESET)"
	@curl -s http://localhost:6333/cluster | jq .

qdrant-collections: ## List Qdrant collections
	@echo "$(CYAN)Qdrant collections:$(RESET)"
	@curl -s http://localhost:6333/collections | jq .

qdrant-health: ## Check Qdrant health
	@echo "$(CYAN)Qdrant health:$(RESET)"
	@curl -s http://localhost:6333/health | jq .

##@ Redpanda/Kafka Operations

redpanda-topics: ## List all Redpanda topics
	@echo "$(CYAN)Redpanda topics:$(RESET)"
	@$(DOCKER) exec $(SVC_REDPANDA) rpk topic list --brokers localhost:9092

redpanda-consume: ## Consume messages from items topic (Ctrl+C to stop)
	@echo "$(CYAN)Consuming from $(TOPIC) topic...$(RESET)"
	$(DOCKER) exec $(SVC_REDPANDA) rpk topic consume $(TOPIC) --brokers localhost:9092

redpanda-health: ## Check Redpanda cluster health
	@echo "$(CYAN)Redpanda cluster health:$(RESET)"
	@$(DOCKER) exec $(SVC_REDPANDA) rpk cluster health --brokers localhost:9092

##@ Testing Operations

test: test-docker ## Run all tests in Docker (default)

test-docker: ## Run all tests in isolated Docker containers
	@echo "$(CYAN)Running all tests in Docker...$(RESET)"
	@mkdir -p test-results coverage
	docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from utils-test
	@echo "$(GREEN)All tests completed! Check ./test-results/ for results$(RESET)"

test-docker-api: ## Run API tests in Docker
	@echo "$(CYAN)Running API tests in Docker...$(RESET)"
	@mkdir -p test-results coverage
	docker compose -f docker-compose.test.yml up --build api-test postgres-test --abort-on-container-exit --exit-code-from api-test
	@echo "$(GREEN)API tests completed!$(RESET)"

test-docker-rag: ## Run RAG tests in Docker
	@echo "$(CYAN)Running RAG tests in Docker...$(RESET)"
	@mkdir -p test-results coverage
	docker compose -f docker-compose.test.yml up --build rag-test postgres-test qdrant-test --abort-on-container-exit --exit-code-from rag-test
	@echo "$(GREEN)RAG tests completed!$(RESET)"

test-docker-embedder: ## Run embedder tests in Docker
	@echo "$(CYAN)Running embedder tests in Docker...$(RESET)"
	@mkdir -p test-results coverage
	docker compose -f docker-compose.test.yml up --build embedder-test redpanda-test qdrant-test --abort-on-container-exit --exit-code-from embedder-test
	@echo "$(GREEN)Embedder tests completed!$(RESET)"

test-docker-utils: ## Run utils tests in Docker
	@echo "$(CYAN)Running utils tests in Docker...$(RESET)"
	@mkdir -p test-results coverage
	docker compose -f docker-compose.test.yml up --build utils-test --abort-on-container-exit --exit-code-from utils-test
	@echo "$(GREEN)Utils tests completed!$(RESET)"

test-docker-integration: ## Run integration tests in Docker
	@echo "$(CYAN)Running integration tests in Docker...$(RESET)"
	@mkdir -p test-results coverage
	docker compose -f docker-compose.test.yml --profile integration up --build --abort-on-container-exit --exit-code-from integration-test
	@echo "$(GREEN)Integration tests completed!$(RESET)"

test-docker-parallel: ## Run all service tests in parallel
	@echo "$(CYAN)Running tests in parallel...$(RESET)"
	@mkdir -p test-results coverage
	docker compose -f docker-compose.test.yml up --build utils-test api-test rag-test embedder-test postgres-test redpanda-test qdrant-test --abort-on-container-exit
	@echo "$(GREEN)All parallel tests completed!$(RESET)"

test-docker-clean: ## Clean test containers and volumes
	@echo "$(CYAN)Cleaning test environment...$(RESET)"
	docker compose -f docker-compose.test.yml down -v --remove-orphans
	@echo "$(GREEN)Test environment cleaned!$(RESET)"

test-docker-rebuild: ## Rebuild all test containers from scratch
	@echo "$(CYAN)Rebuilding test containers...$(RESET)"
	docker compose -f docker-compose.test.yml build --no-cache
	@echo "$(GREEN)Test containers rebuilt!$(RESET)"

test-coverage: ## Generate combined coverage report
	@echo "$(CYAN)Generating coverage report...$(RESET)"
	@if [ -d "coverage" ]; then \
		echo "Coverage reports available in ./coverage/"; \
		echo "  - api-coverage.xml"; \
		echo "  - rag-coverage.xml"; \
		echo "  - embedder-coverage.xml"; \
		echo "  - utils-coverage.xml"; \
		ls -lh coverage/*.xml 2>/dev/null || echo "No XML reports found"; \
	else \
		echo "$(YELLOW)No coverage directory found. Run tests first.$(RESET)"; \
	fi

test-results: ## Show test results summary
	@echo "$(CYAN)Test Results Summary:$(RESET)"
	@if [ -d "test-results" ]; then \
		echo "JUnit reports available in ./test-results/"; \
		ls -lh test-results/*.xml 2>/dev/null || echo "No test results found"; \
	else \
		echo "$(YELLOW)No test-results directory found. Run tests first.$(RESET)"; \
	fi

test-api: ## Test API endpoints (live services)
	@echo "$(CYAN)Testing API endpoints...$(RESET)"
	@curl -s http://localhost:8000/health | jq .
	@curl -s "http://localhost:8000/items?kind=page" | jq '.[:2]'

test-rag: ## Test RAG endpoint (live services)
	@echo "$(CYAN)Testing RAG endpoint...$(RESET)"
	@curl -s -X POST http://localhost:9000/ask \
		-H "Content-Type: application/json" \
		-d '{"qtext":"What is this system about?","kind":"page","lang":"en"}' | jq .

test-embedder: ## Check embedder service logs (live services)
	@echo "$(CYAN)Recent embedder activity:$(RESET)"
	$(COMPOSE) logs --tail=20 embedder

test-integration: ## Run integration tests (live services)
	@echo "$(CYAN)Running integration tests...$(RESET)"
	@$(MAKE) test-api
	@$(MAKE) test-rag

test-e2e: ## Run end-to-end test workflow (live services)
	@echo "$(CYAN)Running E2E test...$(RESET)"
	@$(MAKE) seed-all
	@sleep 5
	@$(MAKE) mz-test
	@$(MAKE) test-integration

##@ Replay & Rebuild Operations

replay: ## Replay events from Kafka topic
	@echo "$(CYAN)Replaying events from beginning...$(RESET)"
	@echo "$(YELLOW)This will trigger re-embedding of all items$(RESET)"
	@read -p "Continue? [y/N] " -n 1 -r; \
	echo; \
	if [[ $$REPLY =~ ^[Yy]$$ ]]; then \
		$(MAKE) down; \
		$(MAKE) up; \
		echo "$(GREEN)Replay complete!$(RESET)"; \
	else \
		echo "$(YELLOW)Cancelled.$(RESET)"; \
	fi

replay-topic: ## Show all messages in topic
	@echo "$(CYAN)Replaying topic contents...$(RESET)"
	$(DOCKER) exec $(SVC_REDPANDA) rpk topic consume $(TOPIC) --brokers localhost:9092 --offset start --num 100

rebuild-vectors: ## Rebuild vector index from scratch
	@echo "$(RED)WARNING: This will delete all vectors and rebuild from events!$(RESET)"
	@read -p "Continue? [y/N] " -n 1 -r; \
	echo; \
	if [[ $$REPLY =~ ^[Yy]$$ ]]; then \
		$(COMPOSE) stop embedder; \
		$(DOCKER) volume rm stream-lakehouse-qdrant-data || true; \
		$(COMPOSE) up -d qdrant; \
		sleep 5; \
		$(COMPOSE) up -d embedder; \
		echo "$(GREEN)Vector rebuild initiated!$(RESET)"; \
	else \
		echo "$(YELLOW)Cancelled.$(RESET)"; \
	fi

##@ Development & Quality

lint: ## Run Python linting (requires local Python environment)
	@echo "$(CYAN)Running linters...$(RESET)"
	@command -v black >/dev/null 2>&1 && black --check api/ rag/ embedder/ || echo "$(YELLOW)black not installed, skipping$(RESET)"
	@command -v ruff >/dev/null 2>&1 && ruff check api/ rag/ embedder/ || echo "$(YELLOW)ruff not installed, skipping$(RESET)"

format: ## Format Python code (requires local Python environment)
	@echo "$(CYAN)Formatting code...$(RESET)"
	@command -v black >/dev/null 2>&1 && black api/ rag/ embedder/ || echo "$(YELLOW)black not installed, skipping$(RESET)"
	@command -v ruff >/dev/null 2>&1 && ruff check --fix api/ rag/ embedder/ || echo "$(YELLOW)ruff not installed, skipping$(RESET)"

type-check: ## Run type checking (requires local Python environment)
	@echo "$(CYAN)Running type checker...$(RESET)"
	@command -v mypy >/dev/null 2>&1 && mypy api/ rag/ embedder/ || echo "$(YELLOW)mypy not installed, skipping$(RESET)"

security-scan: ## Run security scanning (requires local Python environment)
	@echo "$(CYAN)Running security scan...$(RESET)"
	@command -v bandit >/dev/null 2>&1 && bandit -r api/ rag/ embedder/ || echo "$(YELLOW)bandit not installed, skipping$(RESET)"
	@command -v safety >/dev/null 2>&1 && safety check || echo "$(YELLOW)safety not installed, skipping$(RESET)"

##@ Shell Access

shell-api: ## Open shell in API container
	@$(DOCKER_EXEC) $(SVC_API) /bin/bash

shell-rag: ## Open shell in RAG container
	@$(DOCKER_EXEC) $(SVC_RAG) /bin/bash

shell-embedder: ## Open shell in embedder container
	@$(DOCKER_EXEC) $(SVC_EMBEDDER) /bin/bash

##@ Quick Start

quickstart: up ollama-pull mz-bootstrap seed-all ## Complete quickstart: up, pull LLM, bootstrap, seed
	@echo ""
	@echo "$(GREEN)━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$(RESET)"
	@echo "$(GREEN)  Quickstart Complete!$(RESET)"
	@echo "$(GREEN)━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━$(RESET)"
	@echo ""
	@echo "$(CYAN)Services:$(RESET)"
	@echo "  API:              http://localhost:8000"
	@echo "  RAG:              http://localhost:9000"
	@echo "  Redpanda Console: http://localhost:8080"
	@echo ""
	@echo "$(CYAN)Try these commands:$(RESET)"
	@echo "  make test-api     - Test API endpoints"
	@echo "  make test-rag     - Ask a question via RAG"
	@echo "  make logs         - View all service logs"
	@echo "  make help         - Show all available commands"
	@echo ""
