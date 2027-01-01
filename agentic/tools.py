"""Les trois sources d'information. Chaque fonction renvoie une observation textuelle."""
import contextlib
import sys

from langchain_core.messages import HumanMessage, SystemMessage

from . import sql

NO_RESULT = "AUCUN RÉSULTAT. Reformulez la recherche ou essayez une autre source."

SQL_PROMPT = """Tu traduis une question en UNE requête SQLite en lecture seule.
Réponds uniquement par la requête SQL, sans explication.
Utilise des jointures sur les clés étrangères et des agrégations si nécessaire.

Schéma :
{schema}
"""


def default_retriever():
    # Retriever du projet RAG précédent, réutilisé sans modification.
    # L'indexation affiche sa progression : elle ne doit pas écrire sur stdout (canal MCP).
    with contextlib.redirect_stdout(sys.stderr):
        from vector import retriever

    return retriever


def default_web_search(query):
    from ddgs import DDGS

    return list(DDGS(timeout=10).text(query, region="fr-fr", max_results=4))


class Tools:
    def __init__(self, model, retriever=None, web_search=None):
        self.model = model
        self._retriever = retriever
        self._web_search = web_search or default_web_search

    @property
    def retriever(self):
        if self._retriever is None:
            self._retriever = default_retriever()
        return self._retriever

    def documents(self, query, context):
        documents = self.retriever.invoke(query)
        if not documents:
            return NO_RESULT
        observations = []
        for document in documents:
            meta = document.metadata
            label = (f"{meta.get('source', 'Document inconnu')}, "
                     f"{meta.get('article', 'Article non identifié')}, page {meta.get('page', '?')}")
            source_id = context.add_source("documents", label, document.page_content)
            observations.append(f"[{source_id}] {label}\n{document.page_content}")
        return "\n\n".join(observations)

    def sql(self, question, context):
        """Génère le SQL, l'exécute et le corrige une fois en cas d'erreur."""
        messages = [SystemMessage(SQL_PROMPT.format(schema=sql.schema_description())),
                    HumanMessage(question)]
        error = None
        for _ in range(2):
            reply = self.model.invoke(messages)
            query = sql.clean_sql(str(reply.content))
            context.log("sql", query=query)
            try:
                columns, rows, truncated = sql.run_readonly(query)
            except sql.SQLRefused as exc:
                return f"REQUÊTE REFUSÉE : {exc}"
            except Exception as exc:  # erreur de syntaxe, table inconnue, action interdite
                error = str(exc)
                messages += [reply, HumanMessage(f"Erreur SQLite : {error}. Corrige la requête.")]
                continue
            if not rows:
                return f"{NO_RESULT}\nRequête exécutée : {query}"
            table = "\n".join([" | ".join(columns)] +
                              [" | ".join(str(value) for value in row) for row in rows])
            if truncated:
                table += "\n(résultat tronqué)"
            source_id = context.add_source("sql", f"Base SQL (données fictives) : {query}", table)
            return f"[{source_id}] Requête : {query}\n{table}"
        return f"ERREUR SQL après correction : {error}"

    def web(self, query, context):
        results = self._web_search(query)
        if not results:
            return NO_RESULT
        observations = []
        for result in results:
            url = result.get("href") or result.get("url", "")
            title = result.get("title", url)
            body = (result.get("body") or result.get("content") or "")[:600]
            source_id = context.add_source("web", title, body, url)
            observations.append(f"[{source_id}] {title} ({url})\n{body}")
        return "\n\n".join(observations)