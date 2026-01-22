"""
Main Streamlit application entry point for AI Booking Assistant.
Handles UI, chat interface, PDF upload, and routing to admin dashboard.
"""

import sys
import os

# Fix PyTorch meta tensor issue BEFORE any ML imports
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["TORCH_DEVICE"] = "cpu"

import streamlit as st

# Add project root to path for imports
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from langchain_openai import ChatOpenAI
from langchain_groq import ChatGroq
from langchain_community.llms import HuggingFaceEndpoint
from langchain_community.chat_models import ChatHuggingFace

from app.config import Config
from app.rag_pipeline import RAGPipeline
from app.booking_flow import BookingFlow
from app.chat_logic import ChatLogic
from app.tools import RAGTool, BookingPersistenceTool, EmailTool
from app.admin_dashboard import render_admin_dashboard
from db.database import Database


# Page configuration
st.set_page_config(
    page_title="AI Booking Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []

if "rag_pipeline" not in st.session_state:
    st.session_state.rag_pipeline = None

if "llm" not in st.session_state:
    st.session_state.llm = None

if "database" not in st.session_state:
    st.session_state.database = None

if "initialized" not in st.session_state:
    st.session_state.initialized = False


def initialize_app():
    """Initialize application components."""
    if st.session_state.initialized:
        return
    
    try:
        # Load configuration
        Config.load_from_streamlit_secrets()
        Config.load_from_env()
        
        # Validate configuration
        is_valid, message = Config.validate()
        if not is_valid:
            st.error(f"Configuration Error: {message}")
            st.stop()
        elif "missing" in message.lower():
            st.warning(message)
        
        # Initialize database
        st.session_state.database = Database(db_path=Config.DB_PATH)
        
        # Initialize LLM
        api_key = Config.get_llm_api_key()
        if Config.LLM_PROVIDER == "groq":
            st.session_state.llm = ChatGroq(
                groq_api_key=api_key,
                model_name=Config.GROQ_MODEL,
                temperature=Config.TEMPERATURE
            )
        elif Config.LLM_PROVIDER == "openai":
            st.session_state.llm = ChatOpenAI(
                openai_api_key=api_key,
                model_name=Config.OPENAI_MODEL,
                temperature=Config.TEMPERATURE
            )
        elif Config.LLM_PROVIDER == "huggingface":
            # Use Hugging Face Inference API
            endpoint_url = f"https://api-inference.huggingface.co/models/{Config.HUGGINGFACE_MODEL}"
            huggingface_llm = HuggingFaceEndpoint(
                endpoint_url=endpoint_url,
                huggingface_api_key=api_key,
                task="text-generation",
                temperature=Config.TEMPERATURE,
                max_new_tokens=512
            )
            st.session_state.llm = ChatHuggingFace(llm=huggingface_llm)
        else:
            st.error(f"Unsupported LLM provider: {Config.LLM_PROVIDER}")
            st.stop()
        
        # Initialize RAG pipeline
        st.session_state.rag_pipeline = RAGPipeline()
        st.session_state.rag_pipeline.load_vector_store()
        
        st.session_state.initialized = True
        
    except Exception as e:
        st.error(f"Failed to initialize application: {str(e)}")
        st.exception(e)
        st.stop()


def main():
    """Main application function."""
    # Sidebar for navigation and PDF upload
    with st.sidebar:
        st.title("🤖 AI Booking Assistant")
        st.markdown("---")
        
        # Navigation
        page = st.radio(
            "Navigation",
            ["Chat", "Admin Dashboard"],
            key="navigation"
        )
        
        st.markdown("---")
        
        # PDF Upload Section
        st.subheader("📄 Upload PDFs")
        st.markdown("Upload PDF documents to enable informational queries.")
        
        uploaded_files = st.file_uploader(
            "Choose PDF files",
            type=["pdf"],
            accept_multiple_files=True,
            key="pdf_uploader"
        )
        
        if uploaded_files:
            if st.button("Process PDFs", key="process_pdfs"):
                # Ensure app is initialized before processing
                if not st.session_state.initialized:
                    initialize_app()
                
                with st.spinner("Processing PDFs..."):
                    pipeline = st.session_state.rag_pipeline
                    
                    if pipeline is None:
                        st.error("Failed to initialize RAG pipeline. Please check your configuration.")
                        st.stop()
                    
                    success_count = 0
                    
                    for uploaded_file in uploaded_files:
                        if pipeline.process_uploaded_pdf(uploaded_file):
                            success_count += 1
                    
                    if success_count > 0:
                        st.success(f"✅ Processed {success_count} PDF file(s)")
                        st.rerun()
        
        # Vector store status
        st.markdown("---")
        st.subheader("📊 Status")
        if st.session_state.rag_pipeline and st.session_state.rag_pipeline.is_initialized():
            st.success("✅ PDFs loaded")
        else:
            st.info("ℹ️ No PDFs loaded yet")
        
        # Clear chat button
        st.markdown("---")
        if st.button("🗑️ Clear Chat", key="clear_chat"):
            st.session_state.messages = []
            st.rerun()
    
    # Main content area
    if page == "Chat":
        render_chat_page()
    elif page == "Admin Dashboard":
        # Initialize app if not already initialized
        if not st.session_state.initialized:
            initialize_app()
        render_admin_dashboard(st.session_state.database)


def render_chat_page():
    """Render the main chat interface."""
    st.title("💬 AI Booking Assistant")
    st.markdown("Ask me questions about uploaded documents or make a booking!")
    st.markdown("---")
    
    # Initialize components
    if not st.session_state.initialized:
        initialize_app()
    
    # Get components
    rag_pipeline = st.session_state.rag_pipeline
    llm = st.session_state.llm
    database = st.session_state.database
    
    # Initialize tools and flow
    booking_flow = BookingFlow()
    rag_tool = RAGTool(rag_pipeline, llm)
    booking_tool = BookingPersistenceTool(database)
    email_tool = EmailTool()
    chat_logic = ChatLogic(rag_tool, booking_tool, email_tool, booking_flow, llm)
    
    # Display chat messages
    for message in st.session_state.messages[-25:]:  # Keep last 25 messages
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            
            # Show system messages
            if message.get("system_message"):
                with st.expander("ℹ️ System Message"):
                    st.info(message["system_message"])
    
    # Chat input
    if prompt := st.chat_input("Type your message here..."):
        # Add user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        # Display user message
        with st.chat_message("user"):
            st.markdown(prompt)
        
        # Process message and get response
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    result = chat_logic.process_message(prompt)
                    response = result.get("response", "I'm sorry, I couldn't process that request.")
                    system_message = result.get("system_message")
                    
                    st.markdown(response)
                    
                    # Show system message if present
                    if system_message:
                        with st.expander("ℹ️ System Message"):
                            st.info(system_message)
                    
                    # Add assistant message to history
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": response,
                        "system_message": system_message
                    })
                
                except Exception as e:
                    error_msg = f"I encountered an error: {str(e)}. Please try again."
                    st.error(error_msg)
                    st.session_state.messages.append({
                        "role": "assistant",
                        "content": error_msg,
                        "system_message": f"Error: {str(e)}"
                    })


if __name__ == "__main__":
    main()

