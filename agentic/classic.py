"""RAG classique de référence : une recherche, un appel au LLM, même prompt que main.py."""
from langchain_core.prompts import ChatPromptTemplate

TEMPLATE = """
Tu es SociétéBot, un assistant d'information sur le droit tunisien des sociétés.
Réponds en français et fonde tes réponses uniquement sur les extraits fournis.
Si les extraits ne permettent pas de répondre avec certitude, indique clairement
que le corpus ne contient pas assez d'informations. N'invente jamais une règle,
un article, une date ou une source. Cite les références entre crochets, par exemple [D1].

Historique récent de la conversation (contexte uniquement, pas une source juridique) :
{history}

Extraits juridiques retrouvés :
{context}

Question : {question}
"""


def answer_classic(model, sources, question, history, context):
    observations = sources.documents(question, context)
    past = "\n".join(f"Question précédente : {q}\nRéponse précédente : {a}" for q, a in history[-3:])
    chain = ChatPromptTemplate.from_template(TEMPLATE) | model
    reply = chain.invoke({"history": past or "Aucun échange précédent.",
                          "context": observations, "question": question})
    return str(reply.content)