
import math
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


def validate_embedding_vector(vector: list, expected_size: int) -> list:
    """
    Validate embedding vector values for quality and completeness.
    
    Checks:
    - Vector size matches expected VECTOR_SIZE
    - All values are finite (no NaN or Infinity)
    - No missing or null values
    
    Args:
        vector: The embedding vector as a list of floats
        expected_size: The expected dimension size (e.g., 1024)
    
    Returns:
        A list of validation error messages (empty if all checks pass)
    """
    validation_errors = []
    
    # Check for NaN values
    nan_indices = [i for i, value in enumerate(vector) if value is not None and math.isnan(value)]
    if nan_indices:
        validation_errors.append(
            f"Vector contains {len(nan_indices)} NaN value(s) at indices: "
            f"{', '.join(map(str, nan_indices[:10]))}" +
            ("..." if len(nan_indices) > 10 else "")
        )
    
    # Check for Infinity values
    inf_indices = [i for i, value in enumerate(vector) if value is not None and math.isinf(value)]
    if inf_indices:
        validation_errors.append(
            f"Vector contains {len(inf_indices)} Infinity value(s) at indices: "
            f"{', '.join(map(str, inf_indices[:10]))}" +
            ("..." if len(inf_indices) > 10 else "")
        )
    
    # Check for missing or null values
    missing_count = sum(1 for value in vector if value is None)
    if missing_count > 0:
        validation_errors.append(
            f"Vector contains {missing_count} missing or null value(s)."
        )
    
    # Verify vector size
    if len(vector) != expected_size:
        validation_errors.append(
            f"Vector dimension ({len(vector)}) does not match expected size ({expected_size})."
        )
    
    return validation_errors


@mcp.tool()
def search_knowledge(query: str, limit: int = 5) -> str:
    """
    Search the existing knowledge base for text relevant to the query.

    Returns matching text chunks with similarity scores.
    This tool is read-only and does not modify the Qdrant database.
    """
    # Input validation: query must not be empty
    query = query.strip() if query else ""
    
    if not query:
        return "Error: query must not be empty."
    
    # Input validation: limit must be a positive integer (excluding bool type)
    if isinstance(limit, bool) or not isinstance(limit, int):
        return f"Error: invalid limit parameter. Expected positive integer, received {type(limit).__name__}."
    
    if limit <= 0:
        return f"Error: invalid limit parameter. Expected positive integer, received {limit}."
    
    try:
        embedding_response = embedding_client.embeddings.create(
            model=EMBEDDING_MODEL,
            input=query,
        )

        # Validate embedding response data exists and is not empty
        if not embedding_response.data:
            return "Error: embedding response returned empty data. The model may not be loaded in LM Studio."
        
        # Validate the first embedding item exists
        if not embedding_response.data[0]:
            return "Error: embedding response contains no valid embedding data."
        
        vector = embedding_response.data[0].embedding
        
        # Validate embedding dimension matches expected VECTOR_SIZE
        if len(vector) != VECTOR_SIZE:
            return (
                f"Error: embedding dimension mismatch. "
                f"Expected {VECTOR_SIZE}, received {len(vector)}."
            )
        
        # Validate embedding vector values are finite (no NaN or Infinity)
        validation_errors = validate_embedding_vector(vector, VECTOR_SIZE)
        if validation_errors:
            return (
                f"Error: embedding vector contains invalid values. "
                f"\n{chr(10).join(validation_errors)}"
            )
        
        # Proceed with Qdrant query only when embedding validation passes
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
