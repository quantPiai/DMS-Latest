"""
RAG (Retrieval-Augmented Generation) pipeline using LangChain and Ollama
"""

import logging
from typing import List, Dict, Any, Optional
from langchain.embeddings.base import Embeddings
from langchain_community.embeddings import OllamaEmbeddings
from langchain_community.llms import Ollama
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document
import numpy as np
from config.settings import get_settings


logger = logging.getLogger(__name__)
settings = get_settings()


class InvoiceEmbeddings:
    """Generate embeddings for invoice data using Ollama"""

    def __init__(self,plugin_manager):
        self.plugin_manager =plugin_manager

    def embed_text(self, text: str) -> List[float]:
        try:
            plugin = self.plugin_manager.get_vector("ollama")
            embedding = plugin.generate_embedding(text)
            return embedding
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            raise
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        try:
            plugin = self.plugin_manager.get_vector("ollama")

            embeddings = [
                plugin.generate_embedding(text)
                for text in texts
            ]

            return embeddings

        except Exception as e:
            logger.error(f"Error generating document embeddings: {e}")
            raise


class InvoiceRAG:
    """Retrieval-Augmented Generation for invoice search"""


    def __init__(self, plugin_manager):
        self.plugin_manager = plugin_manager
        self.embeddings = InvoiceEmbeddings(plugin_manager)
        self.llm = Ollama(
            base_url=settings.OLLAMA_BASE_URL,
            model=settings.OLLAMA_MODEL,
            temperature=settings.TEMPERATURE,
        )
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
        )
    
    def prepare_invoice_for_embedding(self, invoice_data: Dict[str, Any]) -> str:
        """Prepare invoice data for embedding"""
        text_parts = []
        
        # Add key fields
        if invoice_data.get("invoice_number"):
            text_parts.append(f"Invoice Number: {invoice_data['invoice_number']}")
        
        if invoice_data.get("vendor_name"):
            text_parts.append(f"Vendor: {invoice_data['vendor_name']}")
        
        if invoice_data.get("invoice_date"):
            text_parts.append(f"Date: {invoice_data['invoice_date']}")
        
        if invoice_data.get("total_amount"):
            text_parts.append(f"Total: {invoice_data['total_amount']} {invoice_data.get('currency', 'USD')}")
        
        if invoice_data.get("extracted_text"):
            text_parts.append(invoice_data["extracted_text"])
        
        return "\n".join(text_parts)
    
    def generate_invoice_embedding(self, invoice_data: Dict[str, Any]) -> List[float]:
        """Generate embedding for invoice"""
        try:
            prepared_text = self.prepare_invoice_for_embedding(invoice_data)
            embedding = self.embeddings.embed_text(prepared_text)
            return embedding
        except Exception as e:
            logger.error(f"Error generating invoice embedding: {e}")
            raise
    
    def search_similar_invoices(
        self,
        query: str,
        vector_plugin,
        top_k: int = None,
        threshold: float = None
    ):
        try:
            if top_k is None:
                top_k=settings.TOP_K_RESULTS
            # Generate embedding for the search query
            query_embedding = self.embeddings.embed_text(query)

            # Ask the plugin to perform the search
            results = vector_plugin.search_similar(
                embedding=query_embedding,
                limit=top_k
            )

            return results

        except Exception as e:
            logger.error(f"Error searching similar invoices: {e}")
            return []



    def answer_question_about_invoices(
        self,
        question: str,
        context: List[Dict[str, Any]]
    ) -> str:
        """Answer question using RAG with Ollama"""
        try:
            # Build context from retrieved documents
            context_text = "\n\n".join([
                f"Invoice {c.get('invoice_number')}: Vendor: {c.get('vendor_name')}, "
                f"Amount: {c.get('total_amount')} {c.get('currency')}, "
                f"Date: {c.get('invoice_date')}\n"
                f"Details: {c.get('extracted_text', '')[:500]}..."
                for c in context[:3]  # Use top 3 results
            ])
            
            # Create prompt
            prompt = f"""Based on the following invoice data, answer the question.

Invoice Context:
{context_text}

Question: {question}

Answer:"""
            
            # Generate answer
            response = self.llm(prompt)
            return response
        
        except Exception as e:
            logger.error(f"Error generating answer: {e}")
            return "Unable to generate answer at this time."
    
    def extract_entities(self, text: str) -> Dict[str, Any]:
        """Extract entities from text using LLM"""
        try:
            prompt = f"""Extract the following entities from the text if present:
- Invoice number
- Vendor name
- Date
- Amount
- Description

Text:
{text}

Provide response as JSON."""
            
            response = self.llm(prompt)
            return response
        
        except Exception as e:
            logger.error(f"Error extracting entities: {e}")
            return {}
