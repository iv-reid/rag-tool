"""
MCP (Model Context Protocol) Configuration for RAG Service.

Configures external tool servers that LLMs can access via function calling.
Enables agentic workflows with access to databases, APIs, and custom tools.
"""

import os
from typing import Any


def get_mcp_servers_config() -> list[dict[str, Any]]:
    """
    Get MCP server configuration from environment.

    Returns:
        List of MCP server configs:
        [
            {
                "name": "server-name",
                "command": "python",
                "args": ["-m", "module"],
                "env": {"VAR": "value"}
            }
        ]
    """
    # Check if MCP is enabled
    if not os.getenv("MCP_ENABLED", "false").lower() == "true":
        return []

    servers = []

    # Example: iv-cvgen MCP server (resume generation and task management)
    if os.getenv("MCP_IV_CVGEN_ENABLED", "false").lower() == "true":
        servers.append({
            "name": "iv-cvgen",
            "command": "python",
            "args": ["-m", "iv_cvgen.server"],
            "env": {
                "WORKSPACE_PATH": os.getenv("MCP_IV_CVGEN_WORKSPACE", "./workspace"),
                "PROFILE_ID": os.getenv("MCP_IV_CVGEN_PROFILE_ID", "default"),
            }
        })

    # Example: Database MCP server
    if os.getenv("MCP_DATABASE_ENABLED", "false").lower() == "true":
        servers.append({
            "name": "database",
            "command": "mcp-server-postgres",
            "args": [],
            "env": {
                "DATABASE_URL": os.getenv("DATABASE_URL", ""),
            }
        })

    # Example: Filesystem MCP server
    if os.getenv("MCP_FILESYSTEM_ENABLED", "false").lower() == "true":
        servers.append({
            "name": "filesystem",
            "command": "mcp-server-filesystem",
            "args": [os.getenv("MCP_FILESYSTEM_ROOT", "./data")],
            "env": {}
        })

    # Example: Web search MCP server
    if os.getenv("MCP_WEBSEARCH_ENABLED", "false").lower() == "true":
        servers.append({
            "name": "websearch",
            "command": "mcp-server-brave-search",
            "args": [],
            "env": {
                "BRAVE_API_KEY": os.getenv("BRAVE_API_KEY", ""),
            }
        })

    # Example: GitHub MCP server
    if os.getenv("MCP_GITHUB_ENABLED", "false").lower() == "true":
        servers.append({
            "name": "github",
            "command": "mcp-server-github",
            "args": [],
            "env": {
                "GITHUB_TOKEN": os.getenv("GITHUB_TOKEN", ""),
            }
        })

    return servers


# Tool categories for organizing available tools
TOOL_CATEGORIES = {
    "task_management": [
        "iv-cvgen__create_task",
        "iv-cvgen__get_task",
        "iv-cvgen__update_task",
        "iv-cvgen__list_tasks",
        "iv-cvgen__start_task",
        "iv-cvgen__complete_task",
    ],
    "resume_generation": [
        "iv-cvgen__create_resume_task",
        "iv-cvgen__generate_resume",
        "iv-cvgen__analyze_job_match",
        "iv-cvgen__get_relevant_experience",
        "iv-cvgen__get_skills_for_job",
    ],
    "workspace": [
        "iv-cvgen__get_workspace_status",
        "iv-cvgen__list_workspace_files",
        "iv-cvgen__get_file_contents",
    ],
    "database": [
        "database__query",
        "database__list_tables",
        "database__describe_table",
    ],
    "filesystem": [
        "filesystem__read_file",
        "filesystem__write_file",
        "filesystem__list_directory",
    ],
    "websearch": [
        "websearch__search",
    ],
    "github": [
        "github__create_issue",
        "github__list_prs",
        "github__get_file",
    ],
}


def get_enabled_tool_categories() -> list[str]:
    """
    Get list of enabled tool categories based on MCP server config.

    Returns:
        List of category names (e.g., ["task_management", "resume_generation"])
    """
    servers = get_mcp_servers_config()
    server_names = {s["name"] for s in servers}

    enabled_categories = []

    # Map server names to tool categories
    if "iv-cvgen" in server_names:
        enabled_categories.extend(["task_management", "resume_generation", "workspace"])

    if "database" in server_names:
        enabled_categories.append("database")

    if "filesystem" in server_names:
        enabled_categories.append("filesystem")

    if "websearch" in server_names:
        enabled_categories.append("websearch")

    if "github" in server_names:
        enabled_categories.append("github")

    return enabled_categories


# System prompts for different tool usage scenarios
TOOL_USAGE_PROMPTS = {
    "task_management": """
You have access to task management tools. You can:
- Create and track tasks
- Update task status and progress
- List tasks by status or assignee
- Mark tasks as complete

Use these tools when users ask you to manage their work or track progress.
""",

    "resume_generation": """
You have access to resume generation tools. You can:
- Analyze job postings to identify required skills
- Match candidate profiles to job requirements
- Generate tailored resumes based on job descriptions
- Retrieve relevant experience and skills

Use these tools when users ask for help with job applications or resume creation.
""",

    "workspace": """
You have access to workspace tools. You can:
- Check workspace status and structure
- List files in directories
- Read file contents

Use these tools when you need to understand the user's workspace or access files.
""",

    "database": """
You have access to database tools. You can:
- Query databases using SQL
- List available tables
- Describe table schemas

Use these tools when users ask questions about data or need database queries.
""",

    "websearch": """
You have access to web search tools. You can:
- Search the internet for current information
- Find recent news and updates

Use these tools when you need up-to-date information beyond your training data.
""",
}


def get_system_prompt_with_tools() -> str:
    """
    Generate system prompt that describes available tools.

    Returns:
        System prompt string with tool descriptions
    """
    enabled_categories = get_enabled_tool_categories()

    if not enabled_categories:
        return ""

    prompt_parts = [
        "You are an AI assistant with access to external tools.",
        "",
        "Available tools:",
    ]

    for category in enabled_categories:
        if category in TOOL_USAGE_PROMPTS:
            prompt_parts.append(TOOL_USAGE_PROMPTS[category])

    prompt_parts.extend([
        "",
        "When you need to use a tool:",
        "1. Think about which tool can help answer the user's question",
        "2. Call the tool with appropriate parameters",
        "3. Use the tool's response to formulate your answer",
        "4. You can call multiple tools in sequence if needed",
        "",
        "Always explain what you're doing when you use tools.",
    ])

    return "\n".join(prompt_parts)
