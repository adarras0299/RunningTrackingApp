#!/usr/bin/env python3
"""
Running Coach - Setup Script
Installe les dépendances et configure l'application.
"""

import subprocess
import sys
import os
import shutil
import io

# Fix Windows console encoding for emoji/unicode support
if sys.stdout.encoding != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(ROOT, "backend")
ENV_FILE = os.path.join(BACKEND, ".env")
ENV_EXAMPLE = os.path.join(ROOT, ".env.example")


def run(cmd, cwd=None):
    print(f"  → {cmd}")
    subprocess.check_call(cmd, shell=True, cwd=cwd or ROOT)


def main():
    print("=" * 50)
    print("  🏃 Running Coach - Installation")
    print("=" * 50)
    print()

    # 1. Check Python version
    print("1️⃣  Vérification de Python...")
    v = sys.version_info
    if v.major < 3 or (v.major == 3 and v.minor < 10):
        print(f"   ❌ Python 3.10+ requis (vous avez {v.major}.{v.minor})")
        sys.exit(1)
    print(f"   ✅ Python {v.major}.{v.minor}.{v.micro}")

    # 2. Create venv
    print("\n2️⃣  Création de l'environnement virtuel...")
    venv_path = os.path.join(ROOT, "venv")
    if not os.path.exists(venv_path):
        run(f'"{sys.executable}" -m venv venv')
        print("   ✅ Environnement virtuel créé")
    else:
        print("   ✅ Environnement virtuel existant")

    # 3. Install dependencies
    print("\n3️⃣  Installation des dépendances...")
    if sys.platform == "win32":
        pip = os.path.join(venv_path, "Scripts", "pip")
    else:
        pip = os.path.join(venv_path, "bin", "pip")
    
    run(f'"{pip}" install -r backend/requirements.txt')
    print("   ✅ Dépendances installées")

    # 4. Create .env if not exists
    print("\n4️⃣  Configuration...")
    if not os.path.exists(ENV_FILE):
        shutil.copy(ENV_EXAMPLE, ENV_FILE)
        print(f"   📝 Fichier .env créé dans backend/.env")
        print("   ⚠️  IMPORTANT : Éditez backend/.env avec vos clés API !")
    else:
        print("   ✅ Fichier .env déjà présent")

    # 5. Init DB
    print("\n5️⃣  Initialisation de la base de données...")
    if sys.platform == "win32":
        python = os.path.join(venv_path, "Scripts", "python")
    else:
        python = os.path.join(venv_path, "bin", "python")
    
    run(f'"{python}" -c "import sys; sys.path.insert(0, \'backend\'); from database import init_db; init_db()"')

    print("\n" + "=" * 50)
    print("  ✅ Installation terminée !")
    print("=" * 50)
    print()
    print("📝 Prochaines étapes :")
    print("   1. Éditez backend/.env avec vos clés API")
    print("   2. Lancez l'app avec : python start.py")
    print("   3. Ouvrez http://localhost:8000")
    print()
    print("📖 Consultez README.md pour plus de détails")


if __name__ == "__main__":
    main()
