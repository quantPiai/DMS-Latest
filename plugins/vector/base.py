# plugins/vector/base.py

from abc import ABC, abstractmethod

class VectorPlugin(ABC):

    @abstractmethod
    def store_embedding(self, invoice_id, embedding):
        pass

    @abstractmethod
    def search_similar(self, embedding, limit=5):
        pass