# Cross-run proof

Real run against the hosted Memoria service on 27 Dec 2026, from the
account `susanto` (agent `main`), using this starter's demo flow.
No local state was shared between the two sessions.

## Session 1: save

```text
python -m memoria_llamaindex.demo save
```

Result (abridged):

```json
{
  "verification": "verified",
  "verification_detail": "signed by susanto/main, including its source",
  "memory_id": "mem-1beda9bcc0f5a641c3e7b9a267197df3",
  "account": "susanto",
  "topic": "demo/release-planning",
  "note": "Decision: the staging deploy freeze starts Friday 16:00 UTC, and the release manager is Priya.",
  "source": "https://github.com/santohel/memoria-llamaindex-starter",
  "confidence": "high",
  "saved_by": "main",
  "saved_at": "2026-12-27T14:27:15+00:00",
  "project": "memoria-llamaindex-starter"
}
```

## Session 2: recall in a fresh process

```text
python -m memoria_llamaindex.demo recall
```

The fresh process found the same memory, `mem-1beda9bcc0f5a641c3e7b9a267197df3`,
with `verification: verified` and the freeze decision intact. Anything it
recalled came from Memoria, because the demo keeps no local state.

## Receipt

[`receipt.json`](receipt.json) is the receipt returned for this memory.
Check it without trusting Memoria or this repo:

```bash
npx memoria-agent receipt verify receipt.json
```

Independently checked at capture time: the SHA-256 of `signed_content`
matches `content_sha256`, and the Ed25519 server signature over
`signed_content` verifies against the receipt public key. The receipt
was captured with status `waiting_for_batch`; the hourly Merkle batch
adds the proof and chain anchor, after which `get_receipt` returns the
anchored version.

AI-assisted work, disclosed.
