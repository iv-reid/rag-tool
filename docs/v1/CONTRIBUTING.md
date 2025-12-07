# Contributing to Stream-Lakehouse-RAG

Thank you for your interest in contributing to Stream-Lakehouse-RAG! This guide will help you get started with development, understand our coding standards, and navigate the contribution process.

## Table of Contents

- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Code Standards](#code-standards)
- [Architecture Principles](#architecture-principles)
- [Testing Requirements](#testing-requirements)
- [Pull Request Process](#pull-request-process)
- [Commit Message Conventions](#commit-message-conventions)
- [Development Workflow](#development-workflow)
- [Documentation](#documentation)
- [Getting Help](#getting-help)

## Getting Started

### Prerequisites

Before you begin, ensure you have:

- **Docker Engine** 20.10+ and **Docker Compose** 2.0+
- **Git** for version control
- **Python 3.11+** for local development
- **Make** for running build tasks
- **6-8 GB RAM** available for Docker
- **20 GB disk space** for images and data

### Fork and Clone

1. Fork the repository on GitHub
2. Clone your fork locally:

```bash
git clone https://github.com/YOUR_USERNAME/stream-lakehouse-rag.git
cd stream-lakehouse-rag
```

3. Add upstream remote:

```bash
git remote add upstream https://github.com/ORIGINAL_OWNER/stream-lakehouse-rag.git
```

4. Create a feature branch:

```bash
git checkout -b feature/your-feature-name
```

## Development Setup

### Quick Setup

```bash
# Copy environment configuration
cp .env.example .env

# Start all services
make up

# Pull LLM model (one-time)
make ollama-pull

# Bootstrap database
make mz-bootstrap

# Seed sample data
make seed-all

# Verify setup
make health
```

### IDE Configuration

#### VS Code (Recommended)

Install recommended extensions:
- Python
- Pylance
- Docker
- YAML

Create `.vscode/settings.json`:

```json
{
  "python.linting.enabled": true,
  "python.linting.pylintEnabled": false,
  "python.linting.flake8Enabled": true,
  "python.formatting.provider": "black",
  "python.linting.mypyEnabled": true,
  "editor.formatOnSave": true,
  "editor.codeActionsOnSave": {
    "source.organizeImports": true
  }
}
```

#### PyCharm

1. Configure Python interpreter to use Docker
2. Enable Black formatter
3. Enable flake8 and mypy inspections
4. Set import optimization on save

### Local Python Development

For faster iteration without rebuilding Docker images:

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Linux/macOS
.venv\Scripts\activate     # Windows

# Install dependencies
pip install -r api/requirements.txt
pip install -r embedder/requirements.txt
pip install -r rag/requirements.txt

# Install development tools
pip install pytest pytest-cov black flake8 mypy
```

## Code Standards

### SOLID Principles

We follow SOLID principles rigorously. Every contribution should adhere to:

#### 1. Single Responsibility Principle (SRP)

Each module, class, and function should have **one reason to change**.

**Good Example**:
```python
# embedder/domain/chunker.py
def chunk_text(text: str, config: ChunkingConfig) -> list[str]:
    """Chunks text. Only responsibility: text chunking logic."""
    pass

# embedder/ports/embedder.py
class EmbedderPort:
    """Only responsibility: embedding interface definition."""
    def embed(self, text: str) -> list[float]:
        pass
```

**Bad Example**:
```python
# DON'T DO THIS - too many responsibilities
class ItemProcessor:
    def fetch_from_kafka(self): pass
    def parse_json(self): pass
    def chunk_text(self): pass
    def embed(self): pass
    def upsert_to_qdrant(self): pass
```

#### 2. Open/Closed Principle (OCP)

Open for extension, closed for modification.

**Good Example**:
```python
# rag/ports/llm_client.py
class LLMClient(ABC):
    """Abstract interface - can add new implementations without modifying existing code."""
    @abstractmethod
    def generate(self, prompt: str) -> str:
        pass

# rag/adapters/ollama_client.py
class OllamaClient(LLMClient):
    """Concrete implementation - extends without modifying base."""
    def generate(self, prompt: str) -> str:
        # Ollama-specific implementation
        pass
```

#### 3. Liskov Substitution Principle (LSP)

Subtypes must be substitutable for their base types.

**Good Example**:
```python
def process_event(embedder: EmbedderPort):
    """Works with any embedder implementation."""
    vector = embedder.embed("text")
    assert len(vector) > 0  # Contract all embedders must satisfy

# Both can be used interchangeably
sentence_embedder = SentenceTransformerEmbedder()
openai_embedder = OpenAIEmbedder()

process_event(sentence_embedder)  # Works
process_event(openai_embedder)    # Works
```

#### 4. Interface Segregation Principle (ISP)

Clients should not depend on interfaces they don't use.

**Good Example**:
```python
# Focused, minimal interfaces
class ItemReader(ABC):
    """Only read operations."""
    @abstractmethod
    def get_items(self, filter: ItemFilter) -> list[Item]:
        pass

class PageReader(ABC):
    """Separate interface for page operations."""
    @abstractmethod
    def get_pages(self, filter: PageFilter) -> list[Page]:
        pass
```

**Bad Example**:
```python
# DON'T DO THIS - forces clients to implement unused methods
class Repository(ABC):
    @abstractmethod
    def get_items(self): pass

    @abstractmethod
    def get_pages(self): pass

    @abstractmethod
    def get_folders(self): pass

    @abstractmethod
    def get_documents(self): pass
    # API service only needs items and pages!
```

#### 5. Dependency Inversion Principle (DIP)

Depend on abstractions, not concretions.

**Good Example**:
```python
# embedder/usecases/process_event.py
class ProcessEventUseCase:
    def __init__(
        self,
        embedder: EmbedderPort,      # Abstract interface
        vector_store: VectorStorePort, # Abstract interface
        dlq_producer: DLQProducerPort  # Abstract interface
    ):
        # Dependencies are injected abstractions
        self.embedder = embedder
        self.vector_store = vector_store
        self.dlq_producer = dlq_producer
```

**Bad Example**:
```python
# DON'T DO THIS - depends on concrete implementations
class ProcessEventUseCase:
    def __init__(self):
        # Tightly coupled to concrete implementations
        self.embedder = SentenceTransformerEmbedder()
        self.vector_store = QdrantVectorStore()
```

### Clean Architecture

Follow hexagonal architecture (ports and adapters):

```
├── domain/          # Pure business logic, no I/O
│   ├── models.py    # Domain entities, value objects
│   └── errors.py    # Domain-specific exceptions
├── ports/           # Abstract interfaces (dependency inversion)
│   ├── repository.py
│   └── llm_client.py
├── adapters/        # Concrete implementations
│   ├── materialize_repository.py
│   └── ollama_client.py
├── usecases/        # Application logic (orchestration)
│   └── process_event.py
└── tests/           # Test files mirror structure
```

**Rules**:
- Domain layer: **No imports** from adapters, ports, or external libraries (except dataclasses, datetime)
- Ports layer: Only **abstract base classes** (ABC)
- Adapters layer: Implement ports, handle I/O
- Usecases layer: Orchestrate domain logic using ports

### Code Style

#### Python Style Guide

We follow [PEP 8](https://pep8.org/) with Black formatter defaults:

```bash
# Format code
make format

# Or manually
black api/ embedder/ rag/
```

**Key conventions**:
- **Line length**: 100 characters (Black default)
- **Indentation**: 4 spaces
- **Imports**: Organized (stdlib, third-party, local)
- **Quotes**: Double quotes preferred
- **Naming**:
  - Classes: `PascalCase`
  - Functions/variables: `snake_case`
  - Constants: `UPPER_SNAKE_CASE`
  - Private: `_leading_underscore`

#### Type Hints

**Always use type hints** for function signatures:

```python
# Good
def chunk_text(text: str, config: ChunkingConfig) -> list[str]:
    """Chunk text into overlapping segments."""
    pass

def get_items(self, filter: ItemFilter) -> list[Item]:
    """Retrieve items matching filter."""
    pass

# Bad - missing type hints
def chunk_text(text, config):
    pass
```

Run type checking:
```bash
make type-check

# Or manually
mypy api/ embedder/ rag/
```

#### Docstrings

Use **Google-style docstrings**:

```python
def process_event(event: ItemEvent, config: ChunkingConfig) -> None:
    """
    Process an item event and upsert vector embeddings.

    This function chunks the event text, generates embeddings, and stores
    them in the vector database with idempotent upsert logic.

    Args:
        event: The item event to process
        config: Chunking configuration (size and overlap)

    Raises:
        ValueError: If event validation fails
        EmbeddingError: If embedding generation fails

    Example:
        >>> event = ItemEvent(id="page-1", ...)
        >>> config = ChunkingConfig(chunk_size=800, overlap=100)
        >>> process_event(event, config)
    """
    pass
```

#### Error Handling

- Use **domain-specific exceptions** (not generic Exception)
- Handle errors at appropriate boundaries
- Log errors with context
- Route permanent failures to DLQ

```python
# embedder/domain/errors.py
class EmbeddingError(Exception):
    """Raised when embedding generation fails."""
    pass

# Usage
try:
    vector = embedder.embed(text)
except EmbeddingError as e:
    logger.error(f"Embedding failed for item {item_id}: {e}")
    dlq_producer.send(event, error=str(e))
```

### Linting

Run linters before committing:

```bash
# Run all linters
make lint

# Individual tools
flake8 api/ embedder/ rag/
mypy api/ embedder/ rag/
black --check api/ embedder/ rag/
```

**Configuration**:

`.flake8`:
```ini
[flake8]
max-line-length = 100
extend-ignore = E203, W503
exclude = .git,__pycache__,venv,.venv
```

`mypy.ini`:
```ini
[mypy]
python_version = 3.11
warn_return_any = True
warn_unused_configs = True
disallow_untyped_defs = True
```

## Architecture Principles

### Event Sourcing

- Events are **immutable** and **append-only**
- Events are the **source of truth**
- All state can be **reconstructed** by replaying events

**Guidelines**:
- Never modify events after publishing
- Include `version` in all events for idempotency
- Ensure deterministic event processing
- Design for replayability

### CQRS (Command Query Responsibility Segregation)

- **Write model**: Events published to Kafka
- **Read model**: Materialized views in Materialize, vectors in Qdrant

**Guidelines**:
- Keep read and write models separate
- Optimize read models for query patterns
- Accept eventual consistency
- Don't query write model directly

### Hexagonal Architecture

Core business logic is isolated from infrastructure.

**Guidelines**:
- Domain logic has **no I/O dependencies**
- All external dependencies via **abstract ports**
- Adapters implement ports for specific infrastructure
- Usecases orchestrate via ports only

### Reliability Patterns

Implement operational reliability from day one:

- **Retries**: Exponential backoff for transient failures
- **Circuit Breaker**: Protect against cascading failures
- **DLQ**: Route permanent failures for manual inspection
- **Idempotency**: Ensure safe reprocessing
- **Observability**: Logging, tracing, metrics

See [Ops & Reliability Patterns](docs/patterns/ops-and-reliability.md) for details.

## Testing Requirements

### Test-Driven Development (TDD)

We practice **TDD**: write tests **before** implementation.

**TDD Workflow**:
1. **Red**: Write a failing test
2. **Green**: Write minimum code to pass
3. **Refactor**: Improve code while keeping tests green

### Test Coverage

**Minimum coverage requirements**:
- Domain models: **100%**
- Business logic: **>90%**
- Adapters: **>80%**
- Overall: **>80%**

```bash
# Check coverage
pytest --cov=api --cov=embedder --cov=rag --cov-report=html
```

### Test Types

#### Unit Tests (Required for all PRs)

Test **pure business logic** with no I/O:

```python
# embedder/tests/unit/test_chunker.py
def test_chunk_text_with_overlap():
    """Test text chunking produces correct overlap."""
    text = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    config = ChunkingConfig(chunk_size=10, overlap=3)

    chunks = chunk_text(text, config)

    assert len(chunks) == 4
    assert chunks[1].startswith(chunks[0][-3:])  # Verify overlap
```

**Characteristics**:
- Fast (<10ms per test)
- No database, no network, no file system
- Mock all external dependencies

#### Integration Tests (Required for adapter changes)

Test **component interactions** with real infrastructure:

```python
# embedder/tests/integration/test_process_event_usecase.py
def test_process_event_end_to_end(mock_embedder, mock_vector_store):
    """Test complete event processing flow."""
    usecase = ProcessEventUseCase(
        embedder=mock_embedder,
        vector_store=mock_vector_store,
        dlq_producer=Mock()
    )

    event = ItemEvent(...)
    usecase.process(event)

    mock_embedder.embed_batch.assert_called_once()
    mock_vector_store.upsert.assert_called_once()
```

#### E2E Tests (Optional but encouraged)

Test **complete workflows** with all services running:

```python
# tests/e2e/test_complete_workflow.py
def test_item_creation_to_rag_query(services):
    """Test: Publish event → API query → RAG query."""
    # Publish event
    producer.send("items", event)

    # Wait for processing
    time.sleep(5)

    # Query API
    response = requests.get("http://localhost:8000/items")
    assert event["id"] in [i["id"] for i in response.json()["items"]]

    # Query RAG
    rag_response = requests.post("http://localhost:9000/ask", json={...})
    assert len(rag_response.json()["sources"]) > 0
```

### Running Tests

```bash
# Run all tests
make test

# Run unit tests only
pytest api/tests/test_*.py embedder/tests/unit/ rag/tests/unit/ -v

# Run integration tests
pytest embedder/tests/integration/ -v

# Run E2E tests
pytest tests/e2e/ -v

# Run with coverage
pytest --cov --cov-report=html
```

See [Testing Guide](docs/testing.md) for comprehensive details.

## Pull Request Process

### Before Submitting

1. **Write tests** (TDD approach preferred)
2. **Ensure all tests pass**: `make test`
3. **Format code**: `make format`
4. **Run linters**: `make lint`
5. **Check types**: `make type-check`
6. **Update documentation** if needed
7. **Test locally** with `make up` and verify functionality

### PR Checklist

- [ ] Tests added/updated (TDD)
- [ ] All tests passing
- [ ] Code formatted (Black)
- [ ] Linting passes (flake8, mypy)
- [ ] Type hints added
- [ ] Docstrings added/updated
- [ ] Documentation updated
- [ ] SOLID principles followed
- [ ] Clean Architecture maintained
- [ ] No breaking changes (or clearly documented)
- [ ] Commit messages follow conventions

### Submitting the PR

1. Push your feature branch:
   ```bash
   git push origin feature/your-feature-name
   ```

2. Create PR on GitHub with:
   - **Clear title**: "Add vector search filtering by language"
   - **Description**: What, why, how
   - **Related issues**: "Closes #123"
   - **Testing**: How you tested the changes
   - **Screenshots**: If UI changes

3. Request review from maintainers

### PR Template

```markdown
## Description
Brief description of the changes.

## Motivation
Why is this change needed? What problem does it solve?

## Changes
- Added X feature
- Refactored Y component
- Fixed Z bug

## Testing
- [ ] Unit tests added/updated
- [ ] Integration tests pass
- [ ] E2E tests pass
- [ ] Manually tested locally

## Related Issues
Closes #123

## Screenshots (if applicable)

## Checklist
- [ ] Tests pass
- [ ] Code formatted
- [ ] Linting passes
- [ ] Type hints added
- [ ] Documentation updated
```

### Review Process

- Maintainers will review within **2-3 business days**
- Address feedback by pushing new commits
- Once approved, maintainer will merge
- **Squash merge** is default (single commit to main)

### After Merge

- Delete your feature branch
- Pull latest main: `git pull upstream main`
- Celebrate your contribution!

## Commit Message Conventions

We follow [Conventional Commits](https://www.conventionalcommits.org/):

### Format

```
<type>(<scope>): <subject>

<body>

<footer>
```

### Types

- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes (formatting, no logic change)
- `refactor`: Code refactoring (no feature or bug fix)
- `test`: Add or update tests
- `chore`: Build, tooling, dependencies

### Examples

**Feature**:
```
feat(embedder): add multilingual embedding support

Implement support for multiple embedding models per language.
Uses sentence-transformers with language-specific models for
better semantic search accuracy.

Closes #234
```

**Bug Fix**:
```
fix(rag): prevent circuit breaker from blocking all requests

Circuit breaker was applied globally instead of per-service.
Now uses separate breakers for Ollama, Qdrant, and Materialize.

Fixes #456
```

**Documentation**:
```
docs(testing): add examples for integration tests

Add code examples and best practices for writing integration
tests with mocked dependencies.
```

**Refactoring**:
```
refactor(api): extract repository interface to ports layer

Move repository interface from adapters to ports to follow
Dependency Inversion Principle. No behavioral changes.
```

### Commit Guidelines

- **Use imperative mood**: "Add feature" not "Added feature"
- **Limit subject to 50 characters**
- **Wrap body at 72 characters**
- **Reference issues**: "Closes #123" or "Fixes #456"
- **Separate subject from body** with blank line
- **Keep commits atomic**: One logical change per commit

## Development Workflow

### Feature Development

```bash
# 1. Sync with upstream
git checkout main
git pull upstream main

# 2. Create feature branch
git checkout -b feature/my-feature

# 3. Write failing test (TDD)
vim api/tests/test_my_feature.py
pytest api/tests/test_my_feature.py  # Should fail

# 4. Implement feature
vim api/handlers/my_feature.py

# 5. Run tests until green
pytest api/tests/test_my_feature.py  # Should pass

# 6. Refactor
# Improve code while keeping tests green

# 7. Run full test suite
make test

# 8. Format and lint
make format
make lint

# 9. Commit
git add .
git commit -m "feat(api): add my feature"

# 10. Push and create PR
git push origin feature/my-feature
```

### Bug Fix Workflow

```bash
# 1. Create bug fix branch
git checkout -b fix/issue-123

# 2. Write failing test that reproduces bug
vim api/tests/test_bug_fix.py
pytest api/tests/test_bug_fix.py  # Should fail

# 3. Fix the bug
vim api/adapters/repository.py

# 4. Verify test passes
pytest api/tests/test_bug_fix.py  # Should pass

# 5. Run full test suite
make test

# 6. Commit and push
git commit -m "fix(api): resolve connection pool exhaustion"
git push origin fix/issue-123
```

### Adding a New Service

Follow the existing service structure:

```
new-service/
├── Dockerfile           # Multi-stage build
├── requirements.txt     # Pinned dependencies
├── app.py              # Entry point
├── domain/             # Pure business logic
│   ├── models.py
│   └── errors.py
├── ports/              # Abstract interfaces
│   └── repository.py
├── adapters/           # Concrete implementations
│   └── concrete_repo.py
├── usecases/           # Application logic
│   └── use_case.py
└── tests/              # Unit and integration tests
    ├── unit/
    └── integration/
```

**Steps**:
1. Create directory structure
2. Write domain models (TDD)
3. Define ports (interfaces)
4. Implement adapters
5. Write usecases
6. Add to `docker-compose.yml`
7. Add health check
8. Add Makefile targets
9. Document in README

### Adding a New Materialize View

```bash
# 1. Update bootstrap.sql
vim mz/bootstrap.sql

# Add view:
CREATE MATERIALIZED VIEW my_new_view AS
SELECT ...
FROM items_latest
WHERE ...;

# 2. Test locally
make mz-shell
# Paste view definition
SHOW COLUMNS FROM my_new_view;
SELECT * FROM my_new_view LIMIT 10;

# 3. Re-bootstrap
make mz-bootstrap

# 4. Update repository to query new view
vim api/adapters/materialize_repository.py

# 5. Add tests
vim api/tests/test_items.py

# 6. Document
vim docs/architecture.md
```

## Documentation

### What to Document

- **New features**: Usage examples, configuration
- **API changes**: Updated endpoint documentation
- **Architecture changes**: Update diagrams, explanations
- **Breaking changes**: Migration guide
- **Bug fixes**: Affected use cases
- **Configuration**: New environment variables

### Documentation Files

- `README.md`: Overview, quick start, basic usage
- `docs/architecture.md`: System architecture, patterns
- `docs/events.md`: Event schema, versioning
- `docs/testing.md`: Testing strategy, how-to
- `docs/troubleshooting.md`: Common issues, solutions
- `docs/patterns/`: Design pattern implementations
- `CONTRIBUTING.md`: This file

### Documentation Standards

- Use **Markdown** format
- Include **code examples**
- Add **diagrams** where helpful (Mermaid preferred)
- Keep **up-to-date** with code changes
- **Cross-reference** related docs
- Use **clear headings** and structure

### Updating Documentation

```bash
# Edit docs
vim docs/my-doc.md

# Preview locally (if using MkDocs or similar)
mkdocs serve

# Commit with other changes
git add docs/
git commit -m "docs: update architecture documentation"
```

## Getting Help

### Resources

- **Documentation**: Check `docs/` directory first
- **Examples**: See existing code for patterns
- **Issues**: Browse open issues on GitHub
- **Discussions**: Use GitHub Discussions for questions

### Asking Questions

When asking for help:

1. **Search first**: Check docs, issues, discussions
2. **Provide context**: What are you trying to do?
3. **Show code**: Share relevant snippets
4. **Include errors**: Full error messages and logs
5. **Describe attempts**: What have you tried?

### Communication Channels

- **GitHub Issues**: Bug reports, feature requests
- **GitHub Discussions**: Questions, ideas, help
- **Pull Requests**: Code review discussions

## Code of Conduct

We are committed to providing a welcoming and inclusive environment.

**Be**:
- **Respectful**: Treat everyone with respect
- **Constructive**: Provide helpful feedback
- **Patient**: Remember everyone was a beginner once
- **Collaborative**: Work together toward common goals

**Don't**:
- Use offensive or discriminatory language
- Harass or bully others
- Share private information without consent
- Spam or promote unrelated content

Violations may result in temporary or permanent ban from the project.

## Recognition

Contributors will be:
- Listed in `CONTRIBUTORS.md`
- Mentioned in release notes
- Credited in relevant documentation

Thank you for contributing to Stream-Lakehouse-RAG!

---

**Version**: 1.0.0
**Last Updated**: 2025-10-19
**Questions?**: Open a GitHub Discussion
