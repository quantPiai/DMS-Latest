from sqlalchemy import text
from plugins.vector.base import VectorPlugin


class PgVectorPlugin(VectorPlugin):

    def __init__(self, db_session):
        self.db_session = db_session

    def store_embedding(self, invoice_id, embedding):
        pass

    def search_similar(self, embedding,limit=5):
        query_embedding_str = "[" + ",".join(map(str, embedding)) + "]"
            
            # Query similar invoices using pgvector
        

        sql_query = text("""
            SELECT
                id,
                invoice_number,
                vendor_name,
                invoice_date,
                total_amount,
                currency,
                extracted_text,
                1 - (text_embedding <=> CAST(:embedding AS vector)) AS similarity
            FROM invoices
            WHERE text_embedding IS NOT NULL
            ORDER BY text_embedding <=> CAST(:embedding AS vector)
            LIMIT :top_k
            """)

        results = self.db_session.execute(
            sql_query,
            {
                "embedding": query_embedding_str,
                "top_k": limit
            }
        ).fetchall()
        
            
        return [dict(row._mapping) for row in results]