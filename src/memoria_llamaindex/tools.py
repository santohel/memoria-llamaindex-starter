"""LlamaIndex tools backed by Memoria.

The plain functions work with any framework (or none). When
``llama-index-core`` is installed, :func:`create_memoria_tools` wraps them
as LlamaIndex ``FunctionTool`` objects ready for a ``FunctionAgent``.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from .client import MemoriaClient


def _as_text(payload: Any) -> str:
    if isinstance(payload, str):
        return payload
    return json.dumps(payload, indent=2, sort_keys=True)


def make_memory_functions(client: MemoriaClient) -> dict[str, Callable[..., str]]:
    """Return framework-agnostic save/find/receipt callables."""

    def save_memory(note: str, reason: str, topic: str, confidence: str = "medium") -> str:
        """Save a signed memory to Memoria so a later session can recall it.

        Use this for decisions, facts and lessons worth keeping across
        restarts. ``topic`` is a short slash path such as
        ``projects/acme``. Never save secrets or API keys.
        """
        return _as_text(client.save_memory(note=note, reason=reason, topic=topic, confidence=confidence))

    def find_memory(query: str) -> str:
        """Search Memoria for memories relevant to ``query``.

        Call this at the start of a task, before answering from scratch,
        so the agent reuses what earlier sessions learned.
        """
        return _as_text(client.find_memory(query=query))

    def get_receipt(memory_id: str) -> str:
        """Fetch the verifiable receipt for a saved memory by its id."""
        return _as_text(client.get_receipt(memory_id=memory_id))

    return {
        "save_memory": save_memory,
        "find_memory": find_memory,
        "get_receipt": get_receipt,
    }


def create_memoria_tools(client: MemoriaClient) -> list[Any]:
    """Wrap the memory functions as LlamaIndex ``FunctionTool`` objects.

    Raises a clear error when LlamaIndex is not installed, instead of
    failing with a bare ``ModuleNotFoundError`` deep in an example.
    """
    try:
        from llama_index.core.tools import FunctionTool
    except ImportError as exc:
        raise ImportError(
            "LlamaIndex is not installed. Run: pip install llama-index-core"
        ) from exc

    functions = make_memory_functions(client)
    return [
        FunctionTool.from_defaults(fn=functions["save_memory"], name="save_memory"),
        FunctionTool.from_defaults(fn=functions["find_memory"], name="find_memory"),
        FunctionTool.from_defaults(fn=functions["get_receipt"], name="get_receipt"),
    ]
