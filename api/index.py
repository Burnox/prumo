from pathlib import Path
import sys

# Adiciona `backend/` ao sys.path para expor o pacote `app` na Serverless Function da Vercel
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402, F401
