"""Paramètres du système. Chaque valeur peut être changée par variable d'environnement."""
import os
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv("SOCIETEBOT_DB", PROJECT_DIR / "db" / "societes.db"))
TRACE_DIR = PROJECT_DIR / "traces"

# Format LangChain « fournisseur:modèle ».
MODEL = os.getenv("SOCIETEBOT_MODEL", "ollama:llama3.1:8b")
NUM_CTX = int(os.getenv("SOCIETEBOT_NUM_CTX", "8192"))

MAX_TOOL_ROUNDS = 4       # tours d'outils de l'agent principal
MAX_SUBAGENT_ROUNDS = 3   # tours d'un agent spécialisé
MAX_REFLECTIONS = 1       # corrections demandées par la réflexion
MAX_QUESTION_CHARS = 1500
MAX_SQL_ROWS = 50
HISTORY_TURNS = 3


def create_model():
    from langchain.chat_models import init_chat_model

    options = {"temperature": 0}
    if MODEL.startswith("ollama:"):
        # La fenêtre par défaut d'Ollama est trop courte pour les observations.
        options["num_ctx"] = NUM_CTX
    return init_chat_model(MODEL, **options)