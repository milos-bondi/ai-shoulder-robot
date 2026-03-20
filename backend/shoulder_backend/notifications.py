import sqlite3
import os
from typing import List

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "robot_memory.db")

def _init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS pending_notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT)")
    conn.commit()
    conn.close()

_init_db()

def push_notification(text: str):
    """Aggiunge una notifica alla coda che il robot leggerà al suo risveglio/heartbeat."""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("INSERT INTO pending_notifications (text) VALUES (?)", (text,))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error pushing notification: {e}")

def pop_notifications() -> List[str]:
    """Svuota la coda e restituisce tutte le notifiche pendenti."""
    notifs = []
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT id, text FROM pending_notifications ORDER BY id ASC")
        rows = cur.fetchall()
        if rows:
            ids = [r[0] for r in rows]
            notifs = [r[1] for r in rows]
            placeholders = ",".join("?" * len(ids))
            cur.execute(f"DELETE FROM pending_notifications WHERE id IN ({placeholders})", ids)
            conn.commit()
        conn.close()
    except Exception as e:
        print(f"Error popping notifications: {e}")
    return notifs

