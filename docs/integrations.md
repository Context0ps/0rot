# Integrations

0(rot) provides drop-in integrations that intercept growing conversation
transcripts and replace them with bounded two-message payloads. All integrations
expose `query_fact` so agents can retrieve individual facts without dumping the
full ledger into the prompt.

No API keys are required for the offline tests in `tests/test_integrations.py`.

## LangChain

Install: `pip install -e ".[langchain]"`

```python
from zerorot import ZeroRotAdapter
from zerorot.integrations import intercept_langchain_messages

adapter = ZeroRotAdapter(
    initial_state={"meta": {"session_id": "lc-1"}},
    session_id="lc-1",
    data_dir=".zerorot",
    max_scratchpad_bytes=10000,
)

messages = [
    {"role": "user", "content": "First request"},
    {"role": "assistant", "content": '{"status": "ok"}'},
    {"role": "user", "content": "Second request"},
]

payload, receipt = intercept_langchain_messages(
    adapter,
    messages,
    new_user_delta="Latest request",
)

print(receipt.message_count)  # Always 2
```

## Claude

Install: `pip install -e ".[claude]"`

```python
from zerorot import ZeroRotAdapter
from zerorot.integrations import ZeroRotClaudeMiddleware, create_claude_query_tool

adapter = ZeroRotAdapter(
    initial_state={"meta": {"session_id": "claude-1"}},
    session_id="claude-1",
    data_dir=".zerorot",
)

middleware = ZeroRotClaudeMiddleware(adapter)
bounded_messages, receipt = middleware.prepare_messages(
    conversation_history,
    new_user_message="What's my status?",
)
query_tool = create_claude_query_tool(adapter)
```

## Pi

Install: `pip install -e ".[pi]"` (no extra deps)

```python
from zerorot import ZeroRotAdapter
from zerorot.integrations import ZeroRotPiPlugin

adapter = ZeroRotAdapter(
    initial_state={"meta": {"session_id": "pi-1"}},
    session_id="pi-1",
    data_dir=".zerorot",
)

plugin = ZeroRotPiPlugin(adapter)
bounded_messages, receipt = plugin.intercept_conversation(
    conversation,
    new_user_input="Deploy to production",
)
tools = plugin.get_tool_definitions()
result = plugin.execute_tool("query_memory_fact", {"key": "project.status"})
```

## Shared guarantees

- Intercept growing transcripts and return bounded 2-message payloads
- Expose `query_fact` to retrieve individual facts without dumping the ledger
- Return per-turn receipts proving message count stays at 2
- Work without API keys in tests
