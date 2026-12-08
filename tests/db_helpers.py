import sqlite3

import app.database as database


def get_connection():
    """Raw connection used by the tests to prepare and check data."""
    conn = sqlite3.connect(database.DATABASE)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn
