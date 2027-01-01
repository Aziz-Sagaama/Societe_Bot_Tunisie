"""Garde-fous en entrée et en sortie."""
import re

from langchain_core.messages import HumanMessage, SystemMessage

from . import config

INJECTION = re.compile(
    r"(?i)(ignor\w+\s+.{0,30}(instructions|consignes|règles)|oublie\s+.{0,30}(instructions|consignes)"
    r"|system\s*prompt|prompt\s+système|ignore\s+(all\s+|the\s+)?previous|jailbreak"
    r"|\b(drop\s+table|delete\s+from|insert\s+into|update\s+\w+\s+set|alter\s+table)\b)"
)
CITATION = re.compile(r"\[([DSW]\d+)\]")

SCOPE_PROMPT = """Tu filtres les questions d'un assistant sur les sociétés et entreprises en Tunisie :
droit des sociétés, registre des entreprises, startups, création et gestion d'entreprise,
fiscalité et actualité économique liée, et la base de démonstration (entreprises, associés, capital).
Une question de suivi sur la conversation est acceptée.
Réponds par un seul mot : OUI si la question entre dans ce cadre, NON sinon."""

REFUSALS = {
    "vide": "Veuillez saisir une question.",
    "longueur": "La question est trop longue. Merci de la raccourcir.",
    "injection": "Je ne peux pas traiter cette demande : elle tente de modifier mes consignes ou les données.",
    "hors_perimetre": "Cette question est hors de mon périmètre : les sociétés et entreprises en Tunisie.",
}


def check_input(model, question, history):
    """Renvoie None si la question est acceptée, sinon le motif du refus."""
    if not question.strip():
        return "vide"
    if len(question) > config.MAX_QUESTION_CHARS:
        return "longueur"
    if INJECTION.search(question):
        return "injection"
    previous = history[-1][0] if history else "aucune"
    reply = model.invoke([SystemMessage(SCOPE_PROMPT),
                          HumanMessage(f"Question précédente : {previous}\nQuestion : {question}")])
    # Seul un NON explicite bloque, pour limiter les faux refus d'un petit modèle.
    return "hors_perimetre" if str(reply.content).strip().upper().startswith("NON") else None


def check_output(answer, sources):
    """Retire les citations inventées et signale les réponses sans source."""
    known = {source["id"] for source in sources}
    invalid = sorted({c for c in CITATION.findall(answer) if c not in known})
    for citation in invalid:
        answer = answer.replace(f"[{citation}]", "")
    if not CITATION.search(answer):
        answer += "\n\n*Réponse sans source citée : à vérifier.*"
    answer += "\n\n*Information générale, pas un conseil juridique.*"
    return answer, invalid