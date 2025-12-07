"""
MCP (Model Context Protocol) Client Adapter.

Enables LLMs to access external tools and data sources via MCP servers.
Integrates with Vertex AI function calling for agentic workflows.
"""

import asyncio
import json
import logging
import subprocess
from typing import Any, Optional

logger = logging.getLogger(__name__)


class MCPClient:
    """
    MCP client for tool calling integration.

    Connects to MCP servers and provides tools to LLMs via function calling.
    """

    def __init__(self, server_config: dict[str, Any]):
        """
        Initialize MCP client.

        Args:
            server_config: MCP server configuration
                {
                    "name": "server-name",
                    "command": "python",
                    "args": ["-m", "mcp_server"],
                    "env": {"VAR": "value"}
                }
        """
        self.server_name = server_config["name"]
        self.command = server_config["command"]
        self.args = server_config.get("args", [])
        self.env = server_config.get("env", {})
        self.process: Optional[subprocess.Popen] = None
        self._tools_cache: Optional[list[dict]] = None

        logger.info(
            f"MCP client initialized for server: {self.server_name}",
            extra={"command": self.command, "args": self.args}
        )

    async def connect(self) -> None:
        """Start MCP server process."""
        try:
            # Start MCP server as subprocess
            import os
            env = os.environ.copy()
            env.update(self.env)

            self.process = subprocess.Popen(
                [self.command] + self.args,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=env,
                text=True
            )

            logger.info(f"MCP server started: {self.server_name}")

            # Initialize connection handshake
            await self._send_request({
                "jsonrpc": "2.0",
                "method": "initialize",
                "params": {
                    "protocolVersion": "1.0",
                    "clientInfo": {
                        "name": "stream-lakehouse-rag",
                        "version": "2.0.0"
                    }
                },
                "id": 1
            })

        except Exception as e:
            logger.error(f"Failed to start MCP server: {e}")
            raise

    async def _send_request(self, request: dict) -> dict:
        """Send JSON-RPC request to MCP server."""
        if not self.process:
            raise RuntimeError("MCP server not started")

        # Send request
        request_json = json.dumps(request) + "\n"
        self.process.stdin.write(request_json)
        self.process.stdin.flush()

        # Read response
        response_line = self.process.stdout.readline()
        if not response_line:
            raise RuntimeError("No response from MCP server")

        response = json.loads(response_line)

        if "error" in response:
            raise RuntimeError(f"MCP error: {response['error']}")

        return response.get("result", {})

    async def list_tools(self) -> list[dict[str, Any]]:
        """
        List available tools from MCP server.

        Returns:
            List of tool definitions in MCP format:
            [
                {
                    "name": "tool_name",
                    "description": "Tool description",
                    "inputSchema": {
                        "type": "object",
                        "properties": {...},
                        "required": [...]
                    }
                }
            ]
        """
        if self._tools_cache:
            return self._tools_cache

        try:
            result = await self._send_request({
                "jsonrpc": "2.0",
                "method": "tools/list",
                "params": {},
                "id": 2
            })

            tools = result.get("tools", [])
            self._tools_cache = tools

            logger.info(
                f"Listed {len(tools)} tools from {self.server_name}",
                extra={"tools": [t["name"] for t in tools]}
            )

            return tools

        except Exception as e:
            logger.error(f"Failed to list tools: {e}")
            return []

    async def call_tool(
        self,
        tool_name: str,
        arguments: dict[str, Any]
    ) -> Any:
        """
        Execute a tool via MCP.

        Args:
            tool_name: Name of the tool to call
            arguments: Tool arguments as dict

        Returns:
            Tool execution result
        """
        try:
            result = await self._send_request({
                "jsonrpc": "2.0",
                "method": "tools/call",
                "params": {
                    "name": tool_name,
                    "arguments": arguments
                },
                "id": 3
            })

            logger.info(
                f"Tool executed: {tool_name}",
                extra={"arguments": arguments, "server": self.server_name}
            )

            return result.get("content", [])

        except Exception as e:
            logger.error(
                f"Tool execution failed: {tool_name}",
                extra={"error": str(e), "arguments": arguments}
            )
            raise

    async def disconnect(self) -> None:
        """Stop MCP server process."""
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()

            logger.info(f"MCP server stopped: {self.server_name}")
            self.process = None

    def __enter__(self):
        """Context manager entry."""
        asyncio.run(self.connect())
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        asyncio.run(self.disconnect())


class MCPToolRegistry:
    """
    Registry for managing multiple MCP servers and their tools.

    Provides unified access to tools from multiple MCP sources.
    """

    def __init__(self):
        """Initialize tool registry."""
        self.clients: dict[str, MCPClient] = {}
        self.tools: dict[str, dict] = {}  # tool_name -> tool_definition

    async def add_server(self, server_config: dict[str, Any]) -> None:
        """
        Add MCP server to registry.

        Args:
            server_config: Server configuration dict
        """
        client = MCPClient(server_config)
        await client.connect()

        server_name = server_config["name"]
        self.clients[server_name] = client

        # Load tools from server
        tools = await client.list_tools()
        for tool in tools:
            # Prefix tool name with server name to avoid conflicts
            full_tool_name = f"{server_name}__{tool['name']}"
            self.tools[full_tool_name] = {
                "server": server_name,
                "definition": tool
            }

        logger.info(
            f"Added MCP server: {server_name}",
            extra={"tools_count": len(tools)}
        )

    async def call_tool(self, tool_name: str, arguments: dict) -> Any:
        """
        Call a tool from any registered server.

        Args:
            tool_name: Full tool name (server__tool_name)
            arguments: Tool arguments

        Returns:
            Tool execution result
        """
        if tool_name not in self.tools:
            raise ValueError(f"Tool not found: {tool_name}")

        tool_info = self.tools[tool_name]
        server_name = tool_info["server"]
        client = self.clients[server_name]

        # Extract original tool name (remove server prefix)
        original_name = tool_name.split("__", 1)[1]

        return await client.call_tool(original_name, arguments)

    def get_all_tools(self) -> list[dict]:
        """
        Get all tools from all servers.

        Returns:
            List of tool definitions
        """
        return [
            {
                "name": tool_name,
                "server": tool_info["server"],
                **tool_info["definition"]
            }
            for tool_name, tool_info in self.tools.items()
        ]

    def convert_to_vertex_ai_format(self) -> list[dict]:
        """
        Convert MCP tools to Vertex AI function calling format.

        Returns:
            List of function declarations for Vertex AI
        """
        vertex_tools = []

        for tool_name, tool_info in self.tools.items():
            definition = tool_info["definition"]

            # Convert MCP schema to Vertex AI function declaration
            vertex_tool = {
                "name": tool_name.replace("-", "_"),  # Vertex AI doesn't allow hyphens
                "description": definition.get("description", ""),
                "parameters": definition.get("inputSchema", {
                    "type": "object",
                    "properties": {},
                    "required": []
                })
            }

            vertex_tools.append(vertex_tool)

        return vertex_tools

    async def cleanup(self) -> None:
        """Disconnect all MCP clients."""
        for client in self.clients.values():
            await client.disconnect()

        self.clients.clear()
        self.tools.clear()

        logger.info("All MCP servers disconnected")
