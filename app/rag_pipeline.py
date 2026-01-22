"""
RAG (Retrieval-Augmented Generation) pipeline for PDF-based information retrieval.
Handles PDF ingestion, chunking, embedding, and retrieval.
"""

import os
import pickle
from typing import List, Optional
from pathlib import Path

# Fix PyTorch device handling BEFORE importing any ML libraries
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["TORCH_DEVICE"] = "cpu"

# Now import streamlit and ML libraries
import streamlit as st
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.documents import Document

from app.config import Config


class RAGPipeline:
    """RAG pipeline for PDF document processing and retrieval."""
    
    def __init__(self):
        """Initialize RAG pipeline with embeddings and vector store."""
        # Fix for PyTorch meta tensor issue with sentence-transformers
        os.environ["TOKENIZERS_PARALLELISM"] = "false"
        
        self.embeddings = HuggingFaceEmbeddings(
            model_name=Config.EMBEDDING_MODEL,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True}
        )
        self.vector_store: Optional[FAISS] = None
        self.vector_store_path = Config.VECTOR_STORE_PATH
        self._ensure_vector_store_dir()
    
    def _ensure_vector_store_dir(self):
        """Create vector store directory if it doesn't exist."""
        os.makedirs(self.vector_store_path, exist_ok=True)
    
    def load_pdf(self, pdf_path: str) -> List[Document]:
        """
        Load and extract text from a PDF file.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            List of Document objects
            
        Raises:
            Exception: If PDF loading fails
        """
        try:
            loader = PyPDFLoader(pdf_path)
            documents = loader.load()
            return documents
        except Exception as e:
            raise Exception(f"Failed to load PDF {pdf_path}: {str(e)}")
    
    def chunk_documents(self, documents: List[Document]) -> List[Document]:
        """
        Split documents into chunks with overlap.
        
        Args:
            documents: List of Document objects
            
        Returns:
            List of chunked Document objects
        """
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=Config.CHUNK_SIZE,
            chunk_overlap=Config.CHUNK_OVERLAP,
            length_function=len,
        )
        chunks = text_splitter.split_documents(documents)
        return chunks
    
    def create_vector_store(self, documents: List[Document], save: bool = True):
        """
        Create FAISS vector store from documents.
        
        Args:
            documents: List of Document objects
            save: Whether to save the vector store to disk
        """
        if not documents:
            raise ValueError("Cannot create vector store from empty documents")
        
        try:
            # Create vector store
            self.vector_store = FAISS.from_documents(documents, self.embeddings)
            
            if save:
                self.save_vector_store()
            
            st.success(f"✅ Processed {len(documents)} document chunks")
        except Exception as e:
            raise Exception(f"Failed to create vector store: {str(e)}")
    
    def add_documents(self, documents: List[Document], save: bool = True):
        """
        Add documents to existing vector store or create new one.
        
        Args:
            documents: List of Document objects
            save: Whether to save the vector store to disk
        """
        if not documents:
            return
        
        try:
            if self.vector_store is None:
                self.create_vector_store(documents, save)
            else:
                # Add to existing vector store
                self.vector_store.add_documents(documents)
                if save:
                    self.save_vector_store()
                st.success(f"✅ Added {len(documents)} document chunks")
        except Exception as e:
            raise Exception(f"Failed to add documents: {str(e)}")
    
    def save_vector_store(self):
        """Save vector store to disk."""
        if self.vector_store is None:
            return
        
        try:
            self.vector_store.save_local(self.vector_store_path)
        except Exception as e:
            st.warning(f"Failed to save vector store: {str(e)}")
    
    def load_vector_store(self) -> bool:
        """
        Load vector store from disk.
        
        Returns:
            True if loaded successfully, False otherwise
        """
        try:
            index_path = os.path.join(self.vector_store_path, "index.faiss")
            if not os.path.exists(index_path):
                return False
            
            self.vector_store = FAISS.load_local(
                self.vector_store_path,
                self.embeddings
            )
            return True
        except Exception as e:
            st.warning(f"Failed to load vector store: {str(e)}")
            return False
    
    def retrieve(self, query: str, k: int = None) -> List[Document]:
        """
        Retrieve relevant documents for a query.
        
        Args:
            query: User query
            k: Number of documents to retrieve (default: Config.TOP_K_RETRIEVAL)
            
        Returns:
            List of relevant Document objects
            
        Raises:
            Exception: If vector store is not initialized
        """
        if self.vector_store is None:
            raise Exception("Vector store not initialized. Please upload PDFs first.")
        
        k = k or Config.TOP_K_RETRIEVAL
        
        try:
            docs = self.vector_store.similarity_search(query, k=k)
            return docs
        except Exception as e:
            raise Exception(f"Failed to retrieve documents: {str(e)}")
    
    def retrieve_with_scores(self, query: str, k: int = None) -> List[tuple[Document, float]]:
        """
        Retrieve relevant documents with similarity scores.
        
        Args:
            query: User query
            k: Number of documents to retrieve
            
        Returns:
            List of tuples (Document, score)
        """
        if self.vector_store is None:
            raise Exception("Vector store not initialized. Please upload PDFs first.")
        
        k = k or Config.TOP_K_RETRIEVAL
        
        try:
            docs_with_scores = self.vector_store.similarity_search_with_score(query, k=k)
            return docs_with_scores
        except Exception as e:
            raise Exception(f"Failed to retrieve documents: {str(e)}")
    
    def is_initialized(self) -> bool:
        """Check if vector store is initialized."""
        return self.vector_store is not None
    
    def process_uploaded_pdf(self, uploaded_file) -> bool:
        """
        Process an uploaded PDF file.
        
        Args:
            uploaded_file: Streamlit uploaded file object
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Save uploaded file temporarily
            temp_path = os.path.join("temp", uploaded_file.name)
            os.makedirs("temp", exist_ok=True)
            
            with open(temp_path, "wb") as f:
                f.write(uploaded_file.getbuffer())
            
            # Load and process PDF
            documents = self.load_pdf(temp_path)
            chunks = self.chunk_documents(documents)
            
            # Add to vector store
            self.add_documents(chunks)
            
            # Clean up temp file
            os.remove(temp_path)
            
            return True
        except Exception as e:
            st.error(f"Failed to process PDF: {str(e)}")
            return False

