"""Offline tests: a fake Memoria MCP server, no account, no network."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from memoria_llamaindex.client import (
    MemoriaClient,
    MemoriaError,
    normalize_endpoint,
    parse_jsonrpc_body,
)
from memoria_llamaindex.tools import make_memory_functions


class FakeMemoriaServer:
    """Minimal in-memory stand-in for the Memoria MCP endpoint.

    State lives on the server object, so two separate client instances
    (two "processes") share memories only through the server, exactly
    like the real cross-run demo.
    """

    def __init__(self, sse: bool = False):
        self.memories: list[dict] = []
        self.requests: list[dict] = []
        self.sse = sse

    def transport(self, url, headers, payload):
        self.requests.append({"url": url, "headers": dict(headers), "payload": payload})
        method = payload.get("method")
        if method == "notifications/initialized":
            return 202, {}, ""
        if method == "initialize":
            return self._reply(payload, {"protocolVersion": "2025-03-26", "capabilities": {}},
                               headers={"Mcp-Session-Id": "test-session"})
        if method == "tools/call":
            name = payload["params"]["name"]
            args = payload["params"]["arguments"]
            if name == "save_memory":
                memory = {"memory_id": f"mem-{len(self.memories) + 1:04d}", **args,
                          "verification": "verified"}
                self.memories.append(memory)
                return self._tool_reply(payload, memory)
            if name == "find_memory":
                hits = [m for m in self.memories if "freeze" in m["note"].lower()]
                return self._tool_reply(payload, {"memories": hits})
            if name == "get_receipt":
                return self._tool_reply(payload, {
                    "type": "memoria-receipt",
                    "memory_id": args["memory_id"],
                    "status": "anchored",
                })
        return 400, {}, json.dumps({"jsonrpc": "2.0", "id": payload.get("id"),
                                     "error": {"code": -32601, "message": "unknown method"}})

    def _reply(self, payload, result, headers=None):
        body = json.dumps({"jsonrpc": "2.0", "id": payload.get("id"), "result": result})
        if self.sse:
            body = f"event: message\ndata: {body}\n\n"
        return 200, headers or {}, body

    def _tool_reply(self, payload, payload_data):
        result = {"content": [{"type": "text", "text": json.dumps(payload_data)}]}
        return self._reply(payload, result)


class EndpointTests(unittest.TestCase):
    def test_base_url_gets_mcp_suffix(self):
        self.assertEqual(
            normalize_endpoint("https://www.memoriaagent.site"),
            "https://www.memoriaagent.site/mcp",
        )

    def test_full_endpoint_is_not_doubled(self):
        self.assertEqual(
            normalize_endpoint("https://www.memoriaagent.site/mcp/"),
            "https://www.memoriaagent.site/mcp",
        )

    def test_empty_url_rejected(self):
        with self.assertRaises(ValueError):
            normalize_endpoint("  ")


class ClientTests(unittest.TestCase):
    def test_cross_run_save_then_recall_in_fresh_client(self):
        server = FakeMemoriaServer()
        session_one = MemoriaClient(api_key="mem_test", transport=server.transport)
        saved = session_one.save_memory(
            note="Decision: the staging deploy freeze starts Friday 16:00 UTC.",
            reason="Release planning session.",
            topic="demo/release-planning",
            confidence="high",
        )
        self.assertEqual(saved["verification"], "verified")

        # A brand-new client: no shared local state with session one.
        session_two = MemoriaClient(api_key="mem_test", transport=server.transport)
        found = session_two.find_memory("When does the freeze start?")
        self.assertEqual(len(found["memories"]), 1)
        self.assertIn("Friday 16:00 UTC", found["memories"][0]["note"])

    def test_auth_header_and_session_replay(self):
        server = FakeMemoriaServer()
        client = MemoriaClient(api_key="mem_secret", transport=server.transport)
        client.find_memory("anything")
        first, _, third = server.requests[0], server.requests[1], server.requests[2]
        self.assertEqual(first["headers"]["Authorization"], "Bearer mem_secret")
        self.assertEqual(third["headers"].get("Mcp-Session-Id"), "test-session")

    def test_sse_responses_are_parsed(self):
        server = FakeMemoriaServer(sse=True)
        client = MemoriaClient(api_key="mem_test", transport=server.transport)
        saved = client.save_memory(note="freeze note", reason="r", topic="t")
        self.assertEqual(saved["memory_id"], "mem-0001")

    def test_http_error_is_raised_with_body(self):
        def transport(url, headers, payload):
            return 401, {}, "unauthorized"

        client = MemoriaClient(api_key="mem_bad", transport=transport)
        with self.assertRaises(MemoriaError):
            client.find_memory("x")

    def test_receipt_round_trip(self):
        server = FakeMemoriaServer()
        client = MemoriaClient(api_key="mem_test", transport=server.transport)
        receipt = client.get_receipt("mem-0001")
        self.assertEqual(receipt["type"], "memoria-receipt")
        self.assertEqual(receipt["memory_id"], "mem-0001")


class ToolFunctionTests(unittest.TestCase):
    def test_plain_functions_return_text_for_frameworks(self):
        server = FakeMemoriaServer()
        functions = make_memory_functions(
            MemoriaClient(api_key="mem_test", transport=server.transport)
        )
        saved = functions["save_memory"](
            note="freeze starts Friday", reason="planning", topic="demo/x"
        )
        self.assertIn("mem-0001", saved)
        found = functions["find_memory"]("freeze?")
        self.assertIn("freeze starts Friday", found)


class ParseTests(unittest.TestCase):
    def test_parse_sse_body(self):
        body = 'event: message\ndata: {"jsonrpc": "2.0", "id": 1, "result": {"ok": true}}\n\n'
        self.assertEqual(parse_jsonrpc_body(body)["result"], {"ok": True})


if __name__ == "__main__":
    unittest.main()
