"""Integration modules for 0(rot) with popular AI frameworks.

Provides drop-in middleware for LangChain, Claude SDK, and Pi that intercept
growing conversation transcripts and use bounded two-message 0(rot) payloads.
"""

from zerorot.integrations.langchain_integration import (
    intercept_langchain_messages,
    ZeroRotLangChainCallback,
)
from zerorot.integrations.claude_integration import (
    intercept_claude_messages,
    ZeroRotClaudeMiddleware,
    create_claude_query_tool,
    execute_claude_query_tool,
)
from zerorot.integrations.pi_integration import (
    intercept_pi_messages,
    ZeroRotPiPlugin,
    create_pi_plugin_manifest,
)

__all__ = [
    "intercept_langchain_messages",
    "ZeroRotLangChainCallback",
    "intercept_claude_messages",
    "ZeroRotClaudeMiddleware",
    "create_claude_query_tool",
    "execute_claude_query_tool",
    "intercept_pi_messages",
    "ZeroRotPiPlugin",
    "create_pi_plugin_manifest",
]
