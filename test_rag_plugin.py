# test_rag_plugin.py

from core.rag_pipeline import InvoiceEmbeddings

emb = InvoiceEmbeddings()

vector = emb.embed_text("repair invoice")

print("Length:", len(vector))