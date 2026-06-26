from plugins.vector.base import VectorPlugin


class VertexAIPlugin(VectorPlugin):

    def __init__(self):
        pass

    def store_embedding(self, invoice_id, embedding):
        print(
            f"Storing embedding for invoice {invoice_id} in Vertex AI"
        )

    def search_similar(self, embedding, limit=5):
        print("Searching similar vectors in Vertex AI")
        return []