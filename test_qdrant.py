from plugins.vector.qdrant_plugin import QdrantPlugin

plugin = QdrantPlugin()

embedding = [0.1] * 768

plugin.store_embedding(
    invoice_id=1,
    embedding=embedding
)

print("Stored Successfully")

results = plugin.search_similar(
    embedding=embedding,
    limit=5
)

print(results)

plugin.client.close()