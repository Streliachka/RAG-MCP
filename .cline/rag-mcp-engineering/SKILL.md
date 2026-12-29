---
name: rag-mcp-engineering
description: Engineering guidelines for the RAG-MCP project. Use when developing, debugging, testing or extending its Python MCP server, LM Studio embeddings integration, Qdrant retrieval, search_knowledge tool, vector database configuration or related RAG functionality.
---

# RAG-MCP Engineering

## 1. Project mission

Maintain and extend a local Retrieval-Augmented Generation system exposed through MCP.

The primary goals are:

- Reliable semantic search.
- Correct embedding generation and retrieval.
- Stable MCP communication.
- Predictable error handling.
- Preservation of indexed knowledge.
- Minimal, verifiable code changes.

Do not redesign working components without a demonstrated technical reason.

## 1a. Mandatory vs Recommended

This document distinguishes between:

**Mandatory (correctness and safety)**
- Rules that must be satisfied for correct or safe runtime behaviour.
- Violating a mandatory rule produces incorrect results, data loss, or protocol errors.

**Recommended (engineering best practice)**
- Rules that improve clarity, maintainability or diagnostic quality.
- Violating a recommended rule is not necessarily a defect but should be justified.

When reviewing or implementing changes, treat mandatory rules as non-negotiable and recommended rules as guiding principles unless a clear technical reason exists to deviate.

## 2. Known project architecture

The project currently uses the following architecture.

### Components

**LLM client**
- LM Studio hosts the language model.
- The model can request MCP tools through the connected client.
- The LLM decides when to invoke `search_knowledge`.

**MCP server**
- Python implementation.
- Uses the MCP Python SDK and FastMCP.
- Uses stdio transport.
- Exposes the `search_knowledge` tool.

**Embedding provider**
- LM Studio provides an OpenAI-compatible embeddings API.
- Current known embedding model: `text-embedding-bge-m3`.
- Current known embedding dimension: 1024.

**Vector database**
- Qdrant.
- Local HTTP endpoint.
- Current known collection: `rag_test`.
- Current known distance metric: Cosine.

### Request flow

The expected request flow is:

1. User sends a question to the LLM client.
2. The LLM decides whether knowledge retrieval is needed.
3. The client invokes the MCP tool `search_knowledge`.
4. The MCP server receives the query.
5. The MCP server requests an embedding from LM Studio.
6. The MCP server sends the query vector to Qdrant.
7. Qdrant returns matching points and payloads.
8. The MCP server formats and returns the results.
9. The LLM uses the retrieved information to formulate its response.

Important: The MCP server performs retrieval. It does not generate the final natural-language answer.

Treat this architecture as the current baseline, not an immutable specification. Verify actual project files and runtime configuration before making changes.

## 3. Inspect the project before implementation

Before modifying code, inspect:

- `server.py`
- `test_mcp.py`
- `requirements.txt`
- `.env` (never display or expose secrets)
- Relevant configuration files.
- Current Git status and diff.
- Existing logs and test results.

These are inspection-time actions performed during development or debugging, not mandatory runtime checks.

Identify the actual project structure rather than assuming filenames or paths.

Inspect installed package versions when library behavior matters.

Do not upgrade dependencies just because a newer version exists.

Do not replace working implementations with alternative libraries without justification.

## 4. Configuration and environment

The current known configuration baseline is:

- LM Studio API base: `http://localhost:1234/v1`
- Embedding model: `text-embedding-bge-m3`
- Qdrant URL: `http://127.0.0.1:6333`
- Collection: `rag_test`
- Vector dimension: `1024`

These are reference values only. Read the actual `.env` and runtime configuration before relying on them.

Rules:

- Keep configuration external to application code.
- Never hardcode API keys or credentials.
- Validate required environment variables at startup. Report missing or invalid configuration clearly.
- Optional variables with intentional defaults may use silent fallback (for example, LM Studio API key defaults to a placeholder for local use).
- Do not print secrets in logs or diagnostic output.

## 5. Embedding integration

When working with the LM Studio embedding client, verify (inspection-time):

1. Base URL.
2. Model identifier.
3. Request format.
4. Response structure.
5. Embedding dimensions.
6. Timeout configuration.
7. Connection behavior.
8. Compatibility with existing indexed vectors.

Query embeddings must use a compatible embedding model and preprocessing pipeline with the indexed documents.

Mandatory runtime validations:

- Validate returned embeddings before sending them to Qdrant.
- Verify that the embedding vector has the expected dimension.
- Verify that the response data is non-empty before accessing elements (prevents IndexError).

The remaining checklist items from the inspection list above are recommended for initial setup and debugging, not mandatory per request.

## 6. Qdrant integration

The MCP server currently uses Qdrant for retrieval.

Before changing Qdrant-related code, inspect:

- Collection existence (recommended for diagnostics, not mandatory per search).
- Collection vector configuration.
- Vector dimensions.
- Distance metric.
- Point count.
- Payload structure.
- Existing search behavior.

Checking collection existence before every search is a recommended diagnostic step, not a mandatory requirement. The collection is expected to exist; if it does not, `query_points` will raise an exception that the error handler will surface.

Known payload fields include:

- `id`
- `url`
- `title`
- `docAuthor`
- `description`
- `docSource`
- `chunkSource`
- `published`
- `wordCount`
- `token_count_estimate`
- `text`

The `text` field contains the main chunk content. The `title` field contains the document title.

Verify actual payload contents before relying on these fields. Not every payload field must be returned in the search result. Return metadata fields that are useful for the client (for example, `title` and `text`). Additional fields may be included when they provide retrieval value.

### Retrieval rules

- Preserve the existing payload structure.
- Return useful source metadata with retrieved text. Not every payload field must be included.
- Handle missing optional metadata safely.
- Do not silently discard relevant search results (points that contain usable `text` content).
- Do not introduce arbitrary score thresholds.
- Do not change the distance metric without evidence and a migration plan.
- Do not delete, recreate or bulk-update collections without explicit user approval.

The current `search_knowledge` operation is intended to be read-only.

Keep it read-only unless the user explicitly requests additional write capabilities.

## 7. MCP server implementation

The server uses Python and FastMCP with stdio transport.

When changing MCP functionality:

- Preserve the existing transport unless there is a specific reason to change it.
- Verify the installed MCP SDK API.
- Keep tool names and schemas stable where possible.
- Provide clear descriptions of tool behavior.
- Validate tool arguments.
- Return predictable, useful responses.
- Handle service failures without crashing the MCP server unnecessarily.

### stdio requirements

- stdout is reserved for MCP protocol communication.
- Diagnostic logs must go to stderr.
- Never use ordinary `print()` for debugging in the server process.
- Avoid additional processes or output that corrupts the protocol stream.

### Tool contract

The current primary tool is:

`search_knowledge(query, limit)`

Before changing its interface, inspect its actual implementation and client usage.

Avoid breaking existing clients by renaming tools, changing argument types or changing response formats without justification.

## 8. Error handling and diagnostics

Investigate failures by identifying which component actually failed.

| Component | Examples of failures |
|---|---|
| LM Studio | Connection refused, timeout, invalid model |
| Embeddings | Invalid response, empty vector, dimension mismatch |
| Qdrant | Connection failure, missing collection, invalid vector |
| MCP | Initialization failure, transport error, invalid tool call |
| Application | Validation errors, unexpected exceptions |

Distinguish between error categories during investigation (connection errors, timeouts, invalid requests, invalid responses, data validation errors, unexpected application exceptions). This distinction is recommended for diagnostics and logging, not necessarily for separate exception handlers.

Multiple exception classes with identical handling behaviour may share a single handler (for example, timeout exceptions from different libraries).

A generic exception handler (`except Exception`) is the mandatory final fallback. Specific handlers for known failure types should be placed before the generic handler.

Do not classify every failure as a timeout or connection problem.

Preserve exception details in diagnostic logs.

Return concise and useful error messages to MCP clients without exposing credentials, internal secrets or unnecessarily large tracebacks.

Do not catch exceptions and return an empty search result when the operation actually failed.

## 9. Testing strategy

Test components independently before testing the complete integration.

### Embedding tests (recommended)

Verify:

- LM Studio is reachable.
- The configured model exists.
- Embedding generation succeeds.
- Returned vectors have the expected dimension.
- Returned values are valid.

### Qdrant tests (recommended)

Verify:

- Qdrant is reachable.
- The expected collection exists.
- Collection configuration is compatible.
- Existing points can be searched.
- Returned payloads contain the expected text.

### MCP tests (mandatory)

Use the project's existing MCP test client where appropriate.

Verify:

- Server starts successfully.
- MCP initialization succeeds.
- The expected tool is registered.
- Tool arguments are accepted.
- Tool invocation returns expected content.
- Errors are handled correctly.

### End-to-end tests

Verify the complete flow through the intended client:

LLM client → MCP → LM Studio embeddings → Qdrant → MCP response → LLM.

A successful isolated Python test does not prove that the complete client integration works.

Never claim successful testing without observing the actual result.

## 10. Development environment

The project currently targets Windows.

Known environment:

- Python 3.13.
- Project-local virtual environment: `.venv`.
- PowerShell.
- LM Studio running locally.
- Qdrant running locally.

Rules:

- Use the existing `.venv`.
- Prefer the project's Python executable.
- Use PowerShell-compatible commands.
- Prefer concise single-line commands when practical.
- Do not assume Linux utilities are available.
- Do not install dependencies globally when project-local installation is sufficient.
- Do not kill unrelated Python processes to restart the MCP server.

When changing dependencies, update the appropriate dependency manifest.

## 11. Dependency management

Inspect installed versions before changing dependencies.

The following dependencies are important to the project's core functionality. Inspect their installed versions carefully:

- `mcp`
- `qdrant-client`
- `openai`
- `python-dotenv`

Other packages (such as `httpx`, `httpx2`, `pydantic`, `httpcore`) may be used directly or transitively. Evaluate whether each directly imported package should be declared explicitly in `requirements.txt` or whether its transitive dependency through another package is sufficient. Do not add additional dependencies merely because a package is imported — first verify that version pinning and direct declaration are necessary.

Do not assume that similarly named classes from different packages are interchangeable.

Verify imports, exception classes, constructors and method signatures against the installed versions.

Avoid unnecessary dependency upgrades.

If a dependency change is required, explain why and verify compatibility with the rest of the project.

## 12. Data integrity and safety

The Qdrant collection contains indexed knowledge that may be difficult or expensive to reconstruct.

Therefore:

- Never delete the collection without approval.
- Never recreate the collection as a debugging shortcut.
- Never bulk-update or overwrite points without approval.
- Never change embedding dimensions without a migration strategy.
- Never run ingestion against the production collection merely to test a change.
- Prefer isolated test collections for destructive or experimental operations.
- Preserve existing indexed data.

Ask for explicit approval before any potentially destructive database operation.

## 13. Implementation workflow

For every non-trivial task:

1. Understand the requested behavior.
2. Inspect the existing implementation.
3. Identify affected components.
4. Establish the root cause or implementation requirements.
5. Propose the smallest appropriate change.
6. Modify only relevant files.
7. Run targeted tests.
8. Verify integration behavior when applicable.
9. Inspect the Git diff.
10. Report the result and remaining limitations.

Distinguish between mandatory steps (inspect existing implementation, identify affected components, verify integration behavior, inspect Git diff) and recommended steps (run targeted tests, report remaining limitations) when time or context is limited. Steps 1–4 are mandatory before any code change. Steps 7–10 depend on task complexity.

Do not combine unrelated changes into one task.

Do not refactor working code merely to make it look cleaner.

## 14. Completion report

After implementation, report:

### Changes
What was modified and why?

### Architecture impact
Which components are affected?

### Files
Which files changed?

### Tests
Which commands were executed and what were their actual results?

### Compatibility
Does the change preserve the existing MCP tool contract and Qdrant data?

### Remaining concerns
What is not yet verified?

Include a concise Git diff when code was modified.

## Definition of done

A change is complete only when:

- The intended behavior is implemented.
- Existing functionality remains intact.
- Relevant tests have been executed (mandatory for bug fixes; recommended for new features).
- MCP communication remains valid.
- Qdrant data remains intact.
- No unsupported assumptions are presented as verified facts.