from typing import List
from sentence_transformers import SentenceTransformer


class EmbeddingService:
    """
    Service responsible for generating dense vector embeddings
    for apartment descriptions and user queries.

    These embeddings are used for semantic similarity search
    and feature matching in the retrieval pipeline.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """
        Initialize the sentence embedding model.

        Args:
            model_name: Name of the SentenceTransformer model to load.
                        Defaults to a lightweight, high-quality model
                        producing 384-dimensional embeddings.
        """
        self.model = SentenceTransformer(model_name)

    def embed_text(self, text: str) -> List[float]:
        """
        Generate a vector embedding for a single text input.

        This method is typically used for embedding user queries
        at retrieval time.

        Args:
            text: Input text to be embedded.

        Returns:
            A 384-dimensional vector embedding represented
            as a list of floats.
        """
        return self.model.encode(text).tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Generate vector embeddings for a batch of texts.

        This method is optimized for offline or batch processing,
        such as embedding apartment descriptions before indexing
        them into Elasticsearch.

        Args:
            texts: List of input strings to embed.

        Returns:
            A list of vector embeddings, one per input text.
        """
        return self.model.encode(texts).tolist()


if __name__ == "__main__":
    # Example usage for quick validation and debugging.
    service = EmbeddingService()

    # Generate an embedding for a sample apartment description.
    emb = service.embed_text("Cozy 2 bedroom apartment with balcony")

    # Verify embedding dimensionality (expected: 384).
    print(len(emb))

    # Print the first few dimensions for inspection.
    print(emb[:5])
