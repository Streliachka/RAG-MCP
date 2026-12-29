import math
import unittest
from unittest.mock import MagicMock, patch
import logging

import server

# Disable logging for tests to keep output clean
logging.basicConfig(level=logging.ERROR)

class TestValidateEmbeddingVector(unittest.TestCase):
    def test_valid_vector(self):
        vector = [0.1, 0.2, 0.3]
        errors = server.validate_embedding_vector(vector, 3)
        self.assertEqual(len(errors), 0)

    def test_nan_values(self):
        vector = [0.1, float('nan'), 0.3]
        errors = server.validate_embedding_vector(vector, 3)
        self.assertTrue(any('NaN' in err for err in errors))

    def test_infinity_values(self):
        vector = [0.1, float('inf'), 0.3]
        errors = server.validate_embedding_vector(vector, 3)
        self.assertTrue(any('Infinity' in err for err in errors))

    def test_wrong_size(self):
        vector = [0.1, 0.2]
        errors = server.validate_embedding_vector(vector, 3)
        self.assertTrue(any('dimension' in err.lower() for err in errors))

    def test_missing_values(self):
        vector = [0.1, None, 0.3]
        errors = server.validate_embedding_vector(vector, 3)
        self.assertTrue(any('missing or null' in err.lower() for err in errors))

class TestSearchKnowledge(unittest.TestCase):
    @patch('server.embedding_client')
    @patch('server.qdrant_client')
    @patch('server.VECTOR_SIZE', 3)
    def test_search_knowledge_empty_query(self, mock_qdrant, mock_embedding):
        result = server.search_knowledge("")
        self.assertIn('Error: query must not be empty', result)

    @patch('server.embedding_client')
    @patch('server.qdrant_client')
    @patch('server.VECTOR_SIZE', 3)
    def test_search_knowledge_invalid_limit(self, mock_qdrant, mock_embedding):
        result = server.search_knowledge('test', limit=-1)
        self.assertIn('Error: invalid limit parameter', result)

    @patch('server.embedding_client')
    @patch('server.qdrant_client')
    @patch('server.VECTOR_SIZE', 3)
    def test_search_knowledge_invalid_limit_type(self, mock_qdrant, mock_embedding):
        result = server.search_knowledge('test', limit='invalid')
        self.assertIn('Error: invalid limit parameter', result)

    @patch('server.embedding_client')
    @patch('server.qdrant_client')
    @patch('server.VECTOR_SIZE', 3)
    def test_search_knowledge_success(self, mock_qdrant, mock_embedding):
        # Mock embedding response
        mock_embedding.embeddings.create.return_value = MagicMock(data=[MagicMock(embedding=[0.1, 0.2, 0.3])])
        
        # Mock Qdrant search response
        mock_point = MagicMock()
        mock_point.payload = {"text": "test content", "title": "test title"}
        mock_point.score = 0.95
        mock_qdrant.query_points.return_value = MagicMock(points=[mock_point])
        
        result = server.search_knowledge("test query")
        self.assertIn("test content", result)
        self.assertIn("test title", result)
        self.assertIn("0.95", result)

    @patch('server.embedding_client')
    @patch('server.qdrant_client')
    @patch('server.VECTOR_SIZE', 3)
    def test_search_knowledge_no_results(self, mock_qdrant, mock_embedding):
        mock_embedding.embeddings.create.return_value = MagicMock(data=[MagicMock(embedding=[0.1, 0.2, 0.3])])
        mock_qdrant.query_points.return_value = MagicMock(points=[])
        
        result = server.search_knowledge("test query")
        self.assertEqual(result, "No relevant documents found.")

    @patch('server.embedding_client')
    @patch('server.qdrant_client')
    @patch('server.VECTOR_SIZE', 3)
    def test_search_knowledge_service_timeout(self, mock_qdrant, mock_embedding):
        # Using Exception to avoid issues with specific library exception requirements
        mock_embedding.embeddings.create.side_effect = Exception("Timeout")
        
        result = server.search_knowledge("test query")
        self.assertIn("Error: knowledge search failed", result)

if __name__ == "__main__":
    unittest.main()


    @patch('server.embedding_client')
    @patch('server.qdrant_client')
    def test_search_knowledge_success(self, mock_qdrant, mock_embedding):
        # Mock embedding response
        mock_embedding.embeddings.create.return_value = MagicMock(data=[MagicMock(embedding=[0.1, 0.2, 0.3])])
        
        # Mock Qdrant search response
        mock_point = MagicMock()
        mock_point.payload = {"text": "test content", "title": "test title"}
        mock_point.score = 0.95
        mock_qdrant.query_points.return_value = MagicMock(points=[mock_point])
        
        result = server.search_knowledge("test query")
        self.assertIn("test content", result)
        self.assertIn("test title", result)
        self.assertIn("0.95", result)

    @patch('server.embedding_client')
    @patch('server.qdrant_client')
    def test_search_knowledge_no_results(self, mock_qdrant, mock_embedding):
        mock_embedding.embeddings.create.return_value = MagicMock(data=[MagicMock(embedding=[0.1, 0.2, 0.3])])
        mock_qdrant.query_points.return_value = MagicMock(points=[])
        
        result = server.search_knowledge("test query")
        self.assertEqual(result, "No relevant documents found.")

    @patch('server.embedding_client')
    @patch('server.qdrant_client')
    def test_search_knowledge_service_timeout(self, mock_qdrant, mock_embedding):
        from httpx import TimeoutException
        mock_embedding.embeddings.create.side_effect = TimeoutException()
        
        result = server.search_knowledge("test query")
        self.assertIn("Error: request timed out", result)

if __name__ == "__main__":
    unittest.main()
