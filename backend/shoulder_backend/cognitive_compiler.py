import json
from openai import OpenAI
from typing import Optional

from .memory_manager import MemoryManager

client = OpenAI()
MODEL_NAME = "gpt-4o-mini"

COMPILER_PROMPT = """
You are the Cognitive Compiler for an embodied AI companion.
Your job is to silently analyze the user's recent messages and extract three types of structured data:

1. Facts: Concrete factual data about the user (e.g., name, allergies, address, favorite food, relationships).
2. POM Rules (Personal Operating Manual): Long-term preferences, habits, or rules on how the AI should interact with the user. Examples: "prefers short answers when coding", "gets stressed when rushed", "learns best with visual examples".
3. C2A Tasks (Conversation-to-Action): Actionable tasks, goals, or reminders the user explicitly or implicitly mentioned. Examples: "call mom tomorrow", "finish the simulator by Friday", "buy milk".

Analyze the conversation and output a JSON object with this exact structure:
{
    "new_facts": [
        {"fact_type": "personal_info", "key": "favorite_color", "value": "blue", "confidence": 0.9}
    ],
    "new_pom_rules": [
        {"category": "communication", "rule_text": "prefers short answers during work", "confidence": 0.9}
    ],
    "new_tasks": [
        {"task_type": "reminder", "content": "Call mom tomorrow", "due_date": "tomorrow"}
    ]
}

- For Facts: 'key' MUST be a generic category identifier (e.g. 'favorite_food', 'allergies', 'partner_name') so future updates can overwrite it.
- For Tasks: If no clear due date is mentioned, set due_date to null.
- If nothing actionable or new is found for a category, return an empty list for that category.
- Do not extract passing thoughts as rules. Only extract things that are useful for future interactions.
"""

def run_cognitive_compilation(user_id: str, session_id: str, memory_manager: MemoryManager):
    recent_msgs = memory_manager.get_recent_messages(session_id, limit=8)
    if not recent_msgs:
        return

    # Filter messages to provide context
    conversation_text = ""
    for msg in reversed(recent_msgs):
        if msg["text"].strip():
            conversation_text += f"{msg['role'].upper()}: {msg['text']}\n"

    if len(conversation_text.strip()) < 10:
        return

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": COMPILER_PROMPT},
                {"role": "user", "content": conversation_text}
            ],
            response_format={"type": "json_object"},
            temperature=0.0
        )
        
        result_text = response.choices[0].message.content
        if not result_text:
            return

        data = json.loads(result_text)
        
        # Save Facts
        for fact in data.get("new_facts", []):
            if fact.get("key") and fact.get("value"):
                memory_manager.save_fact(
                    user_id=user_id,
                    fact_type=fact.get("fact_type", "general"),
                    key=fact["key"],
                    value=fact["value"],
                    confidence=fact.get("confidence", 0.7),
                    source="cognitive_compiler"
                )
                print(f"[COMPILER EXTRACTED FACT] {fact['key']}: {fact['value']}")

        # Save POM rules
        for rule in data.get("new_pom_rules", []):
            if rule.get("rule_text"):
                memory_manager.add_pom_rule(
                    user_id=user_id,
                    category=rule.get("category", "general"),
                    rule_text=rule["rule_text"],
                    confidence=rule.get("confidence", 0.7)
                )
                print(f"[COMPILER EXTRACTED POM RULE] {rule['rule_text']}")

        # Save C2A tasks
        for task in data.get("new_tasks", []):
            if task.get("content"):
                memory_manager.add_c2a_task(
                    user_id=user_id,
                    task_type=task.get("task_type", "task"),
                    content=task["content"],
                    due_date=task.get("due_date", None)
                )
                print(f"[COMPILER EXTRACTED TASK] {task['content']}")

    except Exception as e:
        print(f"[CognitiveCompiler] Error: {e}")
