"""
Tool implementations for RAG, Booking, and Email operations.
These tools are used by the chat logic for routing and execution.
"""

import re
from typing import Dict, Any, Optional
import streamlit as st
from langchain_core.language_models.base import BaseLanguageModel
from langchain_openai import ChatOpenAI
from langchain_groq import ChatGroq

from app.config import Config
from app.rag_pipeline import RAGPipeline
from db.database import Database


class RAGTool:
    """Tool for retrieving information from PDF documents using RAG."""
    
    def __init__(self, rag_pipeline: RAGPipeline, llm: BaseLanguageModel):
        """
        Initialize RAG tool.
        
        Args:
            rag_pipeline: Initialized RAG pipeline
            llm: Language model for generating responses
        """
        self.rag_pipeline = rag_pipeline
        self.llm = llm
    
    def execute(self, query: str) -> str:
        """
        Execute RAG query and return contextual answer.
        
        Args:
            query: User query
            
        Returns:
            Contextual answer based on retrieved documents
        """
        try:
            # Check if vector store is initialized
            if not self.rag_pipeline.is_initialized():
                return "I don't have any documents loaded yet. Please upload PDF files first to answer your questions."
            
            # Retrieve relevant documents
            retrieved_docs = self.rag_pipeline.retrieve(query)
            
            if not retrieved_docs:
                return "I couldn't find relevant information in the uploaded documents. Please try rephrasing your question."
            
            # Build context from retrieved documents
            context = "\n\n".join([doc.page_content for doc in retrieved_docs])
            
            # Generate response using LLM with context
            prompt = f"""Based on the following context from uploaded documents, answer the user's question.
If the answer is not in the context, say so clearly.

Context:
{context}

Question: {query}

Answer:"""
            
            if isinstance(self.llm, (ChatOpenAI, ChatGroq)):
                response = self.llm.invoke(prompt)
                if hasattr(response, 'content'):
                    return response.content
                return str(response)
            else:
                return self.llm(prompt)
        
        except Exception as e:
            return f"I encountered an error while retrieving information: {str(e)}. Please try again."


class BookingPersistenceTool:
    """Tool for persisting bookings to the database."""
    
    def __init__(self, database: Database):
        """
        Initialize booking persistence tool.
        
        Args:
            database: Database instance
        """
        self.database = database
    
    def execute(
        self,
        name: str,
        email: str,
        phone: str,
        booking_type: str,
        date: str,
        time: str
    ) -> Dict[str, Any]:
        """
        Persist booking to database.
        
        Args:
            name: Customer name
            email: Customer email
            phone: Customer phone number
            booking_type: Type of booking/service
            date: Booking date (YYYY-MM-DD)
            time: Booking time (HH:MM)
            
        Returns:
            Dictionary with booking_id and status
        """
        try:
            # Validate inputs
            if not all([name, email, phone, booking_type, date, time]):
                return {
                    "success": False,
                    "error": "Missing required booking fields"
                }
            
            # Validate email format
            if not self._validate_email(email):
                return {
                    "success": False,
                    "error": "Invalid email format"
                }
            
            # Validate date format
            if not self._validate_date(date):
                return {
                    "success": False,
                    "error": "Invalid date format. Use YYYY-MM-DD"
                }
            
            # Validate time format
            if not self._validate_time(time):
                return {
                    "success": False,
                    "error": "Invalid time format. Use HH:MM"
                }
            
            # Create or get customer
            customer_id = self.database.create_customer(name, email, phone)
            
            # Create booking
            booking_id = self.database.create_booking(
                customer_id=customer_id,
                booking_type=booking_type,
                date=date,
                time=time,
                status="confirmed"
            )
            
            return {
                "success": True,
                "booking_id": booking_id,
                "customer_id": customer_id
            }
        
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def _validate_email(self, email: str) -> bool:
        """Validate email format."""
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))
    
    def _validate_date(self, date: str) -> bool:
        """Validate date format (YYYY-MM-DD)."""
        pattern = r'^\d{4}-\d{2}-\d{2}$'
        if not re.match(pattern, date):
            return False
        
        # Basic validation for valid date
        try:
            from datetime import datetime
            datetime.strptime(date, "%Y-%m-%d")
            return True
        except ValueError:
            return False
    
    def _validate_time(self, time: str) -> bool:
        """Validate time format (HH:MM)."""
        pattern = r'^\d{2}:\d{2}$'
        if not re.match(pattern, time):
            return False
        
        # Validate hour and minute ranges
        try:
            hour, minute = map(int, time.split(':'))
            return 0 <= hour <= 23 and 0 <= minute <= 59
        except ValueError:
            return False


class EmailTool:
    """Tool for sending confirmation emails."""
    
    def __init__(self):
        """Initialize email tool."""
        self.smtp_server = Config.SMTP_SERVER
        self.smtp_port = Config.SMTP_PORT
        self.smtp_email = Config.SMTP_EMAIL
        self.smtp_password = Config.SMTP_PASSWORD
    
    def execute(
        self,
        to_email: str,
        subject: str,
        body: str
    ) -> Dict[str, Any]:
        """
        Send email.
        
        Args:
            to_email: Recipient email address
            subject: Email subject
            body: Email body
            
        Returns:
            Dictionary with success status and message
        """
        if not self.smtp_email or not self.smtp_password:
            return {
                "success": False,
                "error": "Email configuration not set up"
            }
        
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            
            # Create message
            msg = MIMEMultipart()
            msg['From'] = self.smtp_email
            msg['To'] = to_email
            msg['Subject'] = subject
            msg.attach(MIMEText(body, 'plain'))
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.smtp_email, self.smtp_password)
                server.send_message(msg)
            
            return {
                "success": True,
                "message": "Email sent successfully"
            }
        
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def send_booking_confirmation(
        self,
        to_email: str,
        customer_name: str,
        booking_id: int,
        booking_type: str,
        date: str,
        time: str
    ) -> Dict[str, Any]:
        """
        Send booking confirmation email.
        
        Args:
            to_email: Customer email
            customer_name: Customer name
            booking_id: Booking ID
            booking_type: Type of booking
            date: Booking date
            time: Booking time
            
        Returns:
            Dictionary with success status
        """
        subject = f"Booking Confirmation - ID #{booking_id}"
        body = f"""Dear {customer_name},

Thank you for your booking! Here are your confirmation details:

Booking ID: {booking_id}
Service: {booking_type}
Date: {date}
Time: {time}

We look forward to serving you. If you have any questions, please don't hesitate to contact us.

Best regards,
Booking System Team"""
        
        return self.execute(
            to_email=to_email,
            subject=subject,
            body=body
        )

