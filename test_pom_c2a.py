import requests
import time
import sqlite3

def test_compiler():
    print("Testing Cognitive Compiler...")
    
    # Send message 1 (POM rule)
    print("\nUser: 'Ciao! Da oggi in poi chiamami Boss. Inoltre preferisco risposte brevissime, quasi telegrafiche, quando sono al lavoro.'")
    try:
        res = requests.post("http://127.0.0.1:8000/conversation", json={"text": "Ciao! Da oggi in poi chiamami Boss. Inoltre preferisco risposte brevissime, quasi telegrafiche, quando sono al lavoro."})
        print(f"AI: {res.json().get('response')}")
    except Exception as e:
        print(f"Error: {e}")
        return
    
    # Wait for background task
    print("Waiting 10s for background extraction to finish...")
    time.sleep(10)
    
    # Send message 2 (C2A task)
    print("\nUser: 'A proposito, ricordati che domani devo assolutamente chiamare il mio avvocato alle 16:30.'")
    res = requests.post("http://127.0.0.1:8000/conversation", json={"text": "A proposito, ricordati che domani devo assolutamente chiamare il mio avvocato alle 16:30."})
    print(f"AI: {res.json().get('response')}")
    
    # Wait for background task
    print("Waiting 10s for background extraction to finish...")
    time.sleep(10)
    
    print("\n--- DATABASE RESULTS ---")
    conn = sqlite3.connect("/Users/milos/ai-shoulder-robot/backend/robot_memory.db")
    cur = conn.cursor()
    
    print("\nPOM RULES:")
    cur.execute("SELECT rule_text FROM pom_rules")
    for row in cur.fetchall():
        print(f"- {row[0]}")
        
    print("\nC2A TASKS:")
    cur.execute("SELECT content, due_date FROM c2a_tasks")
    for row in cur.fetchall():
        print(f"- {row[0]} (Due: {row[1]})")
        
    print("\nFACTS:")
    cur.execute("SELECT key, value FROM memory_facts")
    for row in cur.fetchall():
        print(f"- {row[0]}: {row[1]}")
        
    conn.close()

if __name__ == "__main__":
    test_compiler()
