from core.rag_pipeline import InvoiceEmbeddings

emb = InvoiceEmbeddings()

vector = emb.embed_text("test invoice")

print("Embedding length:", len(vector))