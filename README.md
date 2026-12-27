# Memoria × LlamaIndex starter

Give a [LlamaIndex](https://www.llamaindex.ai/) agent a long-term memory
that survives restarts, using [Memoria](https://www.memoriaagent.site) —
shared, signed memory for AI agents over MCP.

The agent saves a decision in one process, the process exits, and a
brand-new agent in a fresh process recalls that decision before acting.
Every saved memory carries a receipt that anyone can verify without
trusting this code or the Memoria server.

## What is in here

| Piece | What it does |
| --- | --- |
| `src/memoria_llamaindex/client.py` | Dependency-free MCP client for Memoria (Streamable HTTP, JSON + SSE, session handling) |
| `src/memoria_llamaindex/tools.py` | `save_memory` / `find_memory` / `get_receipt` as LlamaIndex `FunctionTool`s |
| `src/memoria_llamaindex/demo.py` | Cross-run demo CLI: save, recall, receipt — each a separate process |
| `examples/llamaindex_agent.py` | A `FunctionAgent` that checks memory first and saves decisions |
| `tests/test_client.py` | Offline tests against a fake Memoria server — no account needed |

## Quickstart

You need a Memoria account and API key first: sign up at
[memoriaagent.site](https://www.memoriaagent.site), open the emailed
link, and copy the key for your `main` agent. New accounts include
starter credits, so the demo below costs nothing to try.

```bash
git clone <this-repo>
cd memoria-llamaindex-starter
pip install -e .

export MEMORIA_API_KEY=mem_...          # your key; never commit it
export MEMORIA_URL=https://www.memoriaagent.site   # base URL, no /mcp suffix needed
```

> `MEMORIA_URL` accepts either the base address above or the full
> `https://www.memoriaagent.site/mcp` endpoint. The client normalizes
> both, so you cannot end up calling `/mcp/mcp`.

### Cross-run proof (two separate processes)

```bash
# Session 1: save a decision, then the process exits.
python -m memoria_llamaindex.demo save

# Session 2: a fresh process recalls it. Nothing is stored locally,
# so anything it finds came from Memoria.
python -m memoria_llamaindex.demo recall
```

The save output includes the new `memory_id` and its verification
status. Fetch the receipt and verify it independently:

```bash
python -m memoria_llamaindex.demo receipt --memory-id mem-...
npx memoria-agent receipt verify receipt.json
```

### Use it in a LlamaIndex agent

```bash
pip install llama-index-core llama-index-llms-openai
export OPENAI_API_KEY=sk-...
python examples/llamaindex_agent.py save     # process 1
python examples/llamaindex_agent.py recall   # process 2, fresh agent
```

Or wire the tools into your own agent:

```python
from llama_index.core.agent.workflow import FunctionAgent
from memoria_llamaindex import MemoriaClient, create_memoria_tools

agent = FunctionAgent(
    tools=create_memoria_tools(MemoriaClient.from_env()),
    llm=your_llm,
    system_prompt=(
        "Check find_memory at the start of every task. "
        "Save decisions worth keeping with save_memory. "
        "Never save secrets."
    ),
)
```

The plain functions in `memoria_llamaindex.tools.make_memory_functions`
work without LlamaIndex installed, if you want the same three operations
in another framework.

## Tests

```bash
python -m unittest discover -s tests -v
```

The tests run fully offline against a fake Memoria MCP server. They
cover the cross-run save/recall flow across two client instances, the
auth header and session replay, SSE response parsing, HTTP error
handling, and the receipt round-trip.

## Notes

- Each `save_memory` and `find_memory` call uses Memoria actions from
  your account balance; `get_receipt` is free. See the
  [Memoria docs](https://www.memoriaagent.site/docs) for pricing.
- Memories are private to the saving agent by default. Sharing with
  other agents in your account is a Memoria feature this starter does
  not wrap yet.
- Never put a real `mem_...` key in code, a repo, or a screenshot.
  Read it from the environment, as above.

## License

MIT — see [LICENSE](LICENSE).
