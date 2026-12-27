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

Independently checked: the SHA-256 of `signed_content`
(`38909c4be920e7ae7f4d2b354674ff1ab46ee57fd86401cedc74c1b4a5ac904a`)
matches `content_sha256`, and the Ed25519 server signature over
`signed_content` verifies against the receipt public key.

The receipt is now anchored. The hourly Merkle batch that included
this memory was batch 19 (sequence 187, the only entry in the batch),
so the Merkle proof is empty and the leaf hash is the batch root:

- Status: `anchored`
- Batch: 19 (first_seq 187, last_seq 187, count 1, index 0)
- Merkle root / leaf hash:
  `0xcdb706cdc2542aba398002b92e9e1eea096a185f8f220992b7cc375899ad59b8`
- Previous root:
  `0xa76f94f5fd872a150dd1cd1adfd691f904d9930a612e2c772b2050dc9d981770`
- Merkle proof: `[]` (single-entry batch; leaf hash equals the root,
  checked locally)
- Anchor network: Robinhood Chain (chain_id 4663)
- Anchor contract: `0x5448de534d32f4db91cbada42b6971290e9298aa`
- Anchor transaction:
  `0xd9038d9fa2d85d5377ee6059054ea34bf23a680fc4e450678ad9bc2fb619c2d5`
  (block 147737551)
- Explorer:
  https://robinhoodchain.blockscout.com/tx/0xd9038d9fa2d85d5377ee6059054ea34bf23a680fc4e450678ad9bc2fb619c2d5

AI-assisted work, disclosed.
