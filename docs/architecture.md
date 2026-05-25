# Architecture Notes

The scaffold separates deterministic business logic from model-generated text:

- MySQL stores user-owned business data.
- Chroma stores retrievable health knowledge chunks.
- Constraint rules convert self-reported conditions into explicit recommendation limits.
- LangGraph composes context, memory, retrieval, constraints, tool decisions, and response generation.
- MCP clients are isolated adapters for future external data sources.

This project is not a diagnosis system. Health conditions are treated as user-provided constraints for lifestyle planning.

