#!/usr/bin/env python3
"""
Running Coach - Start Script
Lance le serveur FastAPI et ouvre le navigateur.
"""

import subprocess
import sys
import os
import time
import webbrowser
import threading

ROOT = os.path.dirname(os.path.abspath(__file__))

def main():
    # Determine venv python/uvicorn
    if sys.platform == "win32":
        python = os.path.join(ROOT, "venv", "Scripts", "python.exe")
    else:
        python = os.path.join(ROOT, "venv", "bin", "python")

    if not os.path.exists(python):
        print("L'environnement virtuel n'existe pas.")
        print("   Lancez d'abord : python setup.py")
        sys.exit(1)

    # Check .env
    env_file = os.path.join(ROOT, "backend", ".env")
    if not os.path.exists(env_file):
        print("⚠️  Fichier backend/.env manquant. Copiez .env.example → backend/.env")

    print("🏃 Running Coach — Démarrage...")
    print("   URL : http://localhost:8000")
    print("   Ctrl+C pour arrêter")
    print()

    # Open browser after a short delay
    def open_browser():
        time.sleep(2)
        webbrowser.open("http://localhost:8000")
    
    threading.Thread(target=open_browser, daemon=True).start()

    # Start uvicorn
    os.chdir(os.path.join(ROOT, "backend"))
    subprocess.call([
        python, "-m", "uvicorn", "main:app",
        "--host", "0.0.0.0",
        "--port", "8000",
        "--reload",
    ])


if __name__ == "__main__":
    main()
