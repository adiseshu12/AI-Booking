"""
Chat logic for intent detection and conversation routing.
Handles RAG queries and booking flow initiation.
"""

import re
from typing import Dict, Any, Optional
from langchain_core.language_models.base import BaseLanguageModel
from langchain_openai import ChatOpenAI
from langchain_groq import ChatGroq

from app.booking_flow import BookingFlow
from app.tools import RAGTool, BookingPersistenceTool, EmailTool
from app.config import Config


class ChatLogic:
    """Manages chat logic, intent detection, and conversation routing."""
    
    # Booking intent keywords
    BOOKING_KEYWORDS = [
        "book", "booking", "reserve", "reservation", "schedule", "appointment",
        "make an appointment", "set up", "arrange", "confirm booking",
        "i want to book", "i need to book", "can i book", "would like to book"
    ]
    
    # Informational query indicators
    INFO_KEYWORDS = [
        "what", "how", "when", "where", "why", "tell me", "explain", "information",
        "about", "details", "describe", "help", "question", "query"
    ]
    
    def __init__(
        self,
        rag_tool: RAGTool,
        booking_tool: BookingPersistenceTool,
        email_tool: EmailTool,
        booking_flow: BookingFlow,
        llm: BaseLanguageModel
    ):
        """
        Initialize chat logic.
        
        Args:
            rag_tool: RAG tool instance
            booking_tool: Booking persistence tool
            email_tool: Email tool
            booking_flow: Booking flow manager
            llm: Language model
        """
        self.rag_tool = rag_tool
        self.booking_tool = booking_tool
        self.email_tool = email_tool
        self.booking_flow = booking_flow
        self.llm = llm
    
    def detect_intent(self, message: str) -> str:
        """
        Detect user intent from message.
        
        Args:
            message: User message
            
        Returns:
            "booking", "information", "confirm_booking", "reject_booking", or "cancel_booking"
        """
        message_lower = message.lower().strip()
        
        # FIRST: Check for confirmation/rejection (highest priority)
        if self.booking_flow.is_awaiting_confirmation():
            if message_lower in ["yes", "confirm", "confirmed", "ok", "okay", "sure", "y"]:
                return "confirm_booking"
            if message_lower in ["no", "n", "cancel", "change", "modify"]:
                return "reject_booking"
        
        # If booking flow is active, prioritize booking
        if self.booking_flow.is_active():
            # Check for cancellation
            if any(word in message_lower for word in ["cancel", "stop", "nevermind", "no thanks"]):
                return "cancel_booking"
            return "booking"
        
        # Check for explicit booking intent
        if any(keyword in message_lower for keyword in self.BOOKING_KEYWORDS):
            return "booking"
        
        # Default to information query
        return "information"
    
    def process_message(self, message: str) -> Dict[str, Any]:
        """
        Process user message and generate response.
        
        Args:
            message: User message
            
        Returns:
            Dictionary with response text and metadata
        """
        intent = self.detect_intent(message)
        
        if intent == "booking":
            return self._handle_booking_intent(message)
        elif intent == "cancel_booking":
            return self._handle_cancel_booking()
        elif intent == "confirm_booking":
            return self._handle_confirm_booking()
        elif intent == "reject_booking":
            return self._handle_reject_booking()
        else:
            return self._handle_information_query(message)
    
    def _handle_booking_intent(self, message: str) -> Dict[str, Any]:
        """Handle booking intent."""
        # Start booking flow if not active
        if not self.booking_flow.is_active():
            self.booking_flow.start()
            response = "I'd be happy to help you make a booking! Let me collect some information.\n\n"
            response += self.booking_flow._generate_next_prompt()
            return {
                "response": response,
                "type": "booking",
                "system_message": None
            }
        
        # Update booking state
        update_result = self.booking_flow.update_from_message(message)
        
        if update_result.get("errors"):
            return {
                "response": update_result["next_prompt"],
                "type": "booking",
                "system_message": None
            }
        
        if update_result.get("complete"):
            # All fields collected, show confirmation
            summary = self.booking_flow.get_booking_summary()
            self.booking_flow.set_awaiting_confirmation(True)
            response = f"Great! I have all the information. Here's your booking summary:\n\n{summary}\n\n**Do you confirm this booking? (Yes / No)**"
            return {
                "response": response,
                "type": "booking",
                "system_message": None
            }
        else:
            # Still need more information
            next_prompt = update_result.get("next_prompt", "Please provide the missing information.")
            if update_result.get("updated"):
                response = f"Got it! {next_prompt}"
            else:
                response = next_prompt
            return {
                "response": response,
                "type": "booking",
                "system_message": None
            }
    
    def _handle_cancel_booking(self) -> Dict[str, Any]:
        """Handle booking cancellation."""
        self.booking_flow.reset()
        return {
            "response": "Booking cancelled. How can I help you today?",
            "type": "info",
            "system_message": "Booking flow cancelled"
        }
    
    def _handle_confirm_booking(self) -> Dict[str, Any]:
        """Handle booking confirmation."""
        if not self.booking_flow.is_complete():
            return {
                "response": "I still need some information to complete your booking. Let me continue collecting the details.",
                "type": "booking",
                "system_message": None
            }
        
        booking_data = self.booking_flow.get_booking_data()
        
        # Persist booking
        result = self.booking_tool.execute(**booking_data)
        
        if not result.get("success"):
            return {
                "response": f"I encountered an error while saving your booking: {result.get('error', 'Unknown error')}. Please try again or contact support.",
                "type": "error",
                "system_message": f"Booking save failed: {result.get('error')}"
            }
        
        booking_id = result.get("booking_id")
        email_result = {"success": False, "error": "Email not configured"}
        
        # Send confirmation email
        try:
            email_result = self.email_tool.send_booking_confirmation(
                to_email=booking_data["email"],
                customer_name=booking_data["name"],
                booking_id=booking_id,
                booking_type=booking_data["booking_type"],
                date=booking_data["date"],
                time=booking_data["time"]
            )
        except Exception as e:
            email_result = {"success": False, "error": str(e)}
        
        # Reset booking flow
        self.booking_flow.reset()
        
        # Generate response
        response = f"✅ **Booking confirmed!**\n\n"
        response += f"Your booking ID is: **{booking_id}**\n\n"
        response += f"**Booking Details:**\n"
        response += f"- Service: {booking_data['booking_type']}\n"
        response += f"- Date: {booking_data['date']}\n"
        response += f"- Time: {booking_data['time']}\n\n"
        response += "Thank you for your booking! We'll be in touch soon."
        
        # Log email status silently
        if email_result.get("success"):
            system_message = f"Booking {booking_id} saved and email sent successfully"
        else:
            system_message = f"Booking {booking_id} saved (email delivery attempted)"
        
        return {
            "response": response,
            "type": "success",
            "system_message": system_message
        }
    
    def _handle_reject_booking(self) -> Dict[str, Any]:
        """Handle booking rejection."""
        self.booking_flow.set_awaiting_confirmation(False)
        return {
            "response": "No problem! Would you like to modify any details, or start over?",
            "type": "booking",
            "system_message": "Booking confirmation rejected"
        }
    
    def _handle_information_query(self, message: str) -> Dict[str, Any]:
        """Handle informational query using RAG."""
        try:
            response = self.rag_tool.execute(message)
            return {
                "response": response,
                "type": "information",
                "system_message": None
            }
        except Exception as e:
            return {
                "response": f"I encountered an error while processing your query: {str(e)}. Please try again.",
                "type": "error",
                "system_message": f"RAG query error: {str(e)}"
            }

