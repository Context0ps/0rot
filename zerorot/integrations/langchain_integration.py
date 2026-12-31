"""LangChain integration for 0(rot) bounded memory.

Provides a callback handler that intercepts message lists and uses
from_traditional_history to return bounded two-message payloads.

This is an optional integration. Install with: pip install -e ".[langchain]"
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

try:
    from langchain.schema import BaseMessage, HumanMessage, SystemMessage
    from langchain.callbacks.base import BaseCallbackHandler
    
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    BaseCallbackHandler = object  # type: ignore


class ZeroRotLangChainCallback(BaseCallbackHandler):
    """LangChain callback that intercepts messages and applies 0(rot) bounded memory.
    
    Usage:
        from zerorot.integrations.langchain_integration import ZeroRotLangChainCallback
        from zerorot import ZeroRotAdapter
        
        adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "lc-1"}},
            session_id="lc-1",
            data_dir=".zerorot",
            max_scratchpad_bytes=10000,
        )
        
        callback = ZeroRotLangChainCallback(adapter, system_persona="You are helpful")
        # Use callback with LangChain chains or agents
    """
    
    def __init__(
        self,
        adapter: Any,
        system_persona: str = "You are a helpful assistant",
        auto_commit: bool = True,
    ):
        super().__init__()
        self.adapter = adapter
        self.system_persona = system_persona
        self.auto_commit = auto_commit
        self.last_receipt: Optional[Any] = None
    
    def get_last_receipt(self) -> Optional[Any]:
        """Get the receipt from the last message interception."""
        return self.last_receipt


def intercept_langchain_messages(
    adapter: Any,
    messages: List[Dict[str, str]],
    system_persona: str = "You are a helpful assistant",
    new_user_delta: Optional[str] = None,
    auto_commit: bool = True,
) -> Tuple[List[Dict[str, str]], Any]:
    """Intercept LangChain-style messages and return bounded 0(rot) payload.
    
    Takes a growing message list and returns only the two-message bounded payload
    plus a receipt. Prior transcript is not forwarded.
    
    Args:
        adapter: ZeroRotAdapter instance
        messages: List of message dicts with 'role' and 'content'
        system_persona: System instructions
        new_user_delta: New user input (if not already in messages)
        auto_commit: Whether to auto-commit extracted state
    
    Returns:
        (bounded_payload, receipt): Two-message payload and metadata receipt
    """
    # Extract system message if present
    system_msg = None
    chat_history = []
    
    for msg in messages:
        role = msg.get("role", "")
        content = msg.get("content", "")
        
        if role == "system":
            system_msg = content
        else:
            chat_history.append({"role": role, "content": content})
    
    # Use provided system persona or extracted one
    if system_msg:
        system_persona = system_msg
    
    # If new_user_delta is provided, it's the latest turn
    if new_user_delta:
        delta = new_user_delta
    elif chat_history and chat_history[-1].get("role") == "user":
        # Extract the last user message as the delta
        delta = chat_history[-1]["content"]
        chat_history = chat_history[:-1]
    else:
        # No new user input
        delta = ""
    
    # Convert to bounded payload
    payload, receipt = adapter.from_traditional_history(
        system_persona=system_persona,
        chat_history=chat_history,
        new_user_delta=delta,
        auto_commit=auto_commit,
    )
    
    return payload, receipt


def convert_to_langchain_messages(payload: List[Dict[str, str]]) -> List[Any]:
    """Convert 0(rot) payload to LangChain Message objects.
    
    Only works if langchain is installed.
    """
    if not LANGCHAIN_AVAILABLE:
        raise ImportError("LangChain is not installed. Install with: pip install -e '.[langchain]'")
    
    messages = []
    for msg in payload:
        role = msg.get("role", "")
        content = msg.get("content", "")
        
        if role == "system":
            messages.append(SystemMessage(content=content))
        elif role == "user":
            messages.append(HumanMessage(content=content))
    
    return messages
