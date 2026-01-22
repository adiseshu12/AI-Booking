"""
Database connection and query operations for SQLite.
Handles all database interactions with proper error handling.
"""

import sqlite3
import os
from typing import Optional, List, Dict, Any
from datetime import datetime

from db.models import Customer, Booking, CUSTOMERS_TABLE_SCHEMA, BOOKINGS_TABLE_SCHEMA


class Database:
    """SQLite database handler for customers and bookings."""
    
    def __init__(self, db_path: str = "bookings.db"):
        """
        Initialize database connection.
        
        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self._ensure_db_exists()
    
    def _get_connection(self) -> sqlite3.Connection:
        """Get database connection with foreign key support."""
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    
    def _ensure_db_exists(self):
        """Create database and tables if they don't exist."""
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            # Create tables
            cursor.execute(CUSTOMERS_TABLE_SCHEMA)
            cursor.execute(BOOKINGS_TABLE_SCHEMA)
            
            conn.commit()
            conn.close()
        except Exception as e:
            raise Exception(f"Failed to initialize database: {str(e)}")
    
    def create_customer(self, name: str, email: str, phone: str) -> int:
        """
        Create a new customer and return customer_id.
        
        Args:
            name: Customer name
            email: Customer email
            phone: Customer phone number
            
        Returns:
            customer_id of the created customer
            
        Raises:
            Exception: If customer creation fails
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            # Check if customer with email already exists
            cursor.execute(
                "SELECT customer_id FROM customers WHERE email = ?",
                (email,)
            )
            existing = cursor.fetchone()
            
            if existing:
                conn.close()
                return existing[0]
            
            # Insert new customer
            cursor.execute(
                "INSERT INTO customers (name, email, phone) VALUES (?, ?, ?)",
                (name, email, phone)
            )
            
            customer_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            return customer_id
        except sqlite3.IntegrityError as e:
            raise Exception(f"Customer with email {email} already exists: {str(e)}")
        except Exception as e:
            raise Exception(f"Failed to create customer: {str(e)}")
    
    def create_booking(
        self,
        customer_id: int,
        booking_type: str,
        date: str,
        time: str,
        status: str = "confirmed"
    ) -> int:
        """
        Create a new booking and return booking ID.
        
        Args:
            customer_id: ID of the customer
            booking_type: Type of booking/service
            date: Booking date (YYYY-MM-DD)
            time: Booking time (HH:MM)
            status: Booking status (default: 'confirmed')
            
        Returns:
            booking_id of the created booking
            
        Raises:
            Exception: If booking creation fails
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            # Verify customer exists
            cursor.execute(
                "SELECT customer_id FROM customers WHERE customer_id = ?",
                (customer_id,)
            )
            if not cursor.fetchone():
                conn.close()
                raise Exception(f"Customer with ID {customer_id} does not exist")
            
            # Insert booking
            cursor.execute(
                """INSERT INTO bookings 
                   (customer_id, booking_type, date, time, status) 
                   VALUES (?, ?, ?, ?, ?)""",
                (customer_id, booking_type, date, time, status)
            )
            
            booking_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            return booking_id
        except Exception as e:
            raise Exception(f"Failed to create booking: {str(e)}")
    
    def get_all_bookings(
        self,
        name_filter: Optional[str] = None,
        email_filter: Optional[str] = None,
        date_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all bookings with optional filters.
        
        Args:
            name_filter: Filter by customer name (partial match)
            email_filter: Filter by customer email (partial match)
            date_filter: Filter by booking date (YYYY-MM-DD)
            
        Returns:
            List of booking dictionaries with customer information
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            query = """
                SELECT 
                    b.id,
                    b.customer_id,
                    c.name,
                    c.email,
                    c.phone,
                    b.booking_type,
                    b.date,
                    b.time,
                    b.status,
                    b.created_at
                FROM bookings b
                JOIN customers c ON b.customer_id = c.customer_id
                WHERE 1=1
            """
            
            params = []
            
            if name_filter:
                query += " AND c.name LIKE ?"
                params.append(f"%{name_filter}%")
            
            if email_filter:
                query += " AND c.email LIKE ?"
                params.append(f"%{email_filter}%")
            
            if date_filter:
                query += " AND b.date = ?"
                params.append(date_filter)
            
            query += " ORDER BY b.created_at DESC"
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            bookings = []
            for row in rows:
                bookings.append({
                    "id": row[0],
                    "customer_id": row[1],
                    "name": row[2],
                    "email": row[3],
                    "phone": row[4],
                    "booking_type": row[5],
                    "date": row[6],
                    "time": row[7],
                    "status": row[8],
                    "created_at": row[9]
                })
            
            conn.close()
            return bookings
        except Exception as e:
            raise Exception(f"Failed to retrieve bookings: {str(e)}")
    
    def get_booking_by_id(self, booking_id: int) -> Optional[Dict[str, Any]]:
        """
        Get a specific booking by ID.
        
        Args:
            booking_id: ID of the booking
            
        Returns:
            Booking dictionary with customer information, or None if not found
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute(
                """
                SELECT 
                    b.id,
                    b.customer_id,
                    c.name,
                    c.email,
                    c.phone,
                    b.booking_type,
                    b.date,
                    b.time,
                    b.status,
                    b.created_at
                FROM bookings b
                JOIN customers c ON b.customer_id = c.customer_id
                WHERE b.id = ?
                """,
                (booking_id,)
            )
            
            row = cursor.fetchone()
            conn.close()
            
            if not row:
                return None
            
            return {
                "id": row[0],
                "customer_id": row[1],
                "name": row[2],
                "email": row[3],
                "phone": row[4],
                "booking_type": row[5],
                "date": row[6],
                "time": row[7],
                "status": row[8],
                "created_at": row[9]
            }
        except Exception as e:
            raise Exception(f"Failed to retrieve booking: {str(e)}")
    
    def get_customer_by_email(self, email: str) -> Optional[Customer]:
        """
        Get customer by email.
        
        Args:
            email: Customer email
            
        Returns:
            Customer object or None if not found
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute(
                "SELECT customer_id, name, email, phone FROM customers WHERE email = ?",
                (email,)
            )
            
            row = cursor.fetchone()
            conn.close()
            
            if not row:
                return None
            
            return Customer(
                customer_id=row[0],
                name=row[1],
                email=row[2],
                phone=row[3]
            )
        except Exception as e:
            raise Exception(f"Failed to retrieve customer: {str(e)}")
    
    def update_booking_status(self, booking_id: int, status: str) -> bool:
        """
        Update booking status.
        
        Args:
            booking_id: Booking ID
            status: New status (confirmed, cancelled, pending)
            
        Returns:
            True if successful
            
        Raises:
            Exception: If update fails
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute(
                "UPDATE bookings SET status = ? WHERE id = ?",
                (status, booking_id)
            )
            
            conn.commit()
            conn.close()
            
            return True
        except Exception as e:
            raise Exception(f"Failed to update booking status: {str(e)}")
    
    def delete_booking(self, booking_id: int) -> bool:
        """
        Delete a booking.
        
        Args:
            booking_id: Booking ID to delete
            
        Returns:
            True if successful
            
        Raises:
            Exception: If delete fails
        """
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            
            cursor.execute(
                "DELETE FROM bookings WHERE id = ?",
                (booking_id,)
            )
            
            conn.commit()
            conn.close()
            
            return True
        except Exception as e:
            raise Exception(f"Failed to delete booking: {str(e)}")

