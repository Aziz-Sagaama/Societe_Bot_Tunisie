# SociétéBot

Assistant de questions-réponses sur le droit tunisien des sociétés. Il recherche des informations dans les PDF du projet et affiche les sources utilisées. Les réponses sont informatives et ne remplacent pas un conseil juridique.

## Installation

Prérequis : Python, Ollama et les modèles `llama3.2` et `mxbai-embed-large`.

Dans PowerShell, depuis le dossier du projet :

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
ollama pull llama3.2
ollama pull mxbai-embed-large
```

Installez Ollama depuis [ollama.com/download](https://ollama.com/download) si nécessaire, puis démarrez-le.

## Lancement

Interface web :

```powershell
streamlit run app.py
```

Interface en ligne de commande :

```powershell
python main.py
```

Dans l’application web, utilisez la case **Afficher les chunks récupérés** pour voir les passages trouvés. Dans le terminal, tapez `/diagnostic` pour activer le mode diagnostic, `/historique` pour consulter les échanges et `exit` pour quitter.

Au premier lancement, le projet crée son index documentaire dans `societebot_chroma_db/`. Cette opération peut prendre quelques minutes.

## Documents

Les PDF placés à la racine du projet sont utilisés comme corpus. Les fichiers actuels totalisent 114 pages ; le cahier des charges demande 15 à 40 pages. Réduisez le corpus avant la remise et ajoutez les liens vers les sources officielles des documents.

Le dépôt remis doit être public et contenir le code, les documents (ou leurs liens), `requirements.txt` et ce README. Ne publiez pas d’informations confidentielles.
