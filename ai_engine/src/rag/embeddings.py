from abc import ABC, abstractmethod
import math
import re
from typing import List
import numpy as np


class BaseEmbeddingEngine(ABC):

    @abstractmethod
    def embed_text(self, text: str) -> np.ndarray:
        pass

    @abstractmethod
    def embed_batch(self, texts: List[str]) -> np.ndarray:
        pass


class LocalDenseEmbedder(BaseEmbeddingEngine):

    def __init__(self, dimension: int = 384):
        self.dimension = dimension

    def _tokenize(self, text: str) -> List[str]:
        cleaned = re.sub(r"[^\w\s\-]", " ", text.lower())
        tokens = [t.strip() for t in cleaned.split() if len(t.strip()) > 1]

        char_ngrams = []
        for t in tokens:
            if len(t) >= 3:
                for i in range(len(t) - 2):
                    char_ngrams.append(t[i : i + 3])

        return tokens + char_ngrams

    def embed_text(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dimension, dtype=np.float32)
        tokens = self._tokenize(text)
        if not tokens:
            return vector

        for token in tokens:
            idx = abs(hash(token)) % self.dimension
            vector[idx] += 1.0

        vector = np.log1p(vector)

        norm = np.linalg.norm(vector)
        if norm > 0:
            vector /= norm

        return vector

    def embed_batch(self, texts: List[str]) -> np.ndarray:
        return np.vstack([self.embed_text(t) for t in texts])
