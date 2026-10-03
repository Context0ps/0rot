# 0(rot)

A pluggable, pure-Python memory sandbox that keeps **conversation history** at a fixed two-message frame. Working memory lives outside the prompt — in a local SQLite database — so token growth is a function of scratchpad size, not of how many turns the agent has already run.

**Use it now** if you already run long tool-using agent loops and you are tired of re-sending every old dump on every new turn. The measured case, and the limits of that claim, are in [Benefit.md](Benefit.md).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m unittest discover -s tests -p "test_*.py"
python examples/demo_runner.py
zerorot --interactive
```

---

## What this actually does

Traditional agent loops append every user turn, tool dump, and error to one chat thread. Cost then tracks history length, and retrieval quality often drops as the middle of the prompt fills up ([Lost in the Middle](https://arxiv.org/abs/2307.03172)).

`0(rot)` uses **Hard Erase + Validated Scratchpad (HEVS)**:

1. **Hard erase.** Each assembled payload is exactly two messages: static system instructions and the current delta. Prior chat strings are not stored and not re-injected.
2. **Validated scratchpad.** Durable state is a JSON document in SQLite. Mutations are diffed on dotted paths. Immutable paths are rejected before commit, with a copy of the last valid frame so the model can self-correct.
3. **Append-only audit.** Every init, success, rejection, and rollback is recorded. `rollback(version)` moves the session head to a prior snapshot without deleting later versions.

Token use is **O(1) in conversation turns**. It is **O(scratchpad size)** in the working set. If an agent copies transcripts into the scratchpad, the prompt will grow. That distinction is intentional and tested.

**Scratchpad ceiling.** Optional `max_scratchpad_bytes` and `max_scratchpad_tokens` parameters enforce fail-closed size limits on the scratchpad. Growth via lists, newly added keys, and all other mutations count toward these limits. When a commit or payload assembly would exceed the ceiling, the operation is rejected with a hint to reduce scratchpad size, ensuring the O(1)-history claim holds in practice. The offline recall harness in `tests/test_recall_harness.py` validates that distinctive facts persist across many mutations, the assembled payload remains exactly two messages, and oversized scratchpads are rejected—without calling any vendor model or requiring API keys.

---

## Claims: proven vs disclosed

| Statement | Status |
| --- | --- |
| Assembled payloads are always 2 messages | **Proven** in `tests/test_claims.py` and `tests/test_adapter.py` |
| Prior turn text does not reappear in later payloads | **Proven** |
| Harness token estimates stay bounded while append-only history grows linearly | **Proven** (characters/4 estimator, no vendor tokenizer) |
| Immutable path changes are rejected and audited; state does not advance | **Proven** |
| `rollback(version)` restores the exact prior document | **Proven** |
| PTC child sessions do not inherit parent chat history | **Proven** |
| Broken `[[WikiLinks]]` fail compilation | **Proven** |
| "Cuts API bills by 90%" | **Not measured.** Dollar savings depend on the model, prices, and how large the scratchpad becomes. |
| "Stops attention decay" / lost-in-the-middle | **Cited research, not re-measured here.** The harness avoids long histories; it does not run a vendor eval harness. |

Token estimates in the demo and tests use `len(text) / 4`. They prove **shape** (flat vs linear), not a specific invoice. A local 40-step run on this tree measured harness tokens `221 → 222` (ratio 1.005) against append-only history `44 → 1175` (ratio 26.7).

---

## Local storage

Default data directory: `.zerorot/` (override with `--data-dir` or `ZEROROT_DATA_DIR`).

```
.zerorot/
  zerorot.db                 # source of truth (WAL mode)
  compiled_ontology.json     # optional vault compile output
  sessions/<id>/
    active_scratchpad.json   # inspectable export of the head
    harness_audit.jsonl      # inspectable audit mirror
```

SQLite is local, zero-cloud, and movable. The schema is append-only versions plus a head pointer, so a later backend can replace the file with Postgres without changing the adapter API.

---

## Quick start

```bash
git clone <this-repo>
cd zerorotharness
python3 -m venv .venv && source .venv/bin/activate
chmod +x git_push_init.sh
./git_push_init.sh
pip install -e ".[dev]"
python -m unittest discover -s tests -p "test_*.py"
python examples/demo_runner.py
zerorot --interactive --data-dir .zerorot
```

Useful CLI flags:

```bash
zerorot --show-state --session demo_generic_loop --data-dir /tmp/zerorot_demo
zerorot --audit --session demo_generic_loop --data-dir /tmp/zerorot_demo
zerorot --rollback 1 --session demo_generic_loop --data-dir /tmp/zerorot_demo
zerorot --tool-call '{"meta":{...}}' --session demo_generic_loop --data-dir /tmp/zerorot_demo
```

The demo compiles `examples/demo_vault/`, runs four workload templates (content, devops + nested PTC, support, financial risk), prints a 40-step token curve, and exercises rollback. It leaves a temp directory containing `zerorot.db` so you can inspect it.

For the full “why use this” run — fat tool dumps, window flattening, illegal mutation, and rollback — use the benefit demo. It writes measured JSON you can inspect:

```bash
python examples/benefit_demo.py
# writes examples/benefit_results.json
```

A recorded 50-step run on this tree:

- Last-turn tokens: harness **850** vs append-only **32,981** (38.8x)
- Cumulative tokens if every turn re-sends the whole prompt: **47,207** vs **842,375** (17.8x)
- Messages at turn 50: **2** vs **101**
- After rollback, `WRONG_PATH_FORCE_MIGRATION_OK` is gone from the harness payload and still present in append-only history

---

## Using it as middleware

### Basic usage

```python
from core import ZeroRotAdapter, ZeroRotTemplateGenerator

schema, guardrails = ZeroRotTemplateGenerator.generate("devops", "run-1")
adapter = ZeroRotAdapter(
    initial_state=schema,
    immutable_paths=guardrails,
    session_id="run-1",
    data_dir=".zerorot",
    max_scratchpad_bytes=50000,
    max_scratchpad_tokens=12000,
)

payload = adapter.inject_to_raw_payload(
    system_persona=open("ZEROROT_SYSTEM_INSTRUCTION.md").read(),
    user_prompt="Check nginx and record the service status.",
)
# send `payload` to your model — never append prior turns

feedback = adapter.process_mutation(proposed_new_state)
# REJECTED payloads include CURRENT_VALID_STATE for the next attempt

adapter.rollback(1)
```

### Drop-in adapter for traditional chat history

If you have a traditional append-only chat transcript, use `from_traditional_history()` to convert it to the bounded two-message payload:

```python
from core import ZeroRotAdapter

adapter = ZeroRotAdapter(
    initial_state={"meta": {"session_id": "chat-1"}},
    session_id="chat-1",
    data_dir=".zerorot",
)

# Traditional chat history (grows every turn)
chat_history = [
    {"role": "user", "content": "First request"},
    {"role": "assistant", "content": '{"status": "ok"}'},
    {"role": "user", "content": "Second request"},
    {"role": "assistant", "content": '{"status": "done"}'},
]

# Convert to bounded payload (only 2 messages, prior history not copied)
payload, receipt = adapter.from_traditional_history(
    system_persona="You are a helpful assistant",
    chat_history=chat_history,
    new_user_delta="Third request",
)

print(f"Messages: {receipt.message_count}")  # Always 2
print(f"Tokens: {receipt.token_estimate}")
print(f"Ceiling OK: {receipt.ceiling_respected}")
```

### Queryable memory

Query individual facts from the SQLite version ledger without retrieving the full state or chat history:

```python
# Store a fact in the scratchpad
state = adapter._read_state()
state["user_preferences"] = {"theme": "dark", "notifications": True}
adapter.process_mutation_result(state)

# Query a specific fact by dotted path
theme = adapter.query_fact("user_preferences.theme")
print(theme)  # "dark"

# Query from a specific version
old_theme = adapter.query_fact("user_preferences.theme", version=1)
```

The queried fact is not automatically merged into the assembled prompt unless you explicitly write it into the scratchpad.

### Per-turn receipts

Every assembly returns a receipt with token estimates, message count, scratchpad size, and ceiling status:

```python
payload, receipt = adapter.assemble_with_receipt(
    system_persona="You are helpful",
    user_prompt="Process this request",
)

print(receipt.message_count)       # Always 2
print(receipt.token_estimate)      # Estimated tokens in payload
print(receipt.scratchpad_bytes)    # Current scratchpad size
print(receipt.ceiling_respected)   # True if within limits
print(receipt.to_dict())           # Serialize for logging
```

Run many turns and assert the receipt stays flat (message count 2, tokens bounded) while a naive append of the same deltas would grow linearly.

---

## Integrations with LangChain, Claude, and Pi

0(rot) provides drop-in integrations that intercept growing conversation transcripts and replace them with bounded two-message payloads. All integrations expose `query_fact` so agents can retrieve individual facts without dumping the full ledger into the prompt.

### LangChain Integration

Install: `pip install -e ".[langchain]"`

```python
from core import ZeroRotAdapter
from integrations import intercept_langchain_messages

adapter = ZeroRotAdapter(
    initial_state={"meta": {"session_id": "lc-1"}},
    session_id="lc-1",
    data_dir=".zerorot",
    max_scratchpad_bytes=10000,
)

# Growing LangChain message list
messages = [
    {"role": "user", "content": "First request"},
    {"role": "assistant", "content": '{"status": "ok"}'},
    {"role": "user", "content": "Second request"},
    # ... many more turns
]

# Intercept and get bounded payload (only 2 messages)
payload, receipt = intercept_langchain_messages(
    adapter,
    messages,
    new_user_delta="Latest request",
)

print(f"Messages: {receipt.message_count}")  # Always 2
print(f"Tokens: {receipt.token_estimate}")
# Prior transcript is NOT in the payload
```

### Claude Integration

Install: `pip install -e ".[claude]"`

```python
from core import ZeroRotAdapter
from integrations import ZeroRotClaudeMiddleware, create_claude_query_tool

adapter = ZeroRotAdapter(
    initial_state={"meta": {"session_id": "claude-1"}},
    session_id="claude-1",
    data_dir=".zerorot",
)

middleware = ZeroRotClaudeMiddleware(adapter)

# Prepare bounded messages for Claude API
conversation_history = [
    {"role": "user", "content": "What's my user ID?"},
    {"role": "assistant", "content": '{"user_id": "u123"}'},
    # ... many more turns
]

bounded_messages, receipt = middleware.prepare_messages(
    conversation_history,
    new_user_message="What's my status?",
)
# Send bounded_messages to Claude (only 2 messages)

# Expose query_fact as a Claude tool
query_tool = create_claude_query_tool(adapter)
# Register query_tool with Claude's tool use API

# Query a fact without full scratchpad dump
user_id = middleware.query_fact("user.id")
```

### Pi Integration

Install: `pip install -e ".[pi]"`

```python
from core import ZeroRotAdapter
from integrations import ZeroRotPiPlugin

adapter = ZeroRotAdapter(
    initial_state={"meta": {"session_id": "pi-1"}},
    session_id="pi-1",
    data_dir=".zerorot",
)

plugin = ZeroRotPiPlugin(adapter)

# Intercept Pi conversation
conversation = [
    {"role": "user", "content": "Check logs"},
    {"role": "assistant", "content": '{"logs": "checked"}'},
    # ... many more turns
]

bounded_messages, receipt = plugin.intercept_conversation(
    conversation,
    new_user_input="Deploy to production",
)
# Send bounded_messages to the model (only 2 messages)

# Get tools Pi can call
tools = plugin.get_tool_definitions()
# Register tools with Pi

# Execute a query tool call
result = plugin.execute_tool(
    "query_memory_fact",
    {"key": "project.status"},
)
print(result["value"])  # Only the queried fact, not full state
```

All three integrations:
- Intercept growing transcripts and return bounded 2-message payloads
- Expose `query_fact` to retrieve individual facts without dumping the ledger
- Return per-turn receipts proving message count stays at 2
- Work without API keys in tests (see `tests/test_integrations.py`)

---

## Uninstall

```bash
pip uninstall zerorotharness -y
rm -rf .zerorot
rm -f .git/hooks/pre-commit
```

---

## License

MIT. See `LICENSE`.
