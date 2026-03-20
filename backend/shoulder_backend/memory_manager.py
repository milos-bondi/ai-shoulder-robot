# backend/memory_manager.py

import sqlite3
import json
from typing import Any, Dict, List, Optional


class MemoryManager:
    def __init__(self, db_path: str = "robot_memory.db"):
        self.db_path = db_path
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            text TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            topic TEXT,
            entities_json TEXT,
            metadata_json TEXT
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS session_state (
            session_id TEXT PRIMARY KEY,
            active_topic TEXT,
            topic_confidence REAL DEFAULT 0.0,
            last_user_intent TEXT,
            last_entities_json TEXT,
            rolling_summary TEXT,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS user_profile (
            user_id TEXT PRIMARY KEY,
            preferred_language TEXT,
            preferred_news_categories_json TEXT,
            interests_json TEXT,
            usage_patterns_json TEXT,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS memory_facts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            fact_type TEXT NOT NULL,
            key TEXT NOT NULL,
            value TEXT NOT NULL,
            confidence REAL DEFAULT 0.5,
            source TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)

        cur.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_user_key ON memory_facts(user_id, key)
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS topic_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            topic TEXT NOT NULL,
            score REAL DEFAULT 0.0,
            source_message_id INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS pom_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            category TEXT,
            rule_text TEXT NOT NULL,
            confidence REAL DEFAULT 0.5,
            is_active BOOLEAN DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS c2a_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            task_type TEXT,
            content TEXT NOT NULL,
            status TEXT DEFAULT 'open',
            due_date DATETIME,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """)

        conn.commit()
        conn.close()

    # -------------------------
    # Message memory
    # -------------------------

    def save_message(
        self,
        session_id: str,
        role: str,
        text: str,
        topic: Optional[str] = None,
        entities: Optional[Dict[str, Any]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> int:
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        INSERT INTO messages (session_id, role, text, topic, entities_json, metadata_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """, (
            session_id,
            role,
            text,
            topic,
            json.dumps(entities or {}, ensure_ascii=False),
            json.dumps(metadata or {}, ensure_ascii=False)
        ))

        message_id = cur.lastrowid
        conn.commit()
        conn.close()
        return message_id

    def get_recent_messages(self, session_id: str, limit: int = 8) -> List[Dict[str, Any]]:
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        SELECT * FROM messages
        WHERE session_id = ?
        ORDER BY id DESC
        LIMIT ?
        """, (session_id, limit))

        rows = cur.fetchall()
        conn.close()

        messages = []
        for row in reversed(rows):
            messages.append({
                "id": row["id"],
                "session_id": row["session_id"],
                "role": row["role"],
                "text": row["text"],
                "timestamp": row["timestamp"],
                "topic": row["topic"],
                "entities": json.loads(row["entities_json"] or "{}"),
                "metadata": json.loads(row["metadata_json"] or "{}")
            })

        return messages

    # -------------------------
    # Session state
    # -------------------------

    def get_session_state(self, session_id: str) -> Dict[str, Any]:
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        SELECT * FROM session_state WHERE session_id = ?
        """, (session_id,))
        row = cur.fetchone()
        conn.close()

        if not row:
            return {
                "session_id": session_id,
                "active_topic": None,
                "topic_confidence": 0.0,
                "last_user_intent": None,
                "last_entities": {},
                "rolling_summary": None
            }

        return {
            "session_id": row["session_id"],
            "active_topic": row["active_topic"],
            "topic_confidence": row["topic_confidence"],
            "last_user_intent": row["last_user_intent"],
            "last_entities": json.loads(row["last_entities_json"] or "{}"),
            "rolling_summary": row["rolling_summary"]
        }

    def update_session_state(
        self,
        session_id: str,
        active_topic: Optional[str] = None,
        topic_confidence: Optional[float] = None,
        last_user_intent: Optional[str] = None,
        last_entities: Optional[Dict[str, Any]] = None,
        rolling_summary: Optional[str] = None
    ):
        current = self.get_session_state(session_id)

        new_state = {
            "active_topic": active_topic if active_topic is not None else current["active_topic"],
            "topic_confidence": topic_confidence if topic_confidence is not None else current["topic_confidence"],
            "last_user_intent": last_user_intent if last_user_intent is not None else current["last_user_intent"],
            "last_entities": last_entities if last_entities is not None else current["last_entities"],
            "rolling_summary": rolling_summary if rolling_summary is not None else current["rolling_summary"]
        }

        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        INSERT INTO session_state (
            session_id, active_topic, topic_confidence, last_user_intent, last_entities_json, rolling_summary, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(session_id) DO UPDATE SET
            active_topic=excluded.active_topic,
            topic_confidence=excluded.topic_confidence,
            last_user_intent=excluded.last_user_intent,
            last_entities_json=excluded.last_entities_json,
            rolling_summary=excluded.rolling_summary,
            updated_at=CURRENT_TIMESTAMP
        """, (
            session_id,
            new_state["active_topic"],
            new_state["topic_confidence"],
            new_state["last_user_intent"],
            json.dumps(new_state["last_entities"], ensure_ascii=False),
            new_state["rolling_summary"]
        ))

        conn.commit()
        conn.close()

    # -------------------------
    # User profile
    # -------------------------

    def get_user_profile(self, user_id: str) -> Dict[str, Any]:
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        SELECT * FROM user_profile WHERE user_id = ?
        """, (user_id,))
        row = cur.fetchone()
        conn.close()

        if not row:
            return {
                "user_id": user_id,
                "preferred_language": None,
                "preferred_news_categories": [],
                "interests": [],
                "usage_patterns": {}
            }

        return {
            "user_id": row["user_id"],
            "preferred_language": row["preferred_language"],
            "preferred_news_categories": json.loads(row["preferred_news_categories_json"] or "[]"),
            "interests": json.loads(row["interests_json"] or "[]"),
            "usage_patterns": json.loads(row["usage_patterns_json"] or "{}")
        }

    def update_user_profile(
        self,
        user_id: str,
        preferred_language: Optional[str] = None,
        preferred_news_categories: Optional[List[str]] = None,
        interests: Optional[List[str]] = None,
        usage_patterns: Optional[Dict[str, Any]] = None
    ):
        current = self.get_user_profile(user_id)

        new_profile = {
            "preferred_language": preferred_language if preferred_language is not None else current["preferred_language"],
            "preferred_news_categories": preferred_news_categories if preferred_news_categories is not None else current["preferred_news_categories"],
            "interests": interests if interests is not None else current["interests"],
            "usage_patterns": usage_patterns if usage_patterns is not None else current["usage_patterns"],
        }

        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        INSERT INTO user_profile (
            user_id, preferred_language, preferred_news_categories_json, interests_json, usage_patterns_json, updated_at
        )
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(user_id) DO UPDATE SET
            preferred_language=excluded.preferred_language,
            preferred_news_categories_json=excluded.preferred_news_categories_json,
            interests_json=excluded.interests_json,
            usage_patterns_json=excluded.usage_patterns_json,
            updated_at=CURRENT_TIMESTAMP
        """, (
            user_id,
            new_profile["preferred_language"],
            json.dumps(new_profile["preferred_news_categories"], ensure_ascii=False),
            json.dumps(new_profile["interests"], ensure_ascii=False),
            json.dumps(new_profile["usage_patterns"], ensure_ascii=False)
        ))

        conn.commit()
        conn.close()

    # -------------------------
    # Long-term facts
    # -------------------------

    def save_fact(
        self,
        user_id: str,
        fact_type: str,
        key: str,
        value: str,
        confidence: float = 0.7,
        source: Optional[str] = None
    ):
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        INSERT INTO memory_facts (user_id, fact_type, key, value, confidence, source)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id, key) DO UPDATE SET
            fact_type=excluded.fact_type,
            value=excluded.value,
            confidence=excluded.confidence,
            source=excluded.source,
            updated_at=CURRENT_TIMESTAMP
        """, (user_id, fact_type, key, value, confidence, source))

        conn.commit()
        conn.close()

    def get_relevant_facts(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        SELECT * FROM memory_facts
        WHERE user_id = ?
        ORDER BY confidence DESC, updated_at DESC
        LIMIT ?
        """, (user_id, limit))

        rows = cur.fetchall()
        conn.close()

        return [
            {
                "fact_type": row["fact_type"],
                "key": row["key"],
                "value": row["value"],
                "confidence": row["confidence"],
                "source": row["source"]
            }
            for row in rows
        ]

    # -------------------------
    # Topics
    # -------------------------

    def add_topic(self, session_id: str, topic: str, score: float, source_message_id: Optional[int] = None):
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        INSERT INTO topic_history (session_id, topic, score, source_message_id)
        VALUES (?, ?, ?, ?)
        """, (session_id, topic, score, source_message_id))

        conn.commit()
        conn.close()

    def get_active_topics(self, session_id: str, limit: int = 5) -> List[Dict[str, Any]]:
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        SELECT topic, MAX(score) as max_score, MAX(created_at) as last_seen
        FROM topic_history
        WHERE session_id = ?
        GROUP BY topic
        ORDER BY max_score DESC, last_seen DESC
        LIMIT ?
        """, (session_id, limit))

        rows = cur.fetchall()
        conn.close()

        return [
            {
                "topic": row["topic"],
                "score": row["max_score"],
                "last_seen": row["last_seen"]
            }
            for row in rows
        ]

    # -------------------------
    # Personal Operating Manual (POM)
    # -------------------------

    def add_pom_rule(self, user_id: str, category: str, rule_text: str, confidence: float = 0.8):
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        INSERT INTO pom_rules (user_id, category, rule_text, confidence)
        VALUES (?, ?, ?, ?)
        """, (user_id, category, rule_text, confidence))

        conn.commit()
        conn.close()

    def get_active_pom_rules(self, user_id: str) -> List[Dict[str, Any]]:
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        SELECT * FROM pom_rules
        WHERE user_id = ? AND is_active = 1
        ORDER BY confidence DESC
        """, (user_id,))

        rows = cur.fetchall()
        conn.close()

        return [
            {
                "id": row["id"],
                "category": row["category"],
                "rule_text": row["rule_text"],
                "confidence": row["confidence"],
                "created_at": row["created_at"]
            }
            for row in rows
        ]

    # -------------------------
    # Conversation-to-Action (C2A)
    # -------------------------

    def add_c2a_task(self, user_id: str, task_type: str, content: str, due_date: Optional[str] = None):
        if due_date is None:
            due_date = "None"
            
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        INSERT INTO c2a_tasks (user_id, task_type, content, due_date)
        VALUES (?, ?, ?, ?)
        """, (user_id, task_type, content, due_date))

        conn.commit()
        conn.close()

    def get_open_c2a_tasks(self, user_id: str) -> List[Dict[str, Any]]:
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        SELECT * FROM c2a_tasks
        WHERE user_id = ? AND status = 'open'
        ORDER BY created_at DESC
        """, (user_id,))

        rows = cur.fetchall()
        conn.close()

        return [
            {
                "id": row["id"],
                "task_type": row["task_type"],
                "content": row["content"],
                "due_date": row["due_date"] if row["due_date"] != "None" else None,
                "created_at": row["created_at"]
            }
            for row in rows
        ]
        
    def update_c2a_task_status(self, task_id: int, status: str):
        conn = self._connect()
        cur = conn.cursor()

        cur.execute("""
        UPDATE c2a_tasks
        SET status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """, (status, task_id))

        conn.commit()
        conn.close()