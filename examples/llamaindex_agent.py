"""A LlamaIndex FunctionAgent with Memoria as its long-term memory.

Run it twice in separate processes: the first run saves a decision, the
second run (a fresh agent with no local state) recalls it before acting.

    pip install llama-index-core llama-index-llms-openai
    export MEMORIA_API_KEY=mem_...
    export OPENAI_API_KEY=sk-...
    python examples/llamaindex_agent.py save
    python examples/llamaindex_agent.py recall
"""

from __future__ import annotations

import asyncio
import sys

from llama_index.core.agent.workflow import FunctionAgent
from llama_index.llms.openai import OpenAI

from memoria_llamaindex import MemoriaClient, create_memoria_tools

SYSTEM_PROMPT = (
    "You are a release-planning assistant. At the start of every task, "
    "call find_memory to check what earlier sessions decided. When the "
    "user states a decision worth keeping, call save_memory with the "
    "decision, the reason behind it, and a short topic path. "
    "Never save secrets or API keys."
)


def build_agent() -> FunctionAgent:
    client = MemoriaClient.from_env()
    return FunctionAgent(
        tools=create_memoria_tools(client),
        llm=OpenAI(model="gpt-4o-mini"),
        system_prompt=SYSTEM_PROMPT,
    )


async def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "recall"
    agent = build_agent()
    if mode == "save":
        prompt = (
            "Remember this decision: the staging deploy freeze starts "
            "Friday 16:00 UTC and the release manager is Priya. "
            "It was agreed in today's release planning session."
        )
    else:
        prompt = (
            "When does the staging deploy freeze start, and who is the "
            "release manager? Check your memory before answering."
        )
    response = await agent.run(prompt)
    print(response)


if __name__ == "__main__":
    asyncio.run(main())
