"""
Admin dashboard for viewing and managing bookings.
Separate Streamlit page/section for administrative tasks.
Features: View bookings, filter, edit status, delete, export to CSV, analytics.
"""

import streamlit as st
import pandas as pd
from typing import Optional
from io import StringIO
from datetime import datetime

from db.database import Database


def render_admin_dashboard(database: Database):
    """
    Render the admin dashboard page with full CRUD capabilities.
    
    Args:
        database: Database instance
    """
    st.title("📊 Admin Dashboard")
    st.markdown("Manage all bookings, view statistics, and export data.")
    st.markdown("---")
    
    # Tabs for different admin functions
    tab1, tab2, tab3 = st.tabs(["📋 Bookings", "📊 Analytics", "⚙️ Tools"])
    
    with tab1:
        render_bookings_tab(database)
    
    with tab2:
        render_analytics_tab(database)
    
    with tab3:
        render_tools_tab(database)


def render_bookings_tab(database: Database):
    """Render bookings view and management."""
    st.subheader("All Bookings")
    
    # Filters
    col1, col2, col3 = st.columns(3)
    
    with col1:
        name_filter = st.text_input("Filter by Name", value="", key="admin_name_filter")
    
    with col2:
        email_filter = st.text_input("Filter by Email", value="", key="admin_email_filter")
    
    with col3:
        date_filter = st.text_input("Filter by Date (YYYY-MM-DD)", value="", key="admin_date_filter")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Apply Filters", key="admin_apply_filters"):
            st.rerun()
    with col2:
        if st.button("Clear Filters", key="admin_clear_filters"):
            st.session_state.admin_name_filter = ""
            st.session_state.admin_email_filter = ""
            st.session_state.admin_date_filter = ""
            st.rerun()
    
    st.markdown("---")
    
    # Fetch bookings
    try:
        bookings = database.get_all_bookings(
            name_filter=name_filter if name_filter else None,
            email_filter=email_filter if email_filter else None,
            date_filter=date_filter if date_filter else None
        )
        
        if not bookings:
            st.info("No bookings found matching the filters.")
            return
        
        # Convert to DataFrame
        df = pd.DataFrame(bookings)
        
        # Display statistics
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Bookings", len(df))
        with col2:
            st.metric("Confirmed", len(df[df['status'] == 'confirmed']))
        with col3:
            st.metric("Cancelled", len(df[df['status'] == 'cancelled']))
        with col4:
            st.metric("Unique Customers", len(df['email'].unique()))
        
        st.markdown("---")
        st.subheader(f"Bookings ({len(bookings)} total)")
        
        # Create expandable sections for each booking
        for idx, booking in enumerate(bookings):
            with st.expander(
                f"🔸 {booking.get('name', 'Unknown')} - {booking.get('date', 'N/A')} @ {booking.get('time', 'N/A')} ({booking.get('status', 'unknown').upper()})",
                expanded=False
            ):
                col1, col2, col3 = st.columns([2, 1, 1])
                
                with col1:
                    st.write("**Booking Details**")
                    st.write(f"- **ID:** {booking.get('id')}")
                    st.write(f"- **Name:** {booking.get('name')}")
                    st.write(f"- **Email:** {booking.get('email')}")
                    st.write(f"- **Phone:** {booking.get('phone')}")
                    st.write(f"- **Service Type:** {booking.get('booking_type')}")
                    st.write(f"- **Date:** {booking.get('date')}")
                    st.write(f"- **Time:** {booking.get('time')}")
                    st.write(f"- **Created:** {booking.get('created_at')}")
                
                with col2:
                    st.write("**Change Status**")
                    current_status = booking.get('status', 'confirmed')
                    new_status = st.selectbox(
                        "New Status",
                        ["confirmed", "cancelled", "pending"],
                        index=["confirmed", "cancelled", "pending"].index(current_status),
                        key=f"status_{booking.get('id')}"
                    )
                    
                    if new_status != current_status:
                        if st.button("💾 Update", key=f"update_status_{booking.get('id')}"):
                            try:
                                database.update_booking_status(booking.get('id'), new_status)
                                st.success("✅ Status updated")
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error: {str(e)}")
                
                with col3:
                    st.write("**Actions**")
                    if st.button("🗑️ Delete", key=f"delete_{booking.get('id')}"):
                        try:
                            database.delete_booking(booking.get('id'))
                            st.success("✅ Deleted")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Error: {str(e)}")
        
        st.markdown("---")
        st.subheader("📊 Data Table")
        st.dataframe(
            df[['id', 'name', 'email', 'phone', 'booking_type', 'date', 'time', 'status', 'created_at']].sort_values('created_at', ascending=False),
            use_container_width=True,
            hide_index=True
        )
        
        # Export to CSV
        st.markdown("---")
        csv = df.to_csv(index=False)
        st.download_button(
            label="📥 Download as CSV",
            data=csv,
            file_name=f"bookings_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv"
        )
    
    except Exception as e:
        st.error(f"Error: {str(e)}")


def render_analytics_tab(database: Database):
    """Render analytics and insights."""
    st.subheader("📊 Analytics & Insights")
    
    try:
        bookings = database.get_all_bookings()
        
        if not bookings:
            st.info("No bookings available.")
            return
        
        df = pd.DataFrame(bookings)
        
        # Key metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Bookings", len(df))
        with col2:
            st.metric("Confirmed", len(df[df['status'] == 'confirmed']))
        with col3:
            st.metric("Cancelled", len(df[df['status'] == 'cancelled']))
        with col4:
            st.metric("Unique Customers", len(df['email'].unique()))
        
        st.markdown("---")
        
        # Bookings by status
        col1, col2 = st.columns(2)
        
        with col1:
            status_counts = df['status'].value_counts()
            st.bar_chart(status_counts)
            st.write("**Bookings by Status**")
        
        with col2:
            service_counts = df['booking_type'].value_counts().head(10)
            st.bar_chart(service_counts)
            st.write("**Top Service Types**")
    
    except Exception as e:
        st.error(f"Error: {str(e)}")


def render_tools_tab(database: Database):
    """Render admin tools."""
    st.subheader("⚙️ Admin Tools")
    
    st.info("💡 Use this section for database maintenance and data exports.")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("📊 Export All Data", key="export_all"):
            try:
                bookings = database.get_all_bookings()
                df = pd.DataFrame(bookings)
                csv = df.to_csv(index=False)
                st.download_button(
                    label="Download Complete CSV",
                    data=csv,
                    file_name=f"all_bookings_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
            except Exception as e:
                st.error(f"Error: {str(e)}")
    
    with col2:
        if st.button("🔍 Database Status", key="db_status"):
            try:
                bookings = database.get_all_bookings()
                st.success(f"✅ Database is healthy. Total bookings: {len(bookings)}")
            except Exception as e:
                st.error(f"❌ Database error: {str(e)}")


