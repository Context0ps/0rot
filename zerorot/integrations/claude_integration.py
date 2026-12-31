"""Claude integration for 0(rot) bounded memory.

Provides middleware for Claude SDK/API that intercepts conversation history
and uses bounded two-message payloads.

No live Anthropic API key required for tests.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple


class ZeroRotClaudeMiddleware:
    """Middleware for Claude SDK that applies 0(rot) bounded memory.
    
    Intercepts Claude conversation history before model calls and replaces
    it with the bounded two-message payload.
    
    Usage:
        from zerorot.integrations.claude_integration import ZeroRotClaudeMiddleware
        from zerorot import ZeroRotAdapter
        
        adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "claude-1"}},
            session_id="claude-1",
            data_dir=".zerorot",
        )
        
        middleware = ZeroRotClaudeMiddleware(adapter)
        
        # Before calling Claude API
        bounded_messages, receipt = middleware.prepare_messages(
            conversation_history,
            new_user_message="What's the status?",
        )
        # Send bounded_messages to Claude (only 2 messages)
    """
    
    def __init__(
        self,
        adapter: Any,
        system_prompt: str = "You are Claude, a helpful AI assistant",
        auto_commit: bool = True,
    ):
        self.adapter = adapter
        self.system_prompt = system_prompt
        self.auto_commit = auto_commit
        self.last_receipt: Optional[Any] = None
    
    def prepare_messages(
        self,
        conversation_history: List[Dict[str, str]],
        new_user_message: str,
        system_override: Optional[str] = None,
    ) -> Tuple[List[Dict[str, str]], Any]:
        """Prepare bounded messages for Claude API.
        
        Args:
            conversation_history: Growing list of prior messages
            new_user_message: New user input for this turn
            system_override: Optional system prompt override
        
        Returns:
            (bounded_messages, receipt): Two messages and metadata
        """
        system = system_override or self.system_prompt
        
        payload, receipt = self.adapter.from_traditional_history(
            system_persona=system,
            chat_history=conversation_history,
            new_user_delta=new_user_message,
            auto_commit=self.auto_commit,
        )
        
        self.last_receipt = receipt
        return payload, receipt
    
    def get_last_receipt(self) -> Optional[Any]:
        """Get the receipt from the last prepare_messages call."""
        return self.last_receipt
    
    def query_fact(self, key: str, version: Optional[int] = None) -> Any:
        """Query a fact from the scratchpad without dumping full state.
        
        Exposes the adapter's query_fact capability.
        """
        return self.adapter.query_fact(key, version)


def intercept_claude_messages(
    adapter: Any,
    messages: List[Dict[str, str]],
    new_user_message: str,
    system_prompt: str = "You are Claude, a helpful AI assistant",
) -> Tuple[List[Dict[str, str]], Any]:
    """Standalone function to intercept Claude messages.
    
    Args:
        adapter: ZeroRotAdapter instance
        messages: Prior conversation history
        new_user_message: New user input
        system_prompt: System instructions
    
    Returns:
        (bounded_payload, receipt): Two messages and metadata
    """
    payload, receipt = adapter.from_traditional_history(
        system_persona=system_prompt,
        chat_history=messages,
        new_user_delta=new_user_message,
        auto_commit=True,
    )
    
    return payload, receipt


def create_claude_query_tool(adapter: Any) -> Dict[str, Any]:
    """Create a Claude-compatible tool definition for querying facts.
    
    Returns a tool schema that Claude can use to query the scratchpad
    without dumping the full ledger into the prompt.
    """
    return {
        "name": "query_zerorot_fact",
        "description": (
            "Query a specific fact from the 0(rot) memory ledger by dotted key path. "
            "Returns only the requested fact, not the full scratchpad state. "
            "Example paths: 'user.id', 'preferences.theme', 'counters.visits'"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "key": {
                    "type": "string",
                    "description": "Dotted path to the fact (e.g., 'user.preferences.theme')",
                },
                "version": {
                    "type": "integer",
                    "description": "Optional version number to query from historical state",
                },
            },
            "required": ["key"],
        },
    }


def execute_claude_query_tool(adapter: Any, key: str, version: Optional[int] = None) -> Any:
    """Execute the query_zerorot_fact tool.
    
    This would be called by your Claude tool execution handler.
    """
    return adapter.query_fact(key, version)
