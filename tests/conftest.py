"""Modèle et sources simulés : les tests tournent sans Ollama ni Internet."""
import sys
from pathlib import Path

import pytest
from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agentic import config  # noqa: E402
from db.create_db import create_database  # noqa: E402


class ScriptedModel(GenericFakeChatModel):
    """Renvoie les messages prévus, dans l'ordre."""

    def bind_tools(self, tools, **kwargs):
        return self


class FakeRetriever:
    def invoke(self, query):
        return [Document(page_content="Une S.A.R.L ne peut dépasser cinquante associés.",
                         metadata={"source": "code.pdf", "article": "Article 93", "page": 17})]


def fake_web(query):
    return [{"title": "Actualité startup", "href": "https://example.org/a", "body": "Contenu simulé."}]


def says(text):
    return AIMessage(text, usage_metadata={"input_tokens": 10, "output_tokens": 2, "total_tokens": 12})


def calls(name, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"id-{name}"}])


@pytest.fixture(autouse=True)
def temporary_database(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", create_database(tmp_path / "test.db"))
    monkeypatch.setattr(config, "TRACE_DIR", tmp_path / "traces")


@pytest.fixture
def make_assistant():
    from agentic.assistant import Assistant

    def build(mode, *messages):
        return Assistant(mode, model=ScriptedModel(messages=iter(messages)),
                         retriever=FakeRetriever(), web_search=fake_web)

    return build