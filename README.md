# RAG-MCP

Local Retrieval-Augmented Generation (RAG) service exposed through the Model Context Protocol (MCP).

RAG-MCP provides an MCP-compatible interface for searching an existing Qdrant vector database. It generates query embeddings through LM Studio and retrieves relevant text chunks from Qdrant.

The service is designed to work with local LLM applications such as LM Studio, allowing models to access an existing knowledge base through MCP tools.

---

## 1. Overview

### Purpose

The project exposes an existing vector database as an MCP tool.

It does not implement document ingestion, parsing, chunking, embedding generation for documents, or indexing.

Its only responsibility is retrieval:

1. Receive a natural-language query from an MCP client.
2. Generate an embedding for the query using LM Studio.
3. Search the existing Qdrant collection.
4. Retrieve matching text chunks and metadata.
5. Return the results to the MCP client.

The LLM decides when to invoke the search tool and how to use the retrieved information.

### Main features

- Local execution.
- MCP over stdio transport.
- LM Studio OpenAI-compatible API.
- BGE-M3 query embeddings.
- Qdrant vector search.
- Read-only database access.
- Text chunk retrieval with similarity scores.
- Compatible with MCP clients supporting stdio.

### Current environment

| Component | Configuration |
|---|---|
| Python | 3.13.0 |
| MCP SDK | 1.30.0 |
| Qdrant Client | 1.21.0 |
| Embedding model | text-embedding-bge-m3 |
| Embedding dimensions | 1024 |
| Vector database | Qdrant |
| Collection | rag_test |
| Transport | stdio |
| LLM runtime | LM Studio |

---

## 2. Architecture

### High-level architecture

```text
                  MCP Client
                 (Gemma 4)
                     |
                     |
                 MCP / stdio
                     |
                     v
             +---------------+
             |   RAG-MCP     |
             | Python Server |
             +---------------+
                     |
            search_knowledge()
                     |
             +---------------+
             |  LM Studio    |
             |  Embeddings   |
             +---------------+
                     |
                Query Vector
                     |
                     v
             +---------------+
             |    Qdrant     |
             | Vector Search |
             +---------------+
                     |
               Matching Points
                     |
                     v
             +---------------+
             |   RAG-MCP     |
             | Result Format |
             +---------------+
                     |
                     v
                 MCP Client
                     |
                     v
                LLM Response
```

### Component responsibilities

**MCP Client (Gemma 4)**

The LLM is responsible for:
- Understanding the user's request.
- Deciding whether knowledge retrieval is necessary.
- Selecting and invoking the appropriate MCP tool.
- Interpreting retrieved chunks.
- Generating the final answer.

The LLM does not communicate directly with Qdrant.

**RAG-MCP Server**

The Python server acts as a bridge between the MCP client, LM Studio embeddings API, and Qdrant.

It:
- Exposes MCP tools.
- Validates tool arguments.
- Generates query embeddings.
- Performs vector searches.
- Formats search results.

**LM Studio**

LM Studio provides an OpenAI-compatible embeddings endpoint.

The server uses the configured embedding model to convert a natural-language query into a numerical vector.

**Qdrant**

Qdrant stores the document chunks and their corresponding vectors.

RAG-MCP searches the existing collection and retrieves matching payloads.

---

## 3. Data Flow

When a user asks a question, the following process takes place.

### Step 1. User request

Example:

"What happens in the story?"

The MCP client determines that searching the knowledge base may be useful.

### Step 2. MCP tool invocation

The client invokes:

```json
{
  "query": "What happens in the story?",
  "limit": 3
}
```

### Step 3. Query embedding

RAG-MCP sends the query to LM Studio:

```python
embedding_response = embedding_client.embeddings.create(
    model=EMBEDDING_MODEL,
    input=query,
)

vector = embedding_response.data[0].embedding
```

The resulting vector contains 1024 dimensions.

The query embedding model must be compatible with the vectors already stored in Qdrant.

### Step 4. Vector search

The server performs a Qdrant search:

```python
search_response = qdrant_client.query_points(
    collection_name=COLLECTION_NAME,
    query=vector,
    limit=limit,
    with_payload=True,
    with_vectors=False,
)
```

Qdrant compares the query vector with the stored vectors and returns the most similar points.

### Step 5. Result extraction

For each matching point, the server extracts:

- `title` — document title.
- `text` — retrieved text chunk.
- `score` — similarity score returned by Qdrant.

### Step 6. MCP response

The results are returned to the MCP client as text.

The LLM uses the retrieved information to construct its answer.

---

## 4. MCP Tools

### search_knowledge

The current server exposes one MCP tool:

`search_knowledge(query, limit)`

**Purpose**

Search the existing knowledge base for text relevant to a natural-language query.

**Parameters**

| Parameter | Type | Required | Default | Description |
|---|---|---|---|---|
| query | string | Yes | — | Natural-language search query |
| limit | integer | No | 5 | Maximum number of results |

The current implementation restricts `limit` to the range 1–10.

**Example invocation**

```json
{
  "query": "Describe the main character",
  "limit": 5
}
```

**Example response**

```text
[Result 1]
Title: dk_utf8.txt
Score: 0.6037
Text:
The retrieved text chunk...

---

[Result 2]
Title: dk_utf8.txt
Score: 0.5962
Text:
Another retrieved text chunk...
```

**Result fields**

- `Title`: source document title.
- `Score`: similarity score returned by Qdrant.
- `Text`: actual text chunk retrieved from the database.

The score is a vector similarity measure, not a probability or a guaranteed measure of factual correctness.

### Tool limitations

The current implementation:

- Searches the configured collection only.
- Does not support document-specific filtering.
- Does not perform keyword or hybrid search.
- Does not rerank results.
- Does not retrieve an entire document.
- Does not modify the vector database.
- Does not automatically validate whether retrieved information is sufficient to answer a question.

---

## 5. Qdrant Integration

### Existing collection

The server connects to an existing Qdrant collection.

Current configuration:

```text
Collection: rag_test
Vector size: 1024
Distance: Cosine
```

The collection contains document chunks rather than complete documents.

### Payload structure

The existing AnythingLLM-generated payload contains fields such as:

```json
{
  "id": "document-id",
  "url": "file://...",
  "title": "dk_utf8.txt",
  "docAuthor": "Unknown",
  "description": "Unknown",
  "docSource": "a text file uploaded by the user.",
  "chunkSource": "localfile://...",
  "published": "...",
  "wordCount": 68691,
  "token_count_estimate": 61609,
  "text": "Actual document chunk..."
}
```

RAG-MCP currently uses:

- `title`
- `text`

Other metadata remains available in the Qdrant payload but is not currently exposed as separate result fields.

### Read-only behavior

RAG-MCP is designed exclusively for retrieval.

It does not call operations that:
- Create collections.
- Delete collections.
- Insert points.
- Update points.
- Delete points.
- Reindex documents.

Document ingestion and indexing remain outside the scope of this project.

---

## 6. Configuration

All runtime configuration is stored in `.env`.

Example:

```env
LM_STUDIO_URL=http://localhost:1234/v1
LM_STUDIO_API_KEY=lm-studio
EMBEDDING_MODEL=text-embedding-bge-m3

QDRANT_URL=http://127.0.0.1:6333
COLLECTION_NAME=rag_test

VECTOR_SIZE=1024
```

### Environment variables

| Variable | Description |
|---|---|
| LM_STUDIO_URL | LM Studio OpenAI-compatible API base URL |
| LM_STUDIO_API_KEY | API key used by the OpenAI client |
| EMBEDDING_MODEL | Embedding model identifier |
| QDRANT_URL | Qdrant server URL |
| COLLECTION_NAME | Existing collection name |
| VECTOR_SIZE | Expected embedding dimension |

The API key can use the local LM Studio placeholder value when authentication is not enabled.

### Important compatibility requirement

The embedding model must be compatible with the vectors already stored in the collection.

Changing the embedding model without reindexing the documents can produce invalid or semantically inconsistent search results.

The vector dimension must also match the collection configuration.

---

## 7. Installation

### Requirements

- Windows.
- Python 3.13.
- LM Studio.
- Qdrant.
- An existing Qdrant collection.
- An embedding model loaded in LM Studio.

### Project structure

```text
RAG-MCP/
│
├── .venv/
│
├── .env
├── .gitignore
├── requirements.txt
├── server.py
├── test_mcp.py
└── README.md
```

### Create virtual environment

```powershell
python -m venv .venv
```

Activate:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Install dependencies

The MCP SDK is pinned to version 1.x because the current server uses the FastMCP API from that SDK generation.

Recommended `requirements.txt`:

```text
mcp[cli]>=1.30,<2
openai
qdrant-client
python-dotenv
```

Install:

```powershell
python -m pip install -r requirements.txt
```

Verify versions:

```powershell
python -c "from importlib.metadata import version; print('MCP:',version('mcp')); print('Qdrant:',version('qdrant-client'))"
```

---

## 8. Running and Testing

### Verify LM Studio and Qdrant

Make sure:
- Qdrant is running.
- The configured embedding model is loaded in LM Studio.
- The embedding endpoint is accessible.
- The configured collection exists.

Example connectivity test:

```powershell
python -c "from dotenv import load_dotenv; import os; from openai import OpenAI; from qdrant_client import QdrantClient; load_dotenv(); e=OpenAI(base_url=os.getenv('LM_STUDIO_URL'),api_key=os.getenv('LM_STUDIO_API_KEY')); v=e.embeddings.create(model=os.getenv('EMBEDDING_MODEL'),input='Connection test').data[0].embedding; q=QdrantClient(url=os.getenv('QDRANT_URL')); c=os.getenv('COLLECTION_NAME'); print('Embedding dimension:',len(v)); print('Collection exists:',q.collection_exists(c)); print('Vector count:',q.count(c,exact=True).count)"
```

Expected results:

```text
Embedding dimension: 1024
Collection exists: True
Vector count: 31
```

The vector count is expected to change as the collection changes.

### Test the MCP server

The project includes `test_mcp.py`, which starts the server as a separate process and communicates with it through stdio.

Run:

```powershell
python test_mcp.py
```

The test performs:

1. Server process startup.
2. MCP initialization.
3. Tool discovery.
4. Invocation of `search_knowledge`.
5. Printing the returned text chunks.

This verifies the actual MCP protocol exchange, not just Python module import.

### MCP Inspector

The MCP CLI can also start the MCP Inspector:

```powershell
mcp dev server.py
```

The Inspector requires Node.js and npm because it uses `npx`.

Node.js is not required for normal RAG-MCP server operation.

---

## 9. LM Studio Integration

RAG-MCP can be registered as a local MCP server in LM Studio.

Open:

`Program → Install → Edit mcp.json`

Example configuration:

```json
{
  "mcpServers": {
    "rag-knowledge": {
      "command": "E:\\AI_Lab\\RAG-MCP\\.venv\\Scripts\\python.exe",
      "args": [
        "E:\\AI_Lab\\RAG-MCP\\server.py"
      ],
      "transport": "stdio"
    }
  }
}
```

The explicit virtual environment Python path ensures that the server uses the dependencies installed in the project environment.

After saving the configuration:

1. Check that `rag-knowledge` appears in the MCP server list.
2. Open a chat with a tool-capable model.
3. Enable the MCP tool.
4. Ask a question requiring information from the knowledge base.

Example prompt:

```text
Search my knowledge base for information about the main character.

Use search_knowledge to retrieve the three most relevant chunks.
Base your answer on the retrieved information.
```

The model should invoke the tool and receive the retrieved chunks.

---

## 10. Error Handling and Troubleshooting

### ModuleNotFoundError: No module named 'mcp.server.fastmcp'

The installed MCP SDK is incompatible with the current server implementation.

The project currently uses MCP SDK 1.x.

Install:

```powershell
python -m pip install --upgrade "mcp[cli]<2"
```

Verify:

```powershell
python -c "from mcp.server.fastmcp import FastMCP; print('FastMCP OK')"
```

### ERROR: npx not found

The MCP Inspector requires Node.js and npm.

This does not prevent normal stdio operation.

Install Node.js if the browser-based Inspector is required.

### Embedding dimension mismatch

The embedding model returns a vector with a different number of dimensions than expected.

Check:

- `VECTOR_SIZE` in `.env`.
- The embedding model loaded in LM Studio.
- The vector configuration of the Qdrant collection.

Do not change the expected dimension blindly. It must match the existing collection.

### Collection not found

Check:

- Qdrant is running.
- `QDRANT_URL` is correct.
- `COLLECTION_NAME` matches the existing collection.

### Knowledge search failed

Check:
- LM Studio is running.
- The embedding model is loaded.
- The embedding API is accessible.
- Qdrant is accessible.
- The collection exists.

The server logs contain the underlying exception details.

### No relevant documents found

Possible causes:

- The collection is empty.
- The query is not semantically related to the stored documents.
- The embedding model is incompatible with the indexed vectors.
- The relevant information is not present in the collection.

---

## 11. Security and Data Handling

The service is intended for local execution.

The MCP server:
- Uses stdio transport.
- Does not expose an HTTP MCP endpoint.
- Does not intentionally transmit document contents to external services.
- Sends query text to the configured LM Studio embedding endpoint.
- Retrieves matching payloads from the configured Qdrant instance.

The actual privacy boundary depends on how LM Studio and Qdrant are configured.

The `.env` file contains runtime configuration and should not be committed to source control.

---

## 12. Current Limitations and Future Development

The current implementation intentionally keeps the retrieval layer minimal.

Potential future improvements:

| Feature | Purpose |
|---|---|
| `list_documents` | Discover available documents |
| Document filtering | Search within a selected document |
| `get_document_info` | Retrieve document metadata |
| Configurable score threshold | Exclude weak matches |
| Result deduplication | Reduce repeated or overlapping chunks |
| Context size limits | Control the amount of text returned to the LLM |
| Hybrid search | Combine vector and keyword retrieval |
| Reranking | Improve relevance ordering |
| Pagination | Retrieve additional results |
| Structured responses | Return metadata and text as separate fields |

These are future enhancements, not features of the current implementation.

---

## 13. Design Principles

The project follows several simple principles:

1. **Separation of responsibilities** — ingestion and retrieval are independent.
2. **Read-only retrieval** — the MCP server does not modify the knowledge base.
3. **Local-first execution** — embeddings, retrieval, and MCP communication run locally.
4. **Minimal dependencies** — no additional database or orchestration framework.
5. **Model independence** — any compatible MCP client can use the retrieval tool.
6. **Explicit configuration** — endpoints, models, and collection names are configurable through `.env`.

---

## 14. Summary

RAG-MCP provides a lightweight MCP interface to an existing Qdrant knowledge base.

It connects local LLMs to stored document chunks without requiring the LLM application to implement embedding generation or vector database integration itself.

The architecture separates three responsibilities:

- LM Studio generates query embeddings.
- Qdrant performs vector retrieval.
- RAG-MCP exposes retrieval capabilities through MCP.

The result is a reusable local knowledge retrieval service that can be connected to different MCP-compatible applications and models.