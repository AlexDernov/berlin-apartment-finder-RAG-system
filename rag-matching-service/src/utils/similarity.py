"""
Utility functions for similarity calculations.
"""
import numpy as np
from typing import List, Union


def cosine_similarity(a: Union[List[float], np.ndarray],
                      b: Union[List[float], np.ndarray]) -> float:
    """
    Compute cosine similarity between two vectors.

    Args:
        a: First vector
        b: Second vector

    Returns:
        float: Cosine similarity between 0 and 1
    """
    a = np.array(a)
    b = np.array(b)

    # Handle zero vectors gracefully
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return float(np.dot(a, b) / (norm_a * norm_b))
