"""Le système agentique : garde-fou → agent → vérification → sortie."""
import re
from typing import TypedDict

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from . import config as limits
from . import guardrails

DESCRIPTIONS = {
    "documents": "Cherche dans les textes juridiques : Code des sociétés, registre des entreprises, label startup.",
    "sql": "Base d'entreprises FICTIVES, pour compter ou lister ces entreprises et leurs associés. "
           "Pas pour les règles de droit. Poser la question en français.",
    "web": "Cherche sur le Web les actualités et les informations récentes.",
}

AGENT_PROMPT = """Tu es SociétéBot, un assistant sur les sociétés en Tunisie. Réponds en français.
- Utilise les outils nécessaires, un ou plusieurs.
- Règle de droit (minimum, maximum, capital, délai, condition) : cherche dans les documents.
- Entreprises de la base : utilise SQL.
- Écris une recherche complète, avec le sujet de la conversation.
- Si un résultat est vide, reformule la recherche ou change d'outil.
- Cite les sources avec leurs identifiants, par exemple [D1], [S1], [W1].
- N'invente rien. Les entreprises de la base sont fictives.
"""

# Filet de sécurité : sources qu'il faut consulter même si le modèle oublie d'appeler l'outil.
REQUIRED = {
    "documents": r"\b(décret|loi|article|code|légal)",
    "sql": r"\bbase\b",
    "web": r"\b(actualité|récent|nouveauté)",
}

WRITE_PROMPT = """Réponds en français à la question, uniquement à partir des résultats ci-dessous.
Donne directement la réponse, avec les valeurs trouvées, et cite les identifiants comme [D1], [S1] ou [W1].
N'écris aucun appel d'outil. Si une information manque, dis laquelle."""

CHECK_PROMPT = """Contrôle la réponse d'un assistant à partir des observations.
Si ses chiffres et ses faits figurent dans les observations, réponds OK.
Réponds CORRIGER, suivi de l'erreur, seulement si un fait contredit les observations,
n'y figure pas, ou si une partie de la question est oubliée.
Ne demande pas de vérifier une information déjà présente."""


class State(TypedDict, total=False):
    question: str
    history: list      # mémoire de la conversation
    refused: str       # motif du refus
    answer: str
    feedback: str      # remarque du vérificateur
    checks: int


def numbers(text):
    """Nombres d'un texte, sans les citations ([S1]) ni les espaces des milliers."""
    text = re.sub(r"\[[DSW]\d+\]", "", text)
    text = re.sub(r"(?<=\d)\s(?=\d{3})", "", text)
    return set(re.findall(r"\d+", re.sub(r"\.0\b", "", text)))


def make_agent(model, tools, prompt, max_calls):
    """Agent LangChain : le modèle choisit les outils jusqu'à pouvoir répondre."""
    limit = ModelCallLimitMiddleware(run_limit=max_calls, exit_behavior="end")
    return create_agent(model, tools, system_prompt=prompt, middleware=[limit])


def ask_agent(agent, text):
    result = agent.invoke({"messages": [("user", text)]})
    text = str(result["messages"][-1].content)
    if text.startswith("Model call limit"):
        return "Limite de recherches atteinte : je n'ai pas pu terminer. Reformulez la question."
    return text


def make_tool(name, source, context):
    """Outil qui consulte une source et note l'action dans le journal."""
    def run(requete: str) -> str:
        context.log("action", tool=name, args=requete)
        try:
            if len(requete.split()) < 3 and name.endswith("_sql"):
                raise ValueError("requête incomplète, écris la question entière")
            observation = source(requete, context)
        except Exception as error:
            observation = f"ERREUR de l'outil : {error}"
        context.log("observation", tool=name, content=observation[:800])
        return observation

    return tool(name, description=DESCRIPTIONS[name.split("_")[1]])(run)


def make_sub_agent(model, name, search_tool, context):
    """Architecture multi-agent : un agent spécialisé, présenté comme un outil."""
    agent = make_agent(model, [search_tool],
                       f"Tu es l'agent {name}. Utilise ton outil, puis résume avec les identifiants.",
                       limits.MAX_SUBAGENT_ROUNDS)

    def run(tache: str) -> str:
        context.log("action", tool=f"agent_{name}", args=tache)
        return ask_agent(agent, tache)

    return tool(f"agent_{name}", description=DESCRIPTIONS[name])(run)


def build_graph(model, sources, architecture="single", enabled=("documents", "sql", "web")):

    def guard(state: State, config: RunnableConfig):
        reason = guardrails.check_input(model, state["question"], state.get("history", []))
        config["configurable"]["context"].log("guardrail_entree", result=reason or "accepté")
        return {"refused": reason or "", "answer": guardrails.REFUSALS.get(reason, ""),
                "feedback": "", "checks": 0}

    def answer(state: State, config: RunnableConfig):
        context = config["configurable"]["context"]
        tools = []
        for name in enabled:
            search = make_tool(f"recherche_{name}", getattr(sources, name), context)
            if architecture == "multi":
                search = make_sub_agent(model, name, search, context)
            tools.append(search)

        history = "\n".join(f"Q : {q}\nR : {a[:600]}" for q, a in state.get("history", []))
        prompt = f"{AGENT_PROMPT}\nConversation précédente :\n{history or 'aucune'}"
        question = state["question"]
        if state["feedback"]:
            # La remarque du vérificateur n'est pas transmise : elle peut être fausse.
            observed = "\n\n".join(f"[{s['id']}] {s['content']}" for s in context.sources)
            question += (f"\nRésultats déjà obtenus :\n{observed or 'aucun'}"
                         "\nRéponds à toute la question à partir des résultats. "
                         "Cherche seulement ce qui manque.")
        agent = make_agent(model, tools, prompt, limits.MAX_TOOL_ROUNDS + 1)
        draft = ask_agent(agent, question)

        # 1. Consulter les sources nécessaires que le modèle n'a pas interrogées.
        for name in enabled:
            consulted = any(s["kind"] == name for s in context.sources)
            asked_in_text = f"agent_{name}" in draft or f"recherche_{name}" in draft
            required = re.search(REQUIRED[name], state["question"], re.IGNORECASE)
            if not consulted and (asked_in_text or required):
                make_tool(f"recherche_{name}", getattr(sources, name), context).invoke(
                    {"requete": state["question"]})

        # 2. Une réponse sans citation est réécrite à partir des résultats, sans outils.
        if context.sources and not re.search(r"\[[DSW]\d+\]", draft):
            context.log("redaction", raison="réponse sans citation")
            results = "\n\n".join(f"[{s['id']}] {s['content']}" for s in context.sources)
            draft = str(model.invoke(
                f"{WRITE_PROMPT}\n\nConversation précédente :\n{history or 'aucune'}\n\n"
                f"Résultats :\n{results}\n\nQuestion : {state['question']}").content)
        return {"answer": draft}

    def check(state: State, config: RunnableConfig):
        """Réflexion : un second appel au modèle vérifie la réponse."""
        context = config["configurable"]["context"]
        if state["checks"] >= limits.MAX_REFLECTIONS:
            return {"feedback": ""}
        context.log("brouillon", reponse=state["answer"])
        observations = "\n\n".join(f"[{s['id']}] {s['content']}" for s in context.sources)
        # Des chiffres tous présents dans les sources : pas besoin de l'avis du modèle,
        # qui peut se tromper et dégrader une réponse juste.
        found = numbers(state["answer"])
        if context.sources and found and found <= numbers(observations + state["question"]):
            context.log("reflexion", verdict="OK (chiffres présents dans les sources)")
            return {"feedback": ""}
        verdict = str(model.invoke(
            f"{CHECK_PROMPT}\n\nQuestion : {state['question']}\n"
            f"Observations : {observations or 'aucune'}\nRéponse : {state['answer']}").content)
        context.log("reflexion", verdict=verdict)
        needs_fix = verdict.strip().upper().startswith("CORRIGER")
        return {"feedback": verdict if needs_fix else "", "checks": state["checks"] + 1}

    def finalize(state: State, config: RunnableConfig):
        if state["refused"]:
            return {}
        context = config["configurable"]["context"]
        final, invalid = guardrails.check_output(state["answer"], context.sources)
        context.log("guardrail_sortie", citations_invalides=invalid)
        history = state.get("history", []) + [(state["question"], final)]
        return {"answer": final, "history": history[-limits.HISTORY_TURNS:]}

    graph = StateGraph(State)
    graph.add_node("guard", guard)
    graph.add_node("answer", answer)
    graph.add_node("check", check)
    graph.add_node("finalize", finalize)
    graph.add_edge(START, "guard")
    graph.add_conditional_edges("guard", lambda s: "finalize" if s["refused"] else "answer",
                                ["finalize", "answer"])
    graph.add_edge("answer", "check")
    graph.add_conditional_edges("check", lambda s: "answer" if s["feedback"] else "finalize",
                                ["answer", "finalize"])
    graph.add_edge("finalize", END)
    return graph.compile(checkpointer=MemorySaver())