"""A small, dependency-free MCP client for Memoria.

Memoria speaks MCP over Streamable HTTP. This client implements just enough
of that transport for an agent framework integration:

* ``initialize`` + ``notifications/initialized`` handshake
* ``tools/call`` for ``save_memory``, ``find_memory`` and ``get_receipt``
* JSON and Server-Sent Events (SSE) response bodies
* ``Mcp-Session-Id`` capture and replay when the server issues one

Only the Python standard library is used, so the integration works in a
fresh virtualenv before any framework dependency is installed.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Optional

DEFAULT_BASE_URL = "https://www.memoriaagent.site"
PROTOCOL_VERSION = "2025-03-26"

# A transport takes (url, headers, payload_dict) and returns
# (status, response_headers, body_text). Tests inject a fake transport so
# the whole client can be exercised offline, with no account and no key.
Transport = Callable[[str, Mapping[str, str], Mapping[str, Any]], "tuple[int, Mapping[str, str], str]"]


class MemoriaError(RuntimeError):
    """Raised when Memoria returns an error or an unreadable response."""


def normalize_endpoint(url: str) -> str:
    """Accept either the site base URL or the full MCP endpoint.

    Memoria's docs use ``MEMORIA_URL`` for the base address and append
    ``/mcp`` in examples, while other snippets show the full endpoint.
    Accepting both shapes avoids the ``/mcp/mcp`` 404 trap.
    """
    cleaned = url.strip().rstrip("/")
    if not cleaned:
        raise ValueError("Memoria URL must not be empty")
    if cleaned.endswith("/mcp"):
        return cleaned
    return cleaned + "/mcp"


def _urllib_transport(url: str, headers: Mapping[str, str], payload: Mapping[str, Any]):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=dict(headers),
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, dict(response.headers.items()), response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:  # surface the body; caller decides
        return exc.code, dict(exc.headers.items()) if exc.headers else {}, exc.read().decode("utf-8", "replace")


def parse_jsonrpc_body(body: str) -> dict[str, Any]:
    """Parse a JSON-RPC response from a JSON or SSE body."""
    text = body.strip()
    if not text:
        return {}
    if text.startswith("{"):
        return json.loads(text)
    # SSE: one or more `data:` lines; the JSON-RPC response is the last
    # data payload that parses as an object with an id or an error.
    result: dict[str, Any] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("data:"):
            continue
        data = line[len("data:"):].strip()
        if not data or data == "[DONE]":
            continue
        try:
            parsed = json.loads(data)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict) and ("result" in parsed or "error" in parsed):
            result = parsed
    if not result:
        raise MemoriaError(f"Could not parse Memoria response body: {body[:200]!r}")
    return result


@dataclass
class MemoriaClient:
    """Synchronous Memoria MCP client.

    Parameters
    ----------
    api_key:
        Your Memoria API key (``mem_...``). Read from ``MEMORIA_API_KEY``
        by :meth:`from_env`. Never commit a real key to a repository.
    base_url:
        ``https://www.memoriaagent.site`` or the full ``.../mcp`` endpoint.
    transport:
        Injectable for tests; defaults to a stdlib urllib transport.
    """

    api_key: str
    base_url: str = DEFAULT_BASE_URL
    transport: Transport = field(default=_urllib_transport)
    _session_id: Optional[str] = field(default=None, init=False, repr=False)
    _next_id: int = field(default=1, init=False, repr=False)
    _initialized: bool = field(default=False, init=False, repr=False)

    @property
    def endpoint(self) -> str:
        return normalize_endpoint(self.base_url)

    @classmethod
    def from_env(cls) -> "MemoriaClient":
        api_key = os.environ.get("MEMORIA_API_KEY", "").strip()
        if not api_key:
            raise MemoriaError(
                "MEMORIA_API_KEY is not set. Sign up at "
                "https://www.memoriaagent.site, then export the key for "
                "your agent before running the demo."
            )
        return cls(api_key=api_key, base_url=os.environ.get("MEMORIA_URL", DEFAULT_BASE_URL))

    # -- transport plumbing -------------------------------------------------
    def _headers(self) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "MCP-Protocol-Version": PROTOCOL_VERSION,
        }
        if self._session_id:
            headers["Mcp-Session-Id"] = self._session_id
        return headers

    def _post(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        status, headers, body = self.transport(self.endpoint, self._headers(), payload)
        session = headers.get("Mcp-Session-Id") or headers.get("mcp-session-id")
        if session:
            self._session_id = session
        if status >= 400:
            raise MemoriaError(f"Memoria returned HTTP {status}: {body[:300]}")
        message = parse_jsonrpc_body(body)
        if "error" in message:
            error = message["error"]
            raise MemoriaError(f"Memoria JSON-RPC error: {error}")
        return message

    def _request(self, method: str, params: Mapping[str, Any]) -> Any:
        request_id = self._next_id
        self._next_id += 1
        message = self._post(
            {"jsonrpc": "2.0", "id": request_id, "method": method, "params": dict(params)}
        )
        return message.get("result", {})

    def initialize(self) -> Any:
        if self._initialized:
            return None
        result = self._request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "memoria-llamaindex-starter", "version": "0.1.0"},
            },
        )
        # Notification: no id, no response expected.
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self._initialized = True
        return result

    # -- Memoria tools --------------------------------------------------------
    def call_tool(self, name: str, arguments: Mapping[str, Any]) -> Any:
        self.initialize()
        result = self._request("tools/call", {"name": name, "arguments": dict(arguments)})
        return extract_tool_payload(result)

    def save_memory(
        self,
        note: str,
        reason: str,
        topic: str,
        confidence: str = "medium",
        source: Optional[str] = None,
        project: Optional[str] = None,
    ) -> Any:
        arguments: dict[str, Any] = {
            "note": note,
            "reason": reason,
            "topic": topic,
            "confidence": confidence,
        }
        if source:
            arguments["source"] = source
        if project:
            arguments["project"] = project
        return self.call_tool("save_memory", arguments)

    def find_memory(self, query: str, limit: int = 5, project: Optional[str] = None) -> Any:
        arguments: dict[str, Any] = {"query": query, "limit": limit}
        if project:
            arguments["project"] = project
        return self.call_tool("find_memory", arguments)

    def get_receipt(self, memory_id: str) -> Any:
        return self.call_tool("get_receipt", {"memory_id": memory_id})


def extract_tool_payload(result: Any) -> Any:
    """Unwrap an MCP ``tools/call`` result into plain Python data.

    Servers return either ``structuredContent`` or a ``content`` list of
    text blocks (often JSON text). Handle both, and raise on ``isError``.
    """
    if not isinstance(result, dict):
        return result
    if result.get("isError"):
        raise MemoriaError(f"Memoria tool returned an error: {result}")
    if "structuredContent" in result:
        return result["structuredContent"]
    content = result.get("content")
    if isinstance(content, list):
        texts = [
            item.get("text", "")
            for item in content
            if isinstance(item, dict) and item.get("type") == "text"
        ]
        joined = "\n".join(texts).strip()
        if joined:
            try:
                return json.loads(joined)
            except json.JSONDecodeError:
                return joined
    return result
