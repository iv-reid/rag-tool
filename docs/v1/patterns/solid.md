# SOLID Principles in Stream-Lakehouse-RAG

## Single Responsibility Principle (SRP)
Each service in our architecture has a single, well-defined responsibility:
- **API Service**: Handles HTTP requests and serves data
- **Embedder Service**: Manages text embedding and vector storage
- **RAG Service**: Handles retrieval and generation of answers
- **Materialize**: Manages SQL views and transformations

## Open/Closed Principle (OCP)
The system is designed to be extended without modifying existing code:
- New views can be added in Materialize without changing event schemas
- Additional endpoints can be created without modifying existing ones
- New item types can be introduced without changing core processing logic

## Liskov Substitution Principle (LSP)
Components are designed to be replaceable with alternative implementations:
- Vector store can be swapped (Qdrant → pgvector)
- Message broker can be replaced (Redpanda → Kafka)
- LLM can be substituted (Ollama → different models)

## Interface Segregation Principle (ISP)
APIs are focused and minimal:
- `/items` endpoint for raw item access
- `/pages` endpoint for page-specific queries
- `/ask` endpoint for RAG queries
- Each endpoint serves a specific use case without unnecessary complexity

## Dependency Inversion Principle (DIP)
The system depends on abstractions rather than concrete implementations:
- Event schema defines the contract, not the message broker
- SQL views define the data model, not the storage engine
- Vector API defines the interface, not the vector store implementation
- Environment variables allow configuration injection