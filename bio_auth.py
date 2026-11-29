import os
import sys
import sqlite3
import hashlib
import secrets
from pathlib import Path
from datetime import datetime

def hash_password(password: str, salt: str = None) -> tuple[str, str]:
    """Generates a secure SHA-256 hash with random salt."""
    if not salt:
        salt = secrets.token_hex(16)
    hashed = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()
    return hashed, salt

def init_auth_db(db_path: Path):
    """Initializes local users table for computer-local authentication."""
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS local_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            fingerprint_enabled INTEGER DEFAULT 0,
            fingerprint_token TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            last_login DATETIME
        )
    """)
    conn.commit()
    conn.close()

init_local_users_table = init_auth_db

def has_registered_users(db_path: Path) -> bool:
    """Checks if any local user has been registered yet on this computer."""
    init_auth_db(db_path)
    conn = sqlite3.connect(db_path)
    count = conn.execute("SELECT COUNT(*) FROM local_users").fetchone()[0]
    conn.close()
    return count > 0

def register_local_user(db_path: Path, username: str, email: str, password: str, enable_fingerprint: bool = False) -> tuple[bool, str]:
    """Registers a new local account with hashed credentials."""
    init_auth_db(db_path)
    u = username.strip()
    e = email.strip()
    if not u:
        return False, "Username cannot be empty."
    if not password or len(password) < 4:
        return False, "Password must be at least 4 characters."
    
    pwd_hash, salt = hash_password(password)

    conn = sqlite3.connect(db_path)
    try:
        conn.execute("""
            INSERT INTO local_users (username, email, password_hash, salt, fingerprint_enabled, fingerprint_token, last_login)
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (u, e, pwd_hash, salt, 0, None))
        conn.commit()
        return True, "User registered successfully."
    except sqlite3.IntegrityError:
        return False, f"Username '{u}' already exists."
    except Exception as ex:
        return False, str(ex)
    finally:
        conn.close()

def verify_local_password(db_path: Path, username: str, password: str) -> tuple[bool, dict | None]:
    """Authenticates using username and password."""
    init_auth_db(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM local_users WHERE username = ?", (username.strip(),)).fetchone()
    if not row:
        conn.close()
        return False, None
    
    pwd_hash, _ = hash_password(password, row["salt"])
    if pwd_hash == row["password_hash"]:
        conn.execute("UPDATE local_users SET last_login = CURRENT_TIMESTAMP WHERE id = ?", (row["id"],))
        conn.commit()
        user_data = dict(row)
        conn.close()
        return True, user_data
    conn.close()
    return False, None

def get_primary_user(db_path: Path) -> dict | None:
    """Gets the primary or last logged in local user."""
    init_auth_db(db_path)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM local_users ORDER BY last_login DESC, id ASC LIMIT 1").fetchone()
    conn.close()
    return dict(row) if row else None
