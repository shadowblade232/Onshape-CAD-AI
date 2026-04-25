"""Tests for the browser app and HTTP API."""

from unittest.mock import AsyncMock, patch

import httpx
import pytest
from mcp.types import TextContent, Tool

from onshape_mcp.web_app import create_app


@pytest.fixture(autouse=True)
def clear_app_token(monkeypatch):
    monkeypatch.delenv("ONSHAPE_APP_TOKEN", raising=False)


@pytest.fixture
async def api_client():
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


@pytest.mark.asyncio
async def test_status_reports_configuration(monkeypatch, api_client):
    monkeypatch.setenv("ONSHAPE_ACCESS_KEY", "access")
    monkeypatch.setenv("ONSHAPE_SECRET_KEY", "secret")
    monkeypatch.setenv("OPENAI_API_KEY", "openai")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")

    response = await api_client.get("/api/status")

    assert response.status_code == 200
    assert response.json() == {
        "name": "onshape-bot",
        "model": "test-model",
        "openaiConfigured": True,
        "onshapeConfigured": True,
        "authRequired": False,
    }


@pytest.mark.asyncio
async def test_status_reports_auth_requirement(monkeypatch, api_client):
    monkeypatch.setenv("ONSHAPE_APP_TOKEN", "secret-token")

    response = await api_client.get("/api/status")

    assert response.status_code == 200
    assert response.json()["authRequired"] is True


@pytest.mark.asyncio
async def test_tools_endpoint_serializes_mcp_tools(api_client):
    mock_tool = Tool(
        name="list_documents",
        description="List documents",
        inputSchema={"type": "object", "properties": {}},
    )

    with patch("onshape_mcp.web_app.list_tools", AsyncMock(return_value=[mock_tool])):
        response = await api_client.get("/api/tools")

    assert response.status_code == 200
    assert response.json()["tools"][0]["name"] == "list_documents"


@pytest.mark.asyncio
async def test_tools_endpoint_requires_token_when_configured(monkeypatch, api_client):
    monkeypatch.setenv("ONSHAPE_APP_TOKEN", "secret-token")

    response = await api_client.get("/api/tools")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_tools_endpoint_accepts_configured_token(monkeypatch, api_client):
    monkeypatch.setenv("ONSHAPE_APP_TOKEN", "secret-token")
    mock_tool = Tool(
        name="list_documents",
        description="List documents",
        inputSchema={"type": "object", "properties": {}},
    )

    with patch("onshape_mcp.web_app.list_tools", AsyncMock(return_value=[mock_tool])):
        response = await api_client.get(
            "/api/tools",
            headers={"authorization": "Bearer secret-token"},
        )

    assert response.status_code == 200
    assert response.json()["tools"][0]["name"] == "list_documents"


@pytest.mark.asyncio
async def test_tool_endpoint_calls_mcp_tool(api_client):
    tool_result = [TextContent(type="text", text="Found 2 documents")]

    with patch("onshape_mcp.web_app.call_tool", AsyncMock(return_value=tool_result)) as call_tool:
        response = await api_client.post(
            "/api/tool",
            json={"name": "list_documents", "arguments": {"limit": 2}},
        )

    assert response.status_code == 200
    assert response.json() == {"content": ["Found 2 documents"]}
    call_tool.assert_awaited_once_with("list_documents", {"limit": 2})


@pytest.mark.asyncio
async def test_chat_requires_openai_key(monkeypatch, api_client):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    response = await api_client.post("/api/chat", json={"message": "list my documents"})

    assert response.status_code == 503
    assert "OPENAI_API_KEY" in response.json()["error"]
