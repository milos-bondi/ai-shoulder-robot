# backend/context_engine.py

from typing import Any, Dict, List, Optional


FOLLOWUP_MARKERS = [
    "e poi",
    "e lui",
    "e lei",
    "e loro",
    "e cosa dice",
    "e cosa ha detto",
    "più dettagli",
    "approfondisci",
    "parlami meglio",
    "continua",
    "e invece",
    "e su questo",
    "e di questo",
]


class ContextEngine:
    def __init__(self, memory_manager):
        self.memory = memory_manager

    def build_context_bundle(self, session_id: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        recent_messages = self.memory.get_recent_messages(session_id, limit=8)
        session_state = self.memory.get_session_state(session_id)
        active_topics = self.memory.get_active_topics(session_id, limit=5)
        user_profile = self.memory.get_user_profile(user_id) if user_id else {}
        facts = self.memory.get_relevant_facts(user_id, limit=8) if user_id else []
        pom_rules = self.memory.get_active_pom_rules(user_id) if user_id else []
        c2a_tasks = self.memory.get_open_c2a_tasks(user_id) if user_id else []

        return {
            "recent_messages": recent_messages,
            "session_state": session_state,
            "active_topics": active_topics,
            "user_profile": user_profile,
            "long_term_user_facts": facts,
            "pom_rules": pom_rules,
            "open_c2a_tasks": c2a_tasks
        }

    def is_followup(self, user_text: str) -> bool:
        text = user_text.strip().lower()
        return any(marker in text for marker in FOLLOWUP_MARKERS)

    def extract_recent_entities(self, recent_messages: List[Dict[str, Any]]) -> List[str]:
        entities = []
        for msg in reversed(recent_messages):
            for ent in msg.get("entities", {}).get("named_entities", []):
                if ent not in entities:
                    entities.append(ent)
        return entities

    def resolve_user_input(
        self,
        user_text: str,
        session_id: str,
        user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        bundle = self.build_context_bundle(session_id=session_id, user_id=user_id)

        session_state = bundle["session_state"]
        recent_messages = bundle["recent_messages"]
        recent_entities = self.extract_recent_entities(recent_messages)

        active_topic = session_state.get("active_topic")
        is_followup = self.is_followup(user_text)

        enriched_text = user_text
        reasoning = []

        if is_followup and active_topic:
            enriched_text = f"Nel contesto di {active_topic}, {user_text}"
            reasoning.append(f"follow-up rilevato, topic attivo: {active_topic}")

        # caso speciale: se l'utente menziona una entità già recente
        lowered = user_text.lower()
        matched_entity = None
        for ent in recent_entities:
            if ent.lower() in lowered:
                matched_entity = ent
                break

        if matched_entity and active_topic:
            enriched_text = f"Nel contesto di {active_topic}, {user_text}"
            reasoning.append(f"entità recente trovata: {matched_entity}")

        return {
            "original_text": user_text,
            "enriched_text": enriched_text,
            "context_bundle": bundle,
            "is_followup": is_followup,
            "active_topic": active_topic,
            "recent_entities": recent_entities,
            "reasoning": reasoning
        }