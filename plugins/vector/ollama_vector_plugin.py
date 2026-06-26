from langchain_community.embeddings import OllamaEmbeddings
from plugins.vector.base import VectorPlugin


class OllamaVectorPlugin(VectorPlugin):

    def __init__(self, base_url, model):
        self.embeddings = OllamaEmbeddings(
            base_url=base_url,
            model=model
        )

    def generate_embedding(self, text):
        return self.embeddings.embed_query(text)

    def store_embedding(self, invoice_id, embedding):
        pass

    def search_similar(self, embedding, limit=5):
        return []