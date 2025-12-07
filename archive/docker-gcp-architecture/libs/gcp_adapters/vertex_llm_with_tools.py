"""
Vertex AI LLM with Tool Calling Support.

Extends VertexLLM with MCP tool integration for agentic workflows.
Enables LLMs to call external tools and iteratively solve complex tasks.
"""

import json
import logging
from typing import Any, AsyncIterator, Optional

import vertexai
from vertexai.generative_models import (
    FunctionDeclaration,
    GenerationConfig,
    GenerativeModel,
    Part,
    Tool,
)

from libs.gcp_adapters.mcp_client import MCPToolRegistry

logger = logging.getLogger(__name__)


class VertexLLMWithTools:
    """
    Vertex AI LLM with MCP tool calling integration.

    Supports multi-turn conversations with automatic tool execution.
    """

    def __init__(
        self,
        project_id: str,
        location: str = "us-central1",
        model_name: str = "gemini-1.5-flash",
        tool_registry: Optional[MCPToolRegistry] = None,
        max_tool_iterations: int = 10,
    ):
        """
        Initialize Vertex AI LLM with tools.

        Args:
            project_id: GCP project ID
            location: GCP region
            model_name: Vertex AI model name
            tool_registry: MCP tool registry
            max_tool_iterations: Max tool calling iterations
        """
        self.project_id = project_id
        self.location = location
        self.model_name = model_name
        self.tool_registry = tool_registry
        self.max_tool_iterations = max_tool_iterations

        # Initialize Vertex AI
        vertexai.init(project=project_id, location=location)

        # Generation config
        self.generation_config = GenerationConfig(
            temperature=0.7,
            top_p=0.95,
            top_k=40,
            max_output_tokens=2048,
        )

        # Create model with tools
        self.tools = self._create_tools() if tool_registry else []
        self.model = GenerativeModel(
            model_name,
            generation_config=self.generation_config,
            tools=self.tools if self.tools else None,
        )

        logger.info(
            f"VertexLLMWithTools initialized",
            extra={
                "model": model_name,
                "tools_count": len(self.tools),
                "project_id": project_id
            }
        )

    def _create_tools(self) -> list[Tool]:
        """Convert MCP tools to Vertex AI Tool format."""
        if not self.tool_registry:
            return []

        vertex_functions = self.tool_registry.convert_to_vertex_ai_format()

        # Convert to FunctionDeclaration objects
        function_declarations = []
        for func in vertex_functions:
            function_declarations.append(
                FunctionDeclaration(
                    name=func["name"],
                    description=func["description"],
                    parameters=func["parameters"]
                )
            )

        # Wrap in Tool object
        return [Tool(function_declarations=function_declarations)]

    async def generate_with_tools(
        self,
        prompt: str,
        context: Optional[str] = None,
        chat_history: Optional[list[dict]] = None,
    ) -> dict[str, Any]:
        """
        Generate response with automatic tool calling.

        Implements agentic loop:
        1. Send prompt to LLM
        2. If LLM requests tool call, execute it
        3. Send tool result back to LLM
        4. Repeat until LLM provides final answer

        Args:
            prompt: User prompt
            context: Optional context for RAG
            chat_history: Previous chat messages

        Returns:
            {
                "response": "Final answer text",
                "tool_calls": [list of tool calls made],
                "iterations": number of tool calling iterations
            }
        """
        # Build full prompt
        full_prompt = prompt
        if context:
            full_prompt = f"Context:\n{context}\n\nQuestion: {prompt}"

        # Start chat session
        chat = self.model.start_chat(history=chat_history or [])

        tool_calls_made = []
        iteration = 0

        while iteration < self.max_tool_iterations:
            iteration += 1

            # Send message to LLM
            response = chat.send_message(full_prompt)

            # Check if LLM wants to call a tool
            function_calls = []
            for part in response.candidates[0].content.parts:
                if part.function_call:
                    function_calls.append(part.function_call)

            if not function_calls:
                # LLM provided final answer
                final_text = response.text
                logger.info(
                    "Tool calling completed",
                    extra={
                        "iterations": iteration,
                        "tool_calls": len(tool_calls_made)
                    }
                )

                return {
                    "response": final_text,
                    "tool_calls": tool_calls_made,
                    "iterations": iteration
                }

            # Execute tool calls
            tool_responses = []
            for func_call in function_calls:
                tool_name = func_call.name
                tool_args = dict(func_call.args)

                logger.info(
                    f"Executing tool: {tool_name}",
                    extra={"arguments": tool_args, "iteration": iteration}
                )

                try:
                    # Call MCP tool
                    result = await self.tool_registry.call_tool(
                        tool_name,
                        tool_args
                    )

                    tool_calls_made.append({
                        "tool": tool_name,
                        "arguments": tool_args,
                        "result": result
                    })

                    # Create function response
                    tool_responses.append(
                        Part.from_function_response(
                            name=tool_name,
                            response={"result": result}
                        )
                    )

                except Exception as e:
                    logger.error(
                        f"Tool execution failed: {tool_name}",
                        extra={"error": str(e)}
                    )

                    # Send error back to LLM
                    tool_responses.append(
                        Part.from_function_response(
                            name=tool_name,
                            response={"error": str(e)}
                        )
                    )

            # Send tool results back to LLM
            full_prompt = tool_responses

        # Max iterations reached
        logger.warning(
            f"Max tool iterations reached: {self.max_tool_iterations}",
            extra={"tool_calls": len(tool_calls_made)}
        )

        return {
            "response": "Maximum tool calling iterations reached. Unable to complete task.",
            "tool_calls": tool_calls_made,
            "iterations": iteration,
            "error": "MAX_ITERATIONS_REACHED"
        }

    async def generate_stream_with_tools(
        self,
        prompt: str,
        context: Optional[str] = None,
    ) -> AsyncIterator[dict]:
        """
        Generate streaming response with tool calling.

        Yields events during generation and tool execution.

        Args:
            prompt: User prompt
            context: Optional context

        Yields:
            Event dicts:
            - {"type": "text", "content": "chunk"}
            - {"type": "tool_call", "tool": "name", "args": {}}
            - {"type": "tool_result", "tool": "name", "result": {}}
            - {"type": "done", "response": "final"}
        """
        full_prompt = prompt
        if context:
            full_prompt = f"Context:\n{context}\n\nQuestion: {prompt}"

        chat = self.model.start_chat()
        iteration = 0

        while iteration < self.max_tool_iterations:
            iteration += 1

            # Stream response
            response_stream = chat.send_message(full_prompt, stream=True)

            function_calls = []
            text_chunks = []

            for chunk in response_stream:
                # Check for function calls
                for part in chunk.candidates[0].content.parts:
                    if part.function_call:
                        function_calls.append(part.function_call)
                        yield {
                            "type": "tool_call",
                            "tool": part.function_call.name,
                            "args": dict(part.function_call.args)
                        }
                    elif part.text:
                        text_chunks.append(part.text)
                        yield {
                            "type": "text",
                            "content": part.text
                        }

            if not function_calls:
                # Final answer
                yield {
                    "type": "done",
                    "response": "".join(text_chunks),
                    "iterations": iteration
                }
                return

            # Execute tools
            tool_responses = []
            for func_call in function_calls:
                tool_name = func_call.name
                tool_args = dict(func_call.args)

                try:
                    result = await self.tool_registry.call_tool(
                        tool_name,
                        tool_args
                    )

                    yield {
                        "type": "tool_result",
                        "tool": tool_name,
                        "result": result
                    }

                    tool_responses.append(
                        Part.from_function_response(
                            name=tool_name,
                            response={"result": result}
                        )
                    )

                except Exception as e:
                    yield {
                        "type": "tool_error",
                        "tool": tool_name,
                        "error": str(e)
                    }

                    tool_responses.append(
                        Part.from_function_response(
                            name=tool_name,
                            response={"error": str(e)}
                        )
                    )

            full_prompt = tool_responses

        yield {
            "type": "error",
            "message": "Maximum tool iterations reached",
            "iterations": iteration
        }
