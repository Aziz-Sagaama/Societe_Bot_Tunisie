"""Objet propre à une exécution : sources numérotées et journal des actions."""
import time

PREFIXES = {"documents": "D", "sql": "S", "web": "W"}


class RunContext:
    def __init__(self):
        self.sources = []
        self.trace = []

    def add_source(self, kind, label, content, url=None):
        for source in self.sources:
            if source["kind"] == kind and source["label"] == label and source["content"] == content:
                return source["id"]
        number = sum(s["kind"] == kind for s in self.sources) + 1
        source_id = f"{PREFIXES[kind]}{number}"
        self.sources.append({"id": source_id, "kind": kind, "label": label,
                             "content": content, "url": url})
        return source_id

    def log(self, step, **details):
        self.trace.append({"time": round(time.time(), 3), "step": step, **details})