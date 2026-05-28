import asyncio
import json
from typing import Any

import requests


def _extract_tool_result(tool_result: Any) -> dict:
    """Normalize FastMCP tool results into a plain dict."""
    if getattr(tool_result, "data", None) is not None:
        data = tool_result.data
        if isinstance(data, dict):
            wrapped_result = data.get("result")
            if isinstance(wrapped_result, str):
                try:
                    parsed = json.loads(wrapped_result)
                    if isinstance(parsed, dict):
                        return parsed
                except json.JSONDecodeError:
                    pass
            return data
        if isinstance(data, str):
            try:
                parsed = json.loads(data)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
            return {"result": data}
        if hasattr(data, "model_dump"):
            return data.model_dump()
        return {"result": str(data)}

    structured_content = getattr(tool_result, "structured_content", None)
    if isinstance(structured_content, dict):
        wrapped_result = structured_content.get("result")
        if isinstance(wrapped_result, str):
            try:
                parsed = json.loads(wrapped_result)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
        return structured_content

    content_blocks = getattr(tool_result, "content", []) or []
    for block in content_blocks:
        text = getattr(block, "text", None)
        if not text:
            continue
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            return {"result": text}

    return {"result": str(tool_result)}


async def _create_jira_story_via_mcp(mcp_url: str, story_data: dict) -> dict:
    """Call jira_create_issue using FastMCP protocol over streamable HTTP."""
    from fastmcp import Client

    async with Client(mcp_url) as client:
        tool_result = await client.call_tool("jira_create_issue", story_data)
        return _extract_tool_result(tool_result)


def create_jira_story_mcp(mcp_url, story_data):
    """
    Send user story data to MCP server to create a JIRA issue.

    For MCP streamable-http transport, use the FastMCP client against the
    `/mcp` endpoint. For older REST-style endpoints, keep HTTP POST fallback.
    """
    if mcp_url.rstrip("/").endswith("/mcp"):
        return asyncio.run(_create_jira_story_via_mcp(mcp_url, story_data))

    response = requests.post(mcp_url, json=story_data, timeout=30)
    response.raise_for_status()
    return response.json()

# Example usage:
# mcp_url = "http://your-mcp-server/create-jira-story"
# story_data = {
#     "summary": "As a user, I want...",
#     "description": "Detailed story description",
#     "project": "PROJ",
#     "issuetype": "Story"
# }
# result = create_jira_story_mcp(mcp_url, story_data)
# print(result)
