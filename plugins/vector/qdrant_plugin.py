# plugins/vector/qdrant_plugin.py

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from plugins.vector.base import VectorPlugin


class QdrantPlugin(VectorPlugin):

    def __init__(self):
        self.client = QdrantClient(path="./qdrant_data")

        collections = self.client.get_collections().collections
        names = [c.name for c in collections]

        if "invoices" not in names:
            self.client.create_collection(
                collection_name="invoices",
                vectors_config=VectorParams(
                    size=768,
                    distance=Distance.COSINE
                )
            )

    def store_embedding(self, invoice_id, embedding):

        self.client.upsert(
            collection_name="invoices",
            points=[
                PointStruct(
                    id=invoice_id,
                    vector=embedding,
                    payload={}
                )
            ]
        )

    def search_similar(self, embedding, limit=5):

        results = self.client.query_points(
            collection_name="invoices",
            query=embedding,
            limit=limit
        )
        return results
    def close(self):
        self.client.close()