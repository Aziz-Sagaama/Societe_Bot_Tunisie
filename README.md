# SociétéBot — Agentic RAG multi-sources

Assistant sur les sociétés en Tunisie. Il combine trois sources : les textes juridiques du RAG précédent, une base SQL et la recherche Web. Les réponses sont informatives et ne remplacent pas un conseil juridique.

## Installation

Prérequis : Python 3.11 ou plus, et [Ollama](https://ollama.com/download) démarré.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
ollama pull llama3.1:8b
ollama pull mxbai-embed-large
python db/create_db.py
```

## Lancement

| Commande | Rôle |
|---|---|
| `streamlit run app_agentic.py` | Interface Agentic RAG (agent unique, multi-agent, classique) |
| `python agent_cli.py single` | Ligne de commande (`single`, `multi`, `agentic_documents`, `classique`) |
| `streamlit run app.py` / `python main.py` | RAG classique d'origine |
| `python mcp_server.py` | Serveur MCP (stdio) |
| `python -m pytest tests` | Tests sans Ollama ni Internet (modèle simulé) |
| `python -m evaluation.run_eval` | Comparaison sur 20 questions |
| `python -m evaluation.report` | Tableaux et graphiques |

Au premier usage des documents, l'index est créé dans `societebot_chroma_db/` (quelques minutes).

### Choisir le modèle

Le modèle par défaut est `llama3.1:8b`. Les anciens `app.py` et `main.py` utilisent `llama3.2`. Pour changer de modèle (compatible avec les appels d'outils), et en gardant **le même pour toute la comparaison** :

```powershell
ollama pull llama3.2
$env:SOCIETEBOT_MODEL = "ollama:llama3.2"
```

### Client MCP

```json
{"mcpServers": {"societebot": {"command": "CHEMIN/.venv/Scripts/python.exe", "args": ["CHEMIN/mcp_server.py"]}}}
```

Outils exposés : `recherche_documents`, `schema_base`, `requete_sql` (lecture seule).

## Évaluation

L'évaluation complète est longue (plusieurs heures selon la machine). Les résultats sont sauvegardés après chaque système terminé ; relancer la commande reprend où elle s'était arrêtée. Pour repartir de zéro, renommez `evaluation/resultats`.

```powershell
python -m evaluation.run_eval --modes classique
python -m evaluation.run_eval --modes agentic_documents
python -m evaluation.run_eval --modes single
python -m evaluation.run_eval --modes multi
python -m evaluation.report
```

## Structure

- `vector.py` : retriever du projet précédent, inchangé.
- `agentic/graph.py` : graphe LangGraph (deux architectures).
- `agentic/tools.py`, `agentic/sql.py` : sources et SQL en lecture seule.
- `agentic/guardrails.py` : garde-fous.
- `db/` : schéma, alimentation et base SQLite. Les entreprises et personnes sont **fictives**.
- `evaluation/` : questions, mesures, rapport.
- `traces/traces.jsonl` : actions, observations et sources de chaque question.

## Documents

Trois PDF à la racine : Code des sociétés commerciales, décret n° 2018-840 (label startup) et loi n° 2018-52 (Registre national des entreprises). Ajoutez ici les liens vers les sources officielles. Ces textes peuvent avoir été modifiés depuis : vérifiez leur version en vigueur.