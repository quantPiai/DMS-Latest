# plugins/vector/base.py

from abc import ABC, abstractmethod
from sqlalchemy import text

class VectorPlugin(ABC):

    @abstractmethod
    def store_embedding(self, invoice_id, embedding):

        embedding_str = "[" + ",".join(map(str, embedding)) + "]"

        self.db_session.execute(
            text("""
            UPDATE invoices
            SET text_embedding = CAST(:embedding AS vector)
            WHERE id = :invoice_id
            """),
            {
                "embedding": embedding_str,
                "invoice_id": invoice_id
            }
        )

        self.db_session.commit()

    @abstractmethod
    def search_similar(self, embedding, limit=5):
        pass