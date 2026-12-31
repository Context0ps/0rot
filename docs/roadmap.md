# Roadmap

Early public preview (`0.1.0`). Near-term priorities:

- Keep the no-model offline demos and claim tests as the default contributor path.
- Harden adapter ergonomics for drop-in chat-history interception without changing defaults.
- Expand integration docs and examples for LangChain, Claude tool use, and Pi.
- Optional pluggable tokenizers behind an opt-in flag (default remains characters/4).
- Packaging polish (console scripts, typed public surface) without renaming the
  import path away from `core` unless a later major release plans it.

Out of scope for the preview unless explicitly requested: vendor model evals,
dollar-cost benchmarks, and hosted databases.
