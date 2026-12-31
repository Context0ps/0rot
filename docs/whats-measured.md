# What's measured

0(rot) ships offline demos and tests that prove **prompt shape**, not invoice
dollars and not vendor attention accuracy.

## Proven in tests

| Statement | Where |
| --- | --- |
| Assembled payloads are always 2 messages | `tests/test_claims.py`, `tests/test_adapter.py` |
| Prior turn text does not reappear in later payloads | `tests/test_claims.py`, `tests/test_product_layer.py` |
| Harness token estimates stay bounded while append-only history grows linearly | `tests/test_claims.py` (characters/4 estimator) |
| Immutable path changes are rejected and audited; state does not advance | `tests/test_claims.py` |
| `rollback(version)` restores the exact prior document | `tests/test_claims.py`, `tests/test_benefit_demo.py` |
| PTC child sessions do not inherit parent chat history | `tests/test_claims.py` |
| Broken `[[WikiLinks]]` fail compilation | ontology / template tests |
| Scratchpad ceilings reject oversized growth | `tests/test_recall_harness.py` |

## Offline benefit demo (prompt tokens per turn)

`examples/benefit_demo.py` drives the real `ZeroRotAdapter` and SQLite store for
50 staging-deploy turns with synthetic tool dumps. **No vendor model is called.**
Tokens are `len(text) / 4`.

A recorded 50-step run on this tree:

| At turn 50 | 0(rot) harness | Append-only chat |
| --- | ---: | ---: |
| Messages in the prompt | 2 | 101 |
| Tokens this turn | 850 | 32,981 |
| Cumulative tokens if every turn re-sends the whole prompt | 47,207 | 842,375 |
| Prior dumps still in the prompt | no | yes |

Harness last-turn size stayed in **835–1,126** tokens. The sawtooth is dump type,
not history length. Reproduce:

```bash
python examples/benefit_demo.py
# writes examples/benefit_results.json
```

A shorter 40-step curve in `examples/demo_runner.py` measured harness tokens
`221 → 222` (ratio 1.005) against append-only history `44 → 1175` (ratio 26.7).

## Not measured here

- **Dollar savings / any % cut of a total API bill.** Cost still depends on the
  model, prices, and how large the scratchpad becomes.
- **Attention decay / lost-in-the-middle on a vendor model.** The harness avoids
  long histories; it does not run a vendor eval suite.
- Vendor tokenizer counts. Demos use a `characters/4` estimator to prove shape
  (flat vs linear), not a specific invoice line item.

If the agent copies transcripts into the scratchpad, the prompt grows with the
scratchpad. That is expected.

See also [benefits](benefits.md).
