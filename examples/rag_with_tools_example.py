"""
Example: RAG with MCP Tool Calling

Demonstrates how to use the RAG service with external tool access.
"""

import asyncio
import os

# Set environment variables for testing
os.environ["GCP_PROJECT_ID"] = "test-project"
os.environ["MCP_ENABLED"] = "true"
os.environ["MCP_DATABASE_ENABLED"] = "true"


async def example_basic_rag_with_tools():
    """Example 1: Basic RAG query with tool calling enabled."""
    from services.rag_enhanced.rag_with_tools import RAGWithTools

    # Initialize RAG with tools
    rag = RAGWithTools(
        project_id="my-project",
        location="us-central1",
        enable_tools=True
    )

    # Initialize MCP servers
    await rag.initialize_tools()

    # Query with tool calling
    result = await rag.query(
        question="What were our Q4 sales numbers and how do they compare to Q3?",
        account_id="company-123",
        use_tools=True
    )

    print("Answer:", result["answer"])
    print("\nSources used:", len(result["sources"]))
    print("Tools called:", len(result["tool_calls"]))

    for i, tool_call in enumerate(result["tool_calls"], 1):
        print(f"\n  Tool {i}: {tool_call['tool']}")
        print(f"    Arguments: {tool_call['arguments']}")
        print(f"    Result: {tool_call['result'][:100]}...")  # First 100 chars

    await rag.cleanup()


async def example_streaming_with_tools():
    """Example 2: Streaming response with tool execution updates."""
    from services.rag_enhanced.rag_with_tools import RAGWithTools

    rag = RAGWithTools(
        project_id="my-project",
        enable_tools=True
    )

    await rag.initialize_tools()

    print("Streaming response...\n")

    async for event in rag.query_stream(
        question="Search for recent AI developments and create a summary report",
        account_id="research-team",
        use_tools=True
    ):
        if event["type"] == "sources":
            print(f"📚 Retrieved {len(event['sources'])} relevant documents")

        elif event["type"] == "tool_call":
            print(f"🔧 Calling tool: {event['tool']}")
            print(f"   Args: {event['args']}")

        elif event["type"] == "tool_result":
            print(f"✅ Tool completed: {event['tool']}")

        elif event["type"] == "tool_error":
            print(f"❌ Tool error: {event['tool']} - {event['error']}")

        elif event["type"] == "text":
            print(event["content"], end="", flush=True)

        elif event["type"] == "done":
            print("\n\n✨ Generation complete!")

    await rag.cleanup()


async def example_tool_registry():
    """Example 3: Using MCP tool registry directly."""
    from libs.gcp_adapters.mcp_client import MCPToolRegistry

    # Create registry
    registry = MCPToolRegistry()

    # Add MCP servers
    await registry.add_server({
        "name": "database",
        "command": "mcp-server-postgres",
        "args": [],
        "env": {"DATABASE_URL": "postgresql://localhost/mydb"}
    })

    await registry.add_server({
        "name": "filesystem",
        "command": "mcp-server-filesystem",
        "args": ["./data"],
        "env": {}
    })

    # List all available tools
    tools = registry.get_all_tools()
    print(f"Available tools: {len(tools)}")

    for tool in tools:
        print(f"\n  - {tool['name']}")
        print(f"    Server: {tool['server']}")
        print(f"    Description: {tool['description']}")

    # Call a tool directly
    result = await registry.call_tool(
        "database__query",
        {"query": "SELECT COUNT(*) FROM users"}
    )

    print(f"\nTool result: {result}")

    # Get tools in Vertex AI format
    vertex_tools = registry.convert_to_vertex_ai_format()
    print(f"\nVertex AI format: {len(vertex_tools)} function declarations")

    await registry.cleanup()


async def example_llm_with_tools():
    """Example 4: Using Vertex AI LLM with tools directly."""
    from libs.gcp_adapters.mcp_client import MCPToolRegistry
    from libs.gcp_adapters.vertex_llm_with_tools import VertexLLMWithTools

    # Setup tool registry
    registry = MCPToolRegistry()
    await registry.add_server({
        "name": "calculator",
        "command": "mcp-server-calculator",
        "args": [],
        "env": {}
    })

    # Create LLM with tools
    llm = VertexLLMWithTools(
        project_id="my-project",
        model_name="gemini-1.5-flash",
        tool_registry=registry,
        max_tool_iterations=5
    )

    # Multi-step math problem requiring tools
    result = await llm.generate_with_tools(
        prompt="""
        Calculate the following:
        1. What is 15% of 2,500?
        2. Add that result to 1,200
        3. Divide the final number by 12
        """,
        context=None
    )

    print("Answer:", result["response"])
    print(f"\nTool iterations: {result['iterations']}")
    print(f"Tools used: {len(result['tool_calls'])}")

    await registry.cleanup()


async def example_with_account_permissions():
    """Example 5: Tool access control by account."""

    # Define which tools each account can access
    ACCOUNT_PERMISSIONS = {
        "admin": ["*"],  # All tools
        "sales": ["database__query", "websearch__search"],
        "developers": ["github__*", "filesystem__*"],
        "analysts": ["database__query"],
    }

    def filter_tools_for_account(account_id: str, all_tools: list) -> list:
        """Filter tools based on account permissions."""
        allowed_patterns = ACCOUNT_PERMISSIONS.get(account_id, [])

        if "*" in allowed_patterns:
            return all_tools

        filtered = []
        for tool in all_tools:
            tool_name = tool["name"]

            for pattern in allowed_patterns:
                if pattern.endswith("*"):
                    # Wildcard match
                    prefix = pattern[:-1]
                    if tool_name.startswith(prefix):
                        filtered.append(tool)
                        break
                elif tool_name == pattern:
                    # Exact match
                    filtered.append(tool)
                    break

        return filtered

    # Example usage
    all_tools = [
        {"name": "database__query"},
        {"name": "github__create_issue"},
        {"name": "github__list_prs"},
        {"name": "websearch__search"},
    ]

    print("Sales team tools:", [t["name"] for t in filter_tools_for_account("sales", all_tools)])
    print("Developer tools:", [t["name"] for t in filter_tools_for_account("developers", all_tools)])
    print("Analyst tools:", [t["name"] for t in filter_tools_for_account("analysts", all_tools)])


async def main():
    """Run all examples."""
    print("=" * 80)
    print("RAG with MCP Tools - Examples")
    print("=" * 80)

    # Note: These examples require actual MCP servers to be running
    # Uncomment to run when servers are available

    # print("\n\n1. Basic RAG with Tools")
    # print("-" * 80)
    # await example_basic_rag_with_tools()

    # print("\n\n2. Streaming with Tools")
    # print("-" * 80)
    # await example_streaming_with_tools()

    # print("\n\n3. Tool Registry")
    # print("-" * 80)
    # await example_tool_registry()

    # print("\n\n4. LLM with Tools")
    # print("-" * 80)
    # await example_llm_with_tools()

    print("\n\n5. Account Permissions")
    print("-" * 80)
    await example_with_account_permissions()

    print("\n\n" + "=" * 80)
    print("Examples complete!")
    print("=" * 80)


if __name__ == "__main__":
    asyncio.run(main())
