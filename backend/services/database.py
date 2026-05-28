"""SQLite database service for inventory audit system."""
import sqlite3
import json
import os
import logging
from contextlib import contextmanager
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

DB_PATH = Path(__file__).parent.parent / "inventory_audit.db"


@contextmanager
def get_db():
    """Get DB connection context manager."""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Initialize all tables and indexes."""
    with get_db() as conn:
        cursor = conn.cursor()

        # Users table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT,
            role TEXT DEFAULT 'auditor',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)

        # Products table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            sku_id TEXT PRIMARY KEY,
            product_name TEXT NOT NULL,
            category TEXT,
            unit_price REAL,
            description TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_products_category ON products(category)")

        # Warehouses table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS warehouses (
            warehouse_id TEXT PRIMARY KEY,
            warehouse_name TEXT NOT NULL,
            city TEXT,
            state TEXT,
            capacity INTEGER,
            manager TEXT
        )
        """)

        # Inventory table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_id TEXT NOT NULL,
            warehouse_id TEXT NOT NULL,
            rack_location TEXT,
            system_quantity INTEGER DEFAULT 0,
            physical_quantity INTEGER DEFAULT 0,
            discrepancy INTEGER DEFAULT 0,
            last_updated TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (sku_id) REFERENCES products(sku_id),
            FOREIGN KEY (warehouse_id) REFERENCES warehouses(warehouse_id)
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_inv_sku ON inventory(sku_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_inv_wh ON inventory(warehouse_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_inv_discrepancy ON inventory(discrepancy)")

        # Inventory movements table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS inventory_movements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku_id TEXT NOT NULL,
            warehouse_id TEXT NOT NULL,
            movement_type TEXT,
            quantity INTEGER,
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
            notes TEXT
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_mov_sku ON inventory_movements(sku_id)")

        # Audits table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS audits (
            audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
            warehouse_id TEXT NOT NULL,
            auditor_id INTEGER,
            auditor_name TEXT,
            status TEXT DEFAULT 'pending',
            progress_pct REAL DEFAULT 0.0,
            start_time TEXT,
            end_time TEXT,
            pause_time TEXT,
            total_items INTEGER DEFAULT 0,
            items_audited INTEGER DEFAULT 0,
            discrepancies_found INTEGER DEFAULT 0,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_wh ON audits(warehouse_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_audit_status ON audits(status)")

        # Audit records table — individual item checks during an audit session
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS audit_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            audit_id INTEGER NOT NULL,
            sku_id TEXT NOT NULL,
            warehouse_id TEXT NOT NULL,
            rack_location TEXT,
            system_qty INTEGER DEFAULT 0,
            physical_qty INTEGER DEFAULT 0,
            variance INTEGER DEFAULT 0,
            status TEXT DEFAULT 'ok',
            notes TEXT,
            scanned_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (audit_id) REFERENCES audits(audit_id)
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_arec_audit ON audit_records(audit_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_arec_sku ON audit_records(sku_id)")

        # Discrepancy logs table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS discrepancy_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            audit_id INTEGER,
            sku_id TEXT NOT NULL,
            warehouse_id TEXT NOT NULL,
            discrepancy_type TEXT,
            severity TEXT,
            system_qty INTEGER,
            physical_qty INTEGER,
            variance INTEGER,
            value_impact REAL,
            notes TEXT,
            evidence_url TEXT,
            resolved BOOLEAN DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (audit_id) REFERENCES audits(audit_id)
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_disc_sku ON discrepancy_logs(sku_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_disc_severity ON discrepancy_logs(severity)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_disc_audit ON discrepancy_logs(audit_id)")

        # Chat history table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            session_id TEXT,
            role TEXT,
            content TEXT,
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_chat_user ON chat_history(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_chat_session ON chat_history(session_id)")

        # Feedback table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            message_id TEXT,
            rating TEXT,
            comment TEXT,
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)

        # Activity feed table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS activity_feed (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT,
            warehouse_id TEXT,
            description TEXT,
            severity TEXT DEFAULT 'info',
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP
        )
        """)

    logger.info("Database initialized successfully")


def execute_query(sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
    """Execute SELECT query and return results as list of dicts."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]


def execute_write(sql: str, params: tuple = ()) -> int:
    """Execute INSERT/UPDATE/DELETE and return last row id."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        return cursor.lastrowid or 0


def log_activity(event_type: str, warehouse_id: str, description: str, severity: str = "info"):
    """Log an activity event."""
    try:
        execute_write(
            "INSERT INTO activity_feed (event_type, warehouse_id, description, severity) VALUES (?, ?, ?, ?)",
            (event_type, warehouse_id, description, severity),
        )
    except Exception as e:
        logger.error(f"Failed to log activity: {e}")
