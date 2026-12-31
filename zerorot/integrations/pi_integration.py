"""Pi integration for 0(rot) bounded memory.

Provides a Pi plugin/tool that intercepts conversation history and exposes
query_fact as a callable tool without dumping the full ledger.

No live Pi API required for tests.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple


class ZeroRotPiPlugin:
    """Pi plugin that applies 0(rot) bounded memory to conversations.
    
    Intercepts Pi's growing transcript and returns bounded payloads.
    Exposes query_fact as a tool Pi agents can call.
    
    Usage:
        from zerorot.integrations.pi_integration import ZeroRotPiPlugin
        from zerorot import ZeroRotAdapter
        
        adapter = ZeroRotAdapter(
            initial_state={"meta": {"session_id": "pi-1"}},
            session_id="pi-1",
            data_dir=".zerorot",
        )
        
        plugin = ZeroRotPiPlugin(adapter)
        
        # Intercept Pi conversation
        bounded_messages, receipt = plugin.intercept_conversation(
            conversation_history,
            new_user_input="Check the logs",
        )
        # Send only bounded_messages to the model
    """
    
    def __init__(
        self,
        adapter: Any,
        system_prompt: str = "You are Pi, a helpful coding assistant",
        auto_commit: bool = True,
    ):
        self.adapter = adapter
        self.system_prompt = system_prompt
        self.auto_commit = auto_commit
        self.last_receipt: Optional[Any] = None
    
    def intercept_conversation(
        self,
        conversation_history: List[Dict[str, str]],
        new_user_input: str,
        system_override: Optional[str] = None,
    ) -> Tuple[List[Dict[str, str]], Any]:
        """Intercept Pi conversation and return bounded payload.
        
        Args:
            conversation_history: Growing list of prior messages
            new_user_input: New user input for this turn
            system_override: Optional system prompt override
        
        Returns:
            (bounded_messages, receipt): Two messages and metadata
        """
        system = system_override or self.system_prompt
        
        payload, receipt = self.adapter.from_traditional_history(
            system_persona=system,
            chat_history=conversation_history,
            new_user_delta=new_user_input,
            auto_commit=self.auto_commit,
        )
        
        self.last_receipt = receipt
        return payload, receipt
    
    def get_last_receipt(self) -> Optional[Any]:
        """Get the receipt from the last intercept_conversation call."""
        return self.last_receipt
    
    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        """Get Pi-compatible tool definitions.
        
        Returns tools that Pi agents can call to interact with 0(rot).
        """
        return [
            {
                "name": "query_memory_fact",
                "description": (
                    "Query a specific fact from the 0(rot) memory without loading "
                    "the full scratchpad. Use dotted paths like 'user.id' or "
                    "'environment.target_host' to retrieve individual values."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "key": {
                            "type": "string",
                            "description": "Dotted path to the fact (e.g., 'counters.visits')",
                        },
                        "version": {
                            "type": "integer",
                            "description": "Optional: query from a specific historical version",
                        },
                    },
                    "required": ["key"],
                },
            },
            {
                "name": "get_memory_receipt",
                "description": (
                    "Get the current memory receipt showing message count, token usage, "
                    "scratchpad size, and whether the ceiling is respected."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {},
                },
            },
        ]
    
    def execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
        """Execute a 0(rot) tool.
        
        Args:
            tool_name: Name of the tool to execute
            arguments: Tool arguments
        
        Returns:
            Tool result (JSON-serializable)
        """
        if tool_name == "query_memory_fact":
            key = arguments.get("key")
            version = arguments.get("version")
            
            if not key:
                return {"error": "Missing required argument: key"}
            
            result = self.adapter.query_fact(key, version)
            return {
                "key": key,
                "value": result,
                "version": version or self.adapter.current_version(),
            }
        
        elif tool_name == "get_memory_receipt":
            if self.last_receipt:
                return self.last_receipt.to_dict()
            else:
                return {"error": "No receipt available yet"}
        
        else:
            return {"error": f"Unknown tool: {tool_name}"}
    
    def query_fact(self, key: str, version: Optional[int] = None) -> Any:
        """Direct access to query_fact for convenience."""
        return self.adapter.query_fact(key, version)


def create_pi_plugin_manifest(adapter_data_dir: str = ".zerorot") -> Dict[str, Any]:
    """Create a Pi plugin manifest for 0(rot) integration.
    
    Returns a manifest that describes the plugin to Pi.
    """
    return {
        "name": "zerorot-memory",
        "version": "1.0.0",
        "description": "0(rot) bounded memory plugin for Pi coding agents",
        "author": "0(rot) Open Source Team",
        "tools": [
            {
                "name": "query_memory_fact",
                "description": "Query a fact from 0(rot) memory by dotted path",
            },
            {
                "name": "get_memory_receipt",
                "description": "Get memory usage receipt",
            },
        ],
        "config": {
            "data_dir": adapter_data_dir,
        },
    }


def intercept_pi_messages(
    adapter: Any,
    messages: List[Dict[str, str]],
    new_user_input: str,
    system_prompt: str = "You are Pi, a helpful coding assistant",
) -> Tuple[List[Dict[str, str]], Any]:
    """Standalone function to intercept Pi messages.
    
    Args:
        adapter: ZeroRotAdapter instance
        messages: Prior conversation history
        new_user_input: New user input
        system_prompt: System instructions
    
    Returns:
        (bounded_payload, receipt): Two messages and metadata
    """
    payload, receipt = adapter.from_traditional_history(
        system_persona=system_prompt,
        chat_history=messages,
        new_user_delta=new_user_input,
        auto_commit=True,
    )
    
    return payload, receipt
