"""
Configuration management for the AI Booking Assistant.
Handles LLM, database, and email configurations.
"""

import os
from typing import Optional, Tuple
import streamlit as st


class Config:
    """Configuration class for managing app settings."""
    
    # LLM Configuration
    LLM_PROVIDER: str = "groq"  # "groq", "openai", or "huggingface"
    GROQ_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    HUGGINGFACE_API_KEY: Optional[str] = None
    GROQ_MODEL: str = "llama-3.1-8b-instant"  # Supported models: "llama-3.1-8b-instant", "mixtral-8x7b-32768"
    OPENAI_MODEL: str = "gpt-4o-mini"
    HUGGINGFACE_MODEL: str = "openai/gpt-oss-20b"  # Hugging Face model ID
    TEMPERATURE: float = 0.7
    
    # Embedding Configuration
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    
    # Vector Store Configuration
    VECTOR_STORE_TYPE: str = "faiss"  # "faiss" or "chroma"
    VECTOR_STORE_PATH: str = "vector_store"
    
    # Database Configuration
    DB_PATH: str = "bookings.db"
    
    # Email Configuration
    SMTP_SERVER: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_EMAIL: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    
    # RAG Configuration
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    TOP_K_RETRIEVAL: int = 3
    
    @classmethod
    def load_from_streamlit_secrets(cls):
        """Load configuration from Streamlit secrets."""
        try:
            # LLM Configuration
            if "llm" in st.secrets:
                cls.LLM_PROVIDER = st.secrets.get("llm", {}).get("provider", "groq")
                cls.GROQ_API_KEY = st.secrets.get("llm", {}).get("groq_api_key")
                cls.OPENAI_API_KEY = st.secrets.get("llm", {}).get("openai_api_key")
                cls.HUGGINGFACE_API_KEY = st.secrets.get("llm", {}).get("huggingface_api_key")
                cls.GROQ_MODEL = st.secrets.get("llm", {}).get("groq_model", cls.GROQ_MODEL)
                cls.OPENAI_MODEL = st.secrets.get("llm", {}).get("openai_model", cls.OPENAI_MODEL)
                cls.HUGGINGFACE_MODEL = st.secrets.get("llm", {}).get("huggingface_model", cls.HUGGINGFACE_MODEL)
                cls.TEMPERATURE = st.secrets.get("llm", {}).get("temperature", 0.7)
            
            # Email Configuration
            if "email" in st.secrets:
                cls.SMTP_EMAIL = st.secrets.get("email", {}).get("smtp_email")
                cls.SMTP_PASSWORD = st.secrets.get("email", {}).get("smtp_password")
                cls.SMTP_SERVER = st.secrets.get("email", {}).get("smtp_server", cls.SMTP_SERVER)
                cls.SMTP_PORT = st.secrets.get("email", {}).get("smtp_port", cls.SMTP_PORT)
            
            # Database Configuration
            if "database" in st.secrets:
                cls.DB_PATH = st.secrets.get("database", {}).get("path", cls.DB_PATH)
            
            # Vector Store Configuration
            if "vector_store" in st.secrets:
                cls.VECTOR_STORE_TYPE = st.secrets.get("vector_store", {}).get("type", cls.VECTOR_STORE_TYPE)
                cls.VECTOR_STORE_PATH = st.secrets.get("vector_store", {}).get("path", cls.VECTOR_STORE_PATH)
            
        except Exception as e:
            st.warning(f"Error loading secrets: {str(e)}. Using defaults.")
    
    @classmethod
    def load_from_env(cls):
        """Load configuration from environment variables."""
        cls.GROQ_API_KEY = os.getenv("GROQ_API_KEY", cls.GROQ_API_KEY)
        cls.OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", cls.OPENAI_API_KEY)
        cls.HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY", cls.HUGGINGFACE_API_KEY)
        cls.SMTP_EMAIL = os.getenv("SMTP_EMAIL", cls.SMTP_EMAIL)
        cls.SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", cls.SMTP_PASSWORD)
        cls.DB_PATH = os.getenv("DB_PATH", cls.DB_PATH)
    
    @classmethod
    def get_llm_api_key(cls) -> Optional[str]:
        """Get the appropriate LLM API key based on provider."""
        if cls.LLM_PROVIDER == "groq":
            return cls.GROQ_API_KEY
        elif cls.LLM_PROVIDER == "openai":
            return cls.OPENAI_API_KEY
        elif cls.LLM_PROVIDER == "huggingface":
            return cls.HUGGINGFACE_API_KEY
        return None
    
    @classmethod
    def validate(cls) -> Tuple[bool, str]:
        """
        Validate configuration.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check LLM configuration
        api_key = cls.get_llm_api_key()
        # Hugging Face API key is optional for public models
        if not api_key and cls.LLM_PROVIDER != "huggingface":
            return False, f"Missing {cls.LLM_PROVIDER.upper()} API key"
        
        # Check email configuration (optional but recommended)
        if not cls.SMTP_EMAIL or not cls.SMTP_PASSWORD:
            return True, "Email configuration missing (bookings will work but emails won't be sent)"
        
        return True, "Configuration valid"

