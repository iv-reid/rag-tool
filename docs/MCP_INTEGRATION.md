# MCP Integration Guide

## Overview

The Stream Lakehouse RAG system now supports **Model Context Protocol (MCP)** integration, enabling LLMs to access external tools and data sources through function calling.

### What is MCP?

MCP (Model Context Protocol) is a standard protocol for connecting LLMs to external tools, databases, APIs, and services. It enables:

- **Tool Calling**: LLMs can execute external functions
- **Agentic Workflows**: Multi-step reasoning with tool use
- **Data Access**: Real-time access to databases, files, and APIs
- **Extensibility**: Easy integration of custom tools

## Architecture

```
User Query
    ↓
RAG Service
    ├─→ Vector Search (retrieve relevant documents)
    ├─→ LLM with Tool Calling (Vertex AI Gemini)
    │   ├─→ MCP Tool Registry
    │   │   ├─→ MCP Server 1 (e.g., iv-cvgen)
    │   │   ├─→ MCP Server 2 (e.g., database)
    │   │   └─→ MCP Server N (e.g., web search)
    │   └─→ Tool Execution Loop
    └─→ Final Answer
```

## Components

### 1. MCP Client (`libs/gcp_adapters/mcp_client.py`)

Manages connections to MCP servers and tool execution.

```python
from libs.gcp_adapters.mcp_client import MCPClient, MCPToolRegistry

# Single MCP server
client = MCPClient({
    "name": "my-tools",
    "command": "python",
    "args": ["-m", "my_mcp_server"],
    "env": {"API_KEY": "..."}
})

await client.connect()
tools = await client.list_tools()
result = await client.call_tool("tool_name", {"arg": "value"})
await client.disconnect()

# Multiple MCP servers
registry = MCPToolRegistry()
await registry.add_server(server_config_1)
await registry.add_server(server_config_2)

all_tools = registry.get_all_tools()
result = await registry.call_tool("server__tool_name", args)
```

### 2. Vertex AI LLM with Tools (`libs/gcp_adapters/vertex_llm_with_tools.py`)

Enhanced LLM that supports function calling.

```python
from libs.gcp_adapters.vertex_llm_with_tools import VertexLLMWithTools

llm = VertexLLMWithTools(
    project_id="my-project",
    location="us-central1",
    model_name="gemini-1.5-flash",
    tool_registry=registry,
    max_tool_iterations=10
)

# Automatic tool calling
result = await llm.generate_with_tools(
    prompt="Find me jobs matching my skills and create a resume for the best match",
    context="Resume data..."
)

print(result["response"])  # Final answer
print(result["tool_calls"])  # Tools used
print(result["iterations"])  # Number of tool calls
```

### 3. RAG with Tools (`services/rag_enhanced/rag_with_tools.py`)

Combines vector search with tool calling.

```python
from services.rag_enhanced.rag_with_tools import RAGWithTools

rag = RAGWithTools(
    project_id="my-project",
    vector_search=vector_search_client,
    embedding_model=embedding_model,
    enable_tools=True
)

await rag.initialize_tools()

# Query with RAG + tools
result = await rag.query(
    question="What were our Q4 sales and how does it compare to Q3?",
    account_id="acc-123",
    use_tools=True
)

print(result["answer"])  # Generated answer
print(result["sources"])  # Retrieved documents
print(result["tool_calls"])  # Database queries executed
```

## Configuration

### Environment Variables

Add to `.env.gcp`:

```bash
# Enable MCP integration
MCP_ENABLED=true

# Individual MCP servers
MCP_IV_CVGEN_ENABLED=true
MCP_IV_CVGEN_WORKSPACE=./workspace
MCP_IV_CVGEN_PROFILE_ID=default

MCP_DATABASE_ENABLED=true
DATABASE_URL=postgresql://user:pass@host:5432/db

MCP_FILESYSTEM_ENABLED=true
MCP_FILESYSTEM_ROOT=./data

MCP_WEBSEARCH_ENABLED=true
BRAVE_API_KEY=your-brave-api-key

MCP_GITHUB_ENABLED=true
GITHUB_TOKEN=your-github-token
```

### MCP Server Configuration

Servers are configured in `services/rag_enhanced/mcp_config.py`:

```python
def get_mcp_servers_config() -> list[dict[str, Any]]:
    servers = []

    if os.getenv("MCP_CUSTOM_ENABLED") == "true":
        servers.append({
            "name": "custom-tools",
            "command": "python",
            "args": ["-m", "custom_mcp_server"],
            "env": {
                "API_KEY": os.getenv("CUSTOM_API_KEY"),
            }
        })

    return servers
```

## Available MCP Servers

### 1. iv-cvgen (Resume Generation & Task Management)

**Tools**:
- `create_task`: Create and track tasks
- `update_task`: Update task status
- `generate_resume`: Generate tailored resumes
- `analyze_job_match`: Match skills to job requirements
- `get_relevant_experience`: Filter experience by relevance

**Use Cases**:
- Job application assistance
- Task and project management
- Skills gap analysis

**Example**:
```python
result = await rag.query(
    question="Analyze this job posting and tell me if I'm a good fit",
    account_id="user-123",
    use_tools=True
)
# LLM will call: analyze_job_match, get_relevant_experience
```

### 2. Database (PostgreSQL/MySQL)

**Tools**:
- `query`: Execute SQL queries
- `list_tables`: Get table schemas
- `describe_table`: Get column information

**Use Cases**:
- Business intelligence queries
- Data analysis
- Reporting

**Example**:
```python
result = await rag.query(
    question="Show me top 5 customers by revenue last quarter",
    account_id="company-456",
    use_tools=True
)
# LLM will call: query("SELECT customer, SUM(revenue) ...")
```

### 3. Filesystem

**Tools**:
- `read_file`: Read file contents
- `write_file`: Write to files
- `list_directory`: List files and folders

**Use Cases**:
- Document analysis
- File management
- Data ingestion

### 4. Web Search (Brave)

**Tools**:
- `search`: Web search with current results

**Use Cases**:
- Finding current information
- Market research
- News updates

### 5. GitHub

**Tools**:
- `create_issue`: Create GitHub issues
- `list_prs`: List pull requests
- `get_file`: Get file contents from repos

**Use Cases**:
- Code analysis
- Issue tracking
- Repository management

## Usage Examples

### Example 1: RAG + Database Tools

```python
from services.rag_enhanced.rag_with_tools import RAGWithTools

rag = RAGWithTools(
    project_id="my-project",
    vector_search=vector_search,
    embedding_model=embedder,
    enable_tools=True
)

await rag.initialize_tools()

# User asks a question requiring both RAG and database access
result = await rag.query(
    question="What were the main topics discussed in our Q4 meetings, and how much revenue did we generate in Q4?",
    account_id="company-123",
    use_tools=True
)

# Process:
# 1. Vector search retrieves meeting notes documents
# 2. LLM reads meeting notes from context
# 3. LLM calls database__query to get Q4 revenue
# 4. LLM combines both sources in final answer

print(result["answer"])
# "Based on your Q4 meeting notes, the main topics discussed were:
#  - Product roadmap for 2025
#  - Customer feedback analysis
#  - Team expansion plans
#
#  Q4 revenue was $2.3M according to your database."
```

### Example 2: Streaming with Tools

```python
async for event in rag.query_stream(
    question="Search for recent AI papers and summarize key findings",
    account_id="research-team",
    use_tools=True
):
    if event["type"] == "sources":
        print(f"Retrieved {len(event['sources'])} documents")

    elif event["type"] == "tool_call":
        print(f"Calling tool: {event['tool']}")

    elif event["type"] == "tool_result":
        print(f"Tool result: {event['result']}")

    elif event["type"] == "text":
        print(event["content"], end="", flush=True)

    elif event["type"] == "done":
        print("\n\nFinal answer:", event["answer"])
```

### Example 3: Task Management with iv-cvgen

```python
# User: "Create a task to apply for the Senior Engineer position at Google"

result = await rag.query(
    question="Create a task to apply for the Senior Engineer position at Google",
    account_id="job-seeker-789",
    use_tools=True
)

# LLM will:
# 1. Call: iv-cvgen__create_task
# 2. Call: iv-cvgen__analyze_job_match (if job description provided)
# 3. Return task ID and match score

print(result["answer"])
# "I've created task #42: 'Apply for Senior Engineer at Google'.
#  Based on your profile, you have an 85% match with this position.
#  Your strong experience in Python and distributed systems aligns well."
```

### Example 4: Multi-Tool Workflow

```python
# Complex question requiring multiple tools

result = await rag.query(
    question="""
    1. Search for current market trends in AI/ML
    2. Check our Q4 revenue
    3. Create a task to explore opportunities in top trending areas
    """,
    account_id="strategy-team",
    use_tools=True
)

# Tool calling sequence:
# 1. websearch__search("AI ML market trends 2025")
# 2. database__query("SELECT SUM(revenue) FROM sales WHERE quarter='Q4'")
# 3. iv-cvgen__create_task(title="Explore AI opportunities", ...)

print(result["tool_calls"])
# [
#   {"tool": "websearch__search", "result": "..."},
#   {"tool": "database__query", "result": [{"total": 2300000}]},
#   {"tool": "iv-cvgen__create_task", "result": {"task_id": "43"}}
# ]
```

## Deployment

### Local Development

```bash
# 1. Install dependencies
pip install -e ".[gcp]"

# 2. Configure environment
export MCP_ENABLED=true
export MCP_DATABASE_ENABLED=true
export DATABASE_URL="postgresql://localhost/mydb"

# 3. Run RAG service
python -m services.rag_enhanced.main
```

### GCP Production

1. **Update Cloud Run deployment** (`deploy/gcp/deploy_services.sh`):

```bash
gcloud run deploy rag-enhanced \
  --set-env-vars="MCP_ENABLED=true" \
  --set-env-vars="MCP_DATABASE_ENABLED=true" \
  --update-secrets="DATABASE_URL=database-url:latest"
```

2. **Store secrets in Secret Manager**:

```bash
echo -n "postgresql://..." | \
  gcloud secrets create database-url --data-file=-

echo -n "brave-api-key" | \
  gcloud secrets create brave-api-key --data-file=-
```

## Security Considerations

### 1. Tool Access Control

MCP tools can access sensitive data. Implement access controls:

```python
# Only allow specific tools per account
ACCOUNT_TOOL_PERMISSIONS = {
    "admin-users": ["*"],  # All tools
    "sales-team": ["database__query", "websearch__search"],
    "developers": ["github__*", "filesystem__*"],
}

def filter_tools_by_account(account_id: str, tools: list) -> list:
    allowed_patterns = ACCOUNT_TOOL_PERMISSIONS.get(account_id, [])
    # Filter tools based on permissions
    return filtered_tools
```

### 2. Rate Limiting

Prevent abuse with rate limits:

```python
# In mcp_client.py
from slowapi import Limiter

limiter = Limiter(key_func=get_account_id)

@limiter.limit("100/hour")
async def call_tool(self, tool_name: str, arguments: dict):
    # Tool execution with rate limiting
```

### 3. Input Validation

Validate tool arguments:

```python
def validate_tool_args(tool_name: str, args: dict) -> bool:
    # Validate SQL queries
    if tool_name == "database__query":
        query = args.get("query", "")
        if any(dangerous in query.upper() for dangerous in ["DROP", "DELETE", "TRUNCATE"]):
            raise ValueError("Dangerous SQL operation not allowed")

    return True
```

### 4. Audit Logging

Log all tool executions:

```python
logger.info(
    "Tool executed",
    extra={
        "account_id": account_id,
        "tool": tool_name,
        "arguments": arguments,
        "result_size": len(str(result)),
        "timestamp": datetime.utcnow()
    }
)
```

## Troubleshooting

### Tools Not Available

**Issue**: LLM doesn't use tools
**Solution**:
- Check `MCP_ENABLED=true`
- Verify MCP servers started: `await rag.initialize_tools()`
- Check logs for MCP server errors

### Tool Execution Fails

**Issue**: Tool calls return errors
**Solution**:
- Verify environment variables (API keys, database URLs)
- Check MCP server logs
- Validate tool arguments match schema

### Max Iterations Reached

**Issue**: "Maximum tool iterations reached"
**Solution**:
- Increase `max_tool_iterations` parameter
- Simplify the question
- Check if tool is stuck in loop

## Best Practices

1. **Start Simple**: Enable one MCP server at a time
2. **Test Tools**: Verify tool execution before enabling in production
3. **Monitor Usage**: Track tool calls and costs
4. **Set Limits**: Configure max iterations and timeouts
5. **Cache Results**: Cache frequently used tool results
6. **Provide Context**: Give LLM clear instructions on when to use tools

## Next Steps

- Add custom MCP servers for your specific use case
- Implement tool result caching for performance
- Create domain-specific tool prompts
- Add tool execution analytics and monitoring
