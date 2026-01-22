"""
Booking flow management for multi-turn conversation.
Handles slot filling, validation, and confirmation.
"""

import re
from typing import Dict, Optional, Any
from datetime import datetime

import streamlit as st


class BookingFlow:
    """Manages the conversational booking flow."""
    
    REQUIRED_FIELDS = {
        "name": "customer name",
        "email": "email address",
        "phone": "phone number",
        "booking_type": "booking or service type",
        "date": "preferred date (YYYY-MM-DD)",
        "time": "preferred time (HH:MM)"
    }
    
    def __init__(self):
        """Initialize booking flow state."""
        if "booking_state" not in st.session_state:
            st.session_state.booking_state = {
                "active": False,
                "name": None,
                "email": None,
                "phone": None,
                "booking_type": None,
                "date": None,
                "time": None,
                "awaiting_confirmation": False
            }
    
    def is_active(self) -> bool:
        """Check if booking flow is active."""
        return st.session_state.booking_state.get("active", False)
    
    def start(self):
        """Start the booking flow."""
        st.session_state.booking_state = {
            "active": True,
            "name": None,
            "email": None,
            "phone": None,
            "booking_type": None,
            "date": None,
            "time": None,
            "awaiting_confirmation": False
        }
    
    def reset(self):
        """Reset booking flow."""
        st.session_state.booking_state = {
            "active": False,
            "name": None,
            "email": None,
            "phone": None,
            "booking_type": None,
            "date": None,
            "time": None,
            "awaiting_confirmation": False
        }
    
    def get_missing_fields(self) -> list[str]:
        """Get list of missing required fields."""
        missing = []
        state = st.session_state.booking_state
        
        for field, _ in self.REQUIRED_FIELDS.items():
            if not state.get(field):
                missing.append(field)
        
        return missing
    
    def is_complete(self) -> bool:
        """Check if all required fields are collected."""
        return len(self.get_missing_fields()) == 0
    
    def extract_field_from_message(self, message: str, field: str) -> Optional[str]:
        """
        Extract field value from user message using pattern matching.
        
        Args:
            message: User message
            field: Field name to extract
            
        Returns:
            Extracted value or None
        """
        message_lower = message.lower()
        
        if field == "email":
            # Extract email pattern
            email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
            match = re.search(email_pattern, message)
            if match:
                return match.group(0)
        
        elif field == "phone":
            # Extract phone pattern (various formats)
            phone_patterns = [
                r'\b\d{10}\b',  # 10 digits
                r'\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b',  # formatted
                r'\+?\d{1,3}[-.\s]?\d{3,4}[-.\s]?\d{3,4}[-.\s]?\d{4}',  # international
            ]
            for pattern in phone_patterns:
                match = re.search(pattern, message)
                if match:
                    return re.sub(r'[-.\s]', '', match.group(0))
        
        elif field == "date":
            # Extract date pattern (YYYY-MM-DD or variations)
            date_patterns = [
                r'\b\d{4}-\d{2}-\d{2}\b',  # YYYY-MM-DD
                r'\b\d{1,2}/\d{1,2}/\d{4}\b',  # MM/DD/YYYY
                r'\b\d{1,2}-\d{1,2}-\d{4}\b',  # MM-DD-YYYY
            ]
            for pattern in date_patterns:
                match = re.search(pattern, message)
                if match:
                    date_str = match.group(0)
                    # Try to normalize to YYYY-MM-DD
                    try:
                        if '/' in date_str or '-' in date_str:
                            parts = re.split(r'[/-]', date_str)
                            if len(parts) == 3:
                                # Assume MM/DD/YYYY or MM-DD-YYYY
                                if len(parts[2]) == 4:
                                    return f"{parts[2]}-{parts[0].zfill(2)}-{parts[1].zfill(2)}"
                                # Assume YYYY-MM-DD
                                elif len(parts[0]) == 4:
                                    return date_str
                    except:
                        pass
                    return date_str
        
        elif field == "time":
            # Extract time pattern (HH:MM or variations)
            time_patterns = [
                r'\b\d{1,2}:\d{2}\s?(AM|PM|am|pm)\b',  # 12-hour format
                r'\b\d{2}:\d{2}\b',  # 24-hour format
                r'\b\d{1,2}\s?(AM|PM|am|pm)\b',  # Hour only with AM/PM
            ]
            for pattern in time_patterns:
                match = re.search(pattern, message)
                if match:
                    time_str = match.group(0)
                    # Normalize to HH:MM 24-hour format
                    try:
                        if 'AM' in time_str.upper() or 'PM' in time_str.upper():
                            # Convert 12-hour to 24-hour
                            time_part = re.search(r'\d{1,2}', time_str).group(0)
                            hour = int(time_part)
                            if 'PM' in time_str.upper() and hour != 12:
                                hour += 12
                            elif 'AM' in time_str.upper() and hour == 12:
                                hour = 0
                            minute_part = re.search(r':(\d{2})', time_str)
                            minute = int(minute_part.group(1)) if minute_part else 0
                            return f"{hour:02d}:{minute:02d}"
                        else:
                            # Already in 24-hour format
                            if ':' in time_str:
                                return time_str
                            else:
                                # Hour only, assume :00
                                return f"{int(time_str):02d}:00"
                    except:
                        pass
                    return time_str
        
        elif field == "name":
            # Try to extract name (first few words, excluding common prefixes)
            words = message.split()
            # Remove common prefixes
            prefixes = ['my', 'name', 'is', 'i', 'am', 'call', 'me']
            filtered_words = [w for w in words if w.lower() not in prefixes]
            if filtered_words:
                # Take first 2-3 words as name
                return ' '.join(filtered_words[:3])
        
        elif field == "booking_type":
            # Common booking types
            booking_keywords = {
                "appointment": ["appointment", "consultation", "meeting"],
                "service": ["service", "repair", "maintenance"],
                "reservation": ["reservation", "booking", "reserve"],
                "session": ["session", "class", "workshop"],
            }
            message_lower = message.lower()
            for booking_type, keywords in booking_keywords.items():
                if any(kw in message_lower for kw in keywords):
                    return booking_type
            # If no match, return first few words
            words = message.split()
            return ' '.join(words[:3]) if words else None
        
        return None
    
    def update_from_message(self, message: str) -> Dict[str, Any]:
        """
        Update booking state from user message.
        
        Args:
            message: User message
            
        Returns:
            Dictionary with update status and next prompt
        """
        state = st.session_state.booking_state
        updated_fields = []
        
        # Try to extract all fields from message
        for field in self.REQUIRED_FIELDS.keys():
            if not state.get(field):
                value = self.extract_field_from_message(message, field)
                if value:
                    state[field] = value
                    updated_fields.append(field)
        
        # If no fields extracted, try to infer from context
        if not updated_fields:
            missing = self.get_missing_fields()
            if missing:
                # Try to match message to missing field
                first_missing = missing[0]
                value = self.extract_field_from_message(message, first_missing)
                if value:
                    state[first_missing] = value
                    updated_fields.append(first_missing)
        
        # Validate extracted values
        validation_errors = self._validate_fields()
        
        # Generate next prompt
        if validation_errors:
            return {
                "updated": False,
                "errors": validation_errors,
                "next_prompt": self._generate_validation_error_prompt(validation_errors)
            }
        
        if self.is_complete():
            return {
                "updated": True,
                "complete": True,
                "next_prompt": None
            }
        else:
            return {
                "updated": len(updated_fields) > 0,
                "complete": False,
                "next_prompt": self._generate_next_prompt()
            }
    
    def _validate_fields(self) -> Dict[str, str]:
        """Validate collected fields and return errors."""
        errors = {}
        state = st.session_state.booking_state
        
        # Validate email
        if state.get("email"):
            email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
            if not re.match(email_pattern, state["email"]):
                errors["email"] = "Invalid email format"
        
        # Validate date
        if state.get("date"):
            try:
                datetime.strptime(state["date"], "%Y-%m-%d")
            except ValueError:
                errors["date"] = "Invalid date format. Please use YYYY-MM-DD"
        
        # Validate time
        if state.get("time"):
            time_pattern = r'^\d{2}:\d{2}$'
            if not re.match(time_pattern, state["time"]):
                errors["time"] = "Invalid time format. Please use HH:MM"
            else:
                hour, minute = map(int, state["time"].split(':'))
                if not (0 <= hour <= 23 and 0 <= minute <= 59):
                    errors["time"] = "Invalid time. Hour must be 0-23, minute must be 0-59"
        
        return errors
    
    def _generate_next_prompt(self) -> str:
        """Generate prompt for next missing field."""
        missing = self.get_missing_fields()
        if not missing:
            return ""
        
        field = missing[0]
        field_label = self.REQUIRED_FIELDS[field]
        
        prompts = {
            "name": "What is your name?",
            "email": "What is your email address?",
            "phone": "What is your phone number?",
            "booking_type": "What type of booking or service do you need?",
            "date": "What is your preferred date? (Please use format YYYY-MM-DD, e.g., 2024-12-25)",
            "time": "What is your preferred time? (Please use format HH:MM, e.g., 14:30)"
        }
        
        return prompts.get(field, f"Please provide your {field_label}.")
    
    def _generate_validation_error_prompt(self, errors: Dict[str, str]) -> str:
        """Generate prompt for validation errors."""
        error_messages = []
        for field, error in errors.items():
            field_label = self.REQUIRED_FIELDS[field]
            error_messages.append(f"{field_label.capitalize()}: {error}")
        
        return f"I need to correct some information:\n" + "\n".join(error_messages) + "\n\n" + self._generate_next_prompt()
    
    def get_booking_summary(self) -> str:
        """Generate booking summary for confirmation."""
        state = st.session_state.booking_state
        return f"""
**Booking Summary:**

- **Name:** {state['name']}
- **Email:** {state['email']}
- **Phone:** {state['phone']}
- **Service Type:** {state['booking_type']}
- **Date:** {state['date']}
- **Time:** {state['time']}
"""
    
    def get_booking_data(self) -> Dict[str, Any]:
        """Get booking data as dictionary."""
        state = st.session_state.booking_state
        return {
            "name": state["name"],
            "email": state["email"],
            "phone": state["phone"],
            "booking_type": state["booking_type"],
            "date": state["date"],
            "time": state["time"]
        }
    
    def set_awaiting_confirmation(self, value: bool):
        """Set awaiting confirmation flag."""
        st.session_state.booking_state["awaiting_confirmation"] = value
    
    def is_awaiting_confirmation(self) -> bool:
        """Check if awaiting confirmation."""
        return st.session_state.booking_state.get("awaiting_confirmation", False)

