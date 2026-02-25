"""
Utility functions for similarity calculations.
Provides common similarity metrics used throughout the retrieval system.
"""
import numpy as np
from typing import List, Union


def cosine_similarity(a: Union[List[float], np.ndarray],
                      b: Union[List[float], np.ndarray]) -> float:
    """
    Compute cosine similarity between two vectors.

    Cosine similarity measures the cosine of the angle between two vectors,
    ranging from -1 to 1. For positive vectors typically used in embeddings,
    the value ranges from 0 to 1, where 1 indicates identical direction.

    Args:
        a: First vector (list or numpy array)
        b: Second vector (list or numpy array)

    Returns:
        float: Cosine similarity between 0 and 1 (0 for orthogonal/zero vectors,
              1 for identical direction)

    Example:
        >>> cosine_similarity([1, 2, 3], [1, 2, 3])
        1.0
        >>> cosine_similarity([1, 0, 0], [0, 1, 0])
        0.0
    """
    # Convert inputs to numpy arrays for vectorized operations
    a = np.array(a)
    b = np.array(b)

    # Compute vector norms (magnitudes)
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)

    # Handle zero vectors gracefully to avoid division by zero
    if norm_a == 0 or norm_b == 0:
        return 0.0

    # Compute cosine similarity: dot product / product of norms
    return float(np.dot(a, b) / (norm_a * norm_b))
