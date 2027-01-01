"""Serveur MCP (stdio) exposant la recherche documentaire et le SQL en lecture seule."""
from mcp.server.fastmcp import FastMCP

from agentic import sql
from agentic.context import RunContext
from agentic.tools import Tools

server = FastMCP("societebot")
tools = Tools(model=None)


@server.tool()
def recherche_documents(requete: str) -> str:
    """Cherche dans les textes juridiques tunisiens du corpus SociétéBot."""
    return tools.documents(requete, RunContext())


@server.tool()
def schema_base() -> str:
    """Décrit les tables de la base de démonstration (entreprises fictives)."""
    return sql.schema_description()


@server.tool()
def requete_sql(requete: str) -> str:
    """Exécute une requête SELECT en lecture seule sur la base de démonstration."""
    columns, rows, truncated = sql.run_readonly(requete)
    lines = [" | ".join(columns)] + [" | ".join(map(str, row)) for row in rows]
    return "\n".join(lines + (["(résultat tronqué)"] if truncated else []))


if __name__ == "__main__":
    server.run()