
import httpx
import httpx2
import logging
import os

from dotenv import load_dotenv
from httpx2 import Timeout
from openai import APITimeoutError, APIConnectionError, OpenAI
from qdrant_client import QdrantClient
from mcp.server.fastmcp import FastMCP

load_dotenv()

logging.basicConfig(level=logging.INFO)

LM_STUDIO_URL = os.getenv("LM_STUDIO_URL", "http://localhost:1234/v1")
LM_STUDIO_API_KEY = os.getenv("LM_STUDIO_API_KEY", "lm-studio")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "text-embedding-bge-m3")

QDRANT_URL = os.getenv("QDRANT_URL", "http://127.0.0.1:6333")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "rag_test")

VECTOR_SIZE = int(os.getenv("VECTOR_SIZE", "1024"))

embedding_client = OpenAI(
    base_url=LM_STUDIO_URL,
    api_key=LM_STUDIO_API_KEY,
    timeout=Timeout(connect=5.0, read=60.0, write=30.0, pool=10.0),
)

qdrant_client = QdrantClient(url=QDRANT_URL, timeout=30)

mcp = FastMCP("rag-knowledge")


@mcp.tool()
def search_knowledge(query: str, limit: int = 5) -> str:
    """
    Search the existing knowledge base for text relevant to the query.

    Returns matching text chunks with similarity scores.
    This tool is read-only and does not modify the Qdrant database.
    """
    query = query.strip()

    if not query:
        return "Error: query must not be empty."

    limit = max(1, min(limit, 10))

    try:
        embedding_response = embedding_client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=query,
        )

        if not embedding_response.data:
            return "Error: embedding response returned empty data. The model may not be loaded in LM Studio."

        vector = embedding_response.data[0].embedding

        if len(vector) != VECTOR_SIZE:
            return (
                f"Error: embedding dimension mismatch. "
                f"Expected {VECTOR_SIZE}, received {len(vector)}."
            )

        search_response = qdrant_client.query_points(
            collection_name=COLLECTION_NAME,
            query=vector,
            limit=limit,
            with_payload=True,
            with_vectors=False,
        )

        if not search_response.points:
            return "No relevant documents found."

        results = []

        for index, point in enumerate(search_response.points, start=1):
            payload = point.payload or {}
            text = payload.get("text", "").strip()

            if not text:
                continue

            title = payload.get("title", "Unknown")
            score = point.score

            results.append(
                f"[Result {index}]\n"
                f"Title: {title}\n"
                f"Score: {score:.4f}\n"
                f"Text:\n{text}"
            )

        if not results:
            return "Matching points were found, but they contain no text."

        return "\n\n---\n\n".join(results)

    except (APITimeoutError, httpx2.TimeoutException, httpx.TimeoutException):
        logging.exception("Request timed out")
        return "Error: request timed out. One of the services (LM Studio or Qdrant) may be slow or unresponsive."

    except APIConnectionError:
        logging.exception("Service connection failed")
        return "Error: cannot connect to LM Studio. Check that the service is running and the URL is correct."

    except Exception:
        logging.exception("Knowledge search failed")
        return "Error: knowledge search failed. Check the MCP server logs."


if __name__ == "__main__":
    mcp.run(transport="stdio")
