"""
Database models and schemas for the AI Booking Assistant.
Defines table structures for customers and bookings.
"""

from datetime import datetime
from typing import Optional


class Customer:
    """Customer model representing a customer in the database."""
    
    def __init__(
        self,
        customer_id: Optional[int] = None,
        name: str = "",
        email: str = "",
        phone: str = ""
    ):
        self.customer_id = customer_id
        self.name = name
        self.email = email
        self.phone = phone
    
    def to_dict(self) -> dict:
        """Convert customer to dictionary."""
        return {
            "customer_id": self.customer_id,
            "name": self.name,
            "email": self.email,
            "phone": self.phone
        }


class Booking:
    """Booking model representing a booking in the database."""
    
    def __init__(
        self,
        id: Optional[int] = None,
        customer_id: int = 0,
        booking_type: str = "",
        date: str = "",
        time: str = "",
        status: str = "confirmed",
        created_at: Optional[str] = None
    ):
        self.id = id
        self.customer_id = customer_id
        self.booking_type = booking_type
        self.date = date
        self.time = time
        self.status = status
        self.created_at = created_at or datetime.now().isoformat()
    
    def to_dict(self) -> dict:
        """Convert booking to dictionary."""
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "booking_type": self.booking_type,
            "date": self.date,
            "time": self.time,
            "status": self.status,
            "created_at": self.created_at
        }


# SQL Schema definitions
CUSTOMERS_TABLE_SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""

BOOKINGS_TABLE_SCHEMA = """
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id INTEGER NOT NULL,
    booking_type TEXT NOT NULL,
    date TEXT NOT NULL,
    time TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE
);
"""

