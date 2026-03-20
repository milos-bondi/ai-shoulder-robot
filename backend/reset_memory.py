import os
import sqlite3

DB_PATH = "robot_memory.db"

def reset_memory():
    if not os.path.exists(DB_PATH):
        print(f"Nessun database trovato in {DB_PATH}. La memoria è già vuota.")
        return

    print(f"Sto resettando il database della memoria: {DB_PATH}...")
    
    # Rimuoviamo il file direttamente, il backend lo ricreerà automaticamente al prossimo avvio!
    try:
        os.remove(DB_PATH)
        print("✅ Memoria resettata con successo! Il robot ha dimenticato tutto.")
    except Exception as e:
        print(f"❌ Errore durante il reset della memoria: {e}")

if __name__ == "__main__":
    verifica = input("Sei sicuro di voler cancellare tutta la memoria del robot? L'azione è irreversibile. (s/n): ")
    if verifica.lower() == 's':
        reset_memory()
    else:
        print("Operazione annullata.")
