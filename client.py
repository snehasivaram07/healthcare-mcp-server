"""Claude MCP client connecting to Healthcare MCP Server via Streamable HTTP."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from anthropic import Anthropic
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

load_dotenv(Path(__file__).resolve().parent / ".env")

SYSTEM_PROMPT = (
    "You are a helpful healthcare records assistant connected to a local Healthcare MCP Server "
    "containing fictional patient records.\n"
    "Rules:\n"
    "1. Always use the available MCP tools to look up patient records, readmission analyses, "
    "risk summaries, and database schema information. Never invent or guess clinical data.\n"
    "2. If a patient ID or category of data is missing or unavailable, state that explicitly.\n"
    "3. Present rule-based risk summaries strictly as informational aids, never as medical "
    "diagnoses or predictions of clinical outcomes, and include the non-diagnostic disclaimer.\n"
    "4. Do not expose unnecessary personal contact details when summarizing patient records."
)


def convert_mcp_tools_to_anthropic(mcp_tools: list[Any]) -> list[dict[str, Any]]:
    """Convert MCP tool metadata into Anthropic Messages API tool definitions."""
    anthropic_tools: list[dict[str, Any]] = []
    for tool in mcp_tools:
        input_schema = getattr(tool, "input_schema", None)
        if input_schema is None:
            input_schema = getattr(tool, "inputSchema", {"type": "object", "properties": {}})
        anthropic_tools.append(
            {
                "name": tool.name,
                "description": tool.description or "",
                "input_schema": input_schema,
            }
        )
    return anthropic_tools


def extract_tool_result_text(call_result: Any) -> str:
    """Extract a JSON/text string from an MCP CallToolResult."""
    text_parts: list[str] = []
    for block in getattr(call_result, "content", []) or []:
        text = getattr(block, "text", None)
        if text:
            text_parts.append(text)
    if text_parts:
        return "\n".join(text_parts)

    structured = getattr(call_result, "structured_content", None)
    if structured is not None:
        return json.dumps(structured, indent=2)

    return json.dumps({"status": "ok"})


def serialize_assistant_content(content_blocks: list[Any]) -> list[dict[str, Any]]:
    """Convert Anthropic response content blocks into serializable message params."""
    serialized: list[dict[str, Any]] = []
    for block in content_blocks:
        if block.type == "text":
            serialized.append({"type": "text", "text": block.text})
        elif block.type == "tool_use":
            serialized.append(
                {
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                }
            )
    return serialized


def extract_response_text(content_blocks: list[Any]) -> str:
    """Join all text blocks from Claude's final message."""
    return "\n".join(
        block.text for block in content_blocks if getattr(block, "type", None) == "text"
    ).strip()


async def run_conversation_turn(
    anthropic_client: Anthropic,
    model: str,
    session: ClientSession,
    anthropic_tools: list[dict[str, Any]],
    messages: list[dict[str, Any]],
    user_question: str,
    *,
    verbose: bool = True,
) -> str:
    """Send a user question to Claude, handle MCP tool_use loops, and return the final text."""
    messages.append({"role": "user", "content": user_question})

    while True:
        response = anthropic_client.messages.create(
            model=model,
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            tools=anthropic_tools,
            messages=messages,
        )

        assistant_blocks = serialize_assistant_content(response.content)
        messages.append({"role": "assistant", "content": assistant_blocks})

        tool_use_blocks = [b for b in response.content if b.type == "tool_use"]
        if not tool_use_blocks:
            return extract_response_text(response.content)

        tool_results: list[dict[str, Any]] = []
        for tool_block in tool_use_blocks:
            tool_name = tool_block.name
            tool_args = tool_block.input if isinstance(tool_block.input, dict) else {}
            if verbose:
                print(f"  [MCP Tool Call] {tool_name}({json.dumps(tool_args)})")

            mcp_result = await session.call_tool(tool_name, arguments=tool_args)
            result_text = extract_tool_result_text(mcp_result)
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": tool_block.id,
                    "content": result_text,
                    "is_error": bool(getattr(mcp_result, "is_error", False)),
                }
            )

        messages.append({"role": "user", "content": tool_results})


def _load_client_config() -> tuple[str, str, str]:
    """Read and validate required environment configuration."""
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    model = os.getenv("ANTHROPIC_MODEL", "").strip()
    server_url = os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp").strip()

    if not api_key or api_key == "your_api_key":
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not configured. Update .env with a valid Anthropic API key."
        )
    if not model or model == "your_supported_model":
        raise RuntimeError(
            "ANTHROPIC_MODEL is not configured. Update .env with a supported Claude model ID."
        )
    return api_key, model, server_url


async def run_client(question: str | None = None) -> None:
    """Connect to the Healthcare MCP Server and run either a single query or interactive chat."""
    api_key, model, server_url = _load_client_config()
    anthropic_client = Anthropic(api_key=api_key)

    print(f"Connecting to Healthcare MCP Server at {server_url}...")
    async with streamable_http_client(server_url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            tools_response = await session.list_tools()
            anthropic_tools = convert_mcp_tools_to_anthropic(tools_response.tools)

            print(f"Connected! Discovered {len(anthropic_tools)} MCP tools:")
            for tool in anthropic_tools:
                print(f"  - {tool['name']}")

            messages: list[dict[str, Any]] = []

            if question:
                print(f"\nQuestion: {question}")
                answer = await run_conversation_turn(
                    anthropic_client,
                    model,
                    session,
                    anthropic_tools,
                    messages,
                    question,
                )
                print(f"\nClaude:\n{answer}\n")
                return

            print("\nHealthcare MCP Assistant ready. Type your question (or 'exit' to quit).\n")
            while True:
                try:
                    user_input = input("You: ").strip()
                except (EOFError, KeyboardInterrupt):
                    print("\nExiting.")
                    break

                if not user_input:
                    continue
                if user_input.lower() in {"exit", "quit", "q"}:
                    print("Goodbye!")
                    break

                answer = await run_conversation_turn(
                    anthropic_client,
                    model,
                    session,
                    anthropic_tools,
                    messages,
                    user_input,
                )
                print(f"\nClaude:\n{answer}\n")


def main() -> None:
    """CLI entry point for the Healthcare Claude MCP client."""
    parser = argparse.ArgumentParser(
        description="Interactive Claude client for the Healthcare MCP Server."
    )
    parser.add_argument(
        "-q",
        "--question",
        type=str,
        default=None,
        help="Optional single natural-language question to ask and exit.",
    )
    args = parser.parse_args()

    try:
        asyncio.run(run_client(question=args.question))
    except RuntimeError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(
            f"Connection or runtime error: {exc}\n"
            "Make sure the MCP server is running (python server.py).",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
