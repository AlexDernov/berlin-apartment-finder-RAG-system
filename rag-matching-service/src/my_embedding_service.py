from typing import List
from sentence_transformers import SentenceTransformer


class EmbeddingService:
    """
    Service responsible for generating vector embeddings
    for apartment chunks and user queries.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """
        Initialize the embedding model.

        Args:
            model_name: SentenceTransformer model name
        """
        self.model = SentenceTransformer(model_name)

    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding for a single text input.

        Args:
            text: Input string

        Returns:
            Vector embedding as a list of floats
        """
        return self.model.encode(text).tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for a batch of texts.

        Args:
            texts: List of input strings

        Returns:
            List of vector embeddings
        """
        return self.model.encode(texts).tolist()


if __name__ == "__main__":
    service = EmbeddingService()
    emb = service.embed_text("Cozy 2 bedroom apartment with balcony")
    print(len(emb))  # 384
# Print first 5 dimensions
