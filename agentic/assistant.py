"""Point d'entrée unique : exécute une question et mesure temps, appels et tokens."""
import json
import time
import uuid

from langchain_core.callbacks import BaseCallbackHandler

from . import config
from .classic import answer_classic
from .context import RunContext
from .graph import build_graph
from .tools import Tools

# nom : (architecture, sources activées)
MODES = {
    "classique": (None, ("documents",)),
    "agentic_documents": ("single", ("documents",)),
    "single": ("single", ("documents", "sql", "web")),
    "multi": ("multi", ("documents", "sql", "web")),
}


class Usage(BaseCallbackHandler):
    """Compte chaque appel au LLM, y compris dans les outils et sous-agents."""

    def __init__(self):
        self.llm_calls = self.input_tokens = self.output_tokens = 0

    def on_llm_end(self, response, **kwargs):
        self.llm_calls += 1
        for generations in response.generations:
            for generation in generations:
                usage = getattr(getattr(generation, "message", None), "usage_metadata", None) or {}
                self.input_tokens += usage.get("input_tokens", 0)
                self.output_tokens += usage.get("output_tokens", 0)


class Assistant:
    def __init__(self, mode="single", model=None, retriever=None, web_search=None, save_traces=True):
        self.mode = mode
        architecture, enabled = MODES[mode]
        self.model = model or config.create_model()
        self.sources = Tools(self.model, retriever, web_search)
        self.save_traces = save_traces
        self.graph = build_graph(self.model, self.sources, architecture, enabled) if architecture else None
        self.classic_history = {}

    def ask(self, question, thread_id="default"):
        context, usage = RunContext(), Usage()
        run_config = {"configurable": {"thread_id": thread_id, "context": context},
                      "callbacks": [usage], "recursion_limit": 30}
        refused, error = "", ""
        start = time.perf_counter()
        try:
            if self.graph is None:
                history = self.classic_history.setdefault(thread_id, [])
                # La chaîne est exécutée comme un Runnable pour compter les tokens.
                from langchain_core.runnables import RunnableLambda

                answer = RunnableLambda(
                    lambda _: answer_classic(self.model, self.sources, question, history, context)
                ).invoke(None, config={"callbacks": [usage]})
                history.append((question, answer))
            else:
                state = self.graph.invoke({"question": question}, config=run_config)
                answer, refused = state["answer"], state["refused"]
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            context.log("erreur", detail=error)
            answer = ("Une erreur empêche de répondre. Vérifiez qu'Ollama est démarré "
                      f"et que les modèles sont installés.\n\nDétail : {error}")
        result = {
            "id": uuid.uuid4().hex[:8], "mode": self.mode, "question": question, "answer": answer,
            "refused": refused, "error": error,
            "duration_s": round(time.perf_counter() - start, 2), "llm_calls": usage.llm_calls,
            "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
            "tools_used": sorted({e["tool"].split("_", 1)[1] for e in context.trace
                                  if e["step"] == "action" and e["tool"].startswith(("recherche_", "agent_"))}
                                 | ({"documents"} if self.graph is None else set())),
            "sources": context.sources, "trace": context.trace,
        }
        if self.save_traces:
            config.TRACE_DIR.mkdir(exist_ok=True)
            with open(config.TRACE_DIR / "traces.jsonl", "a", encoding="utf-8") as file:
                file.write(json.dumps(result, ensure_ascii=False, default=str) + "\n")
        return result