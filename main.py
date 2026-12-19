from langchain_ollama.llms import OllamaLLM
from langchain_core.prompts import ChatPromptTemplate
from vector import retriever

# Utilise le modèle local Ollama pour générer les réponses.
model = OllamaLLM(model="llama3.2")

# Le prompt oblige le modèle à s'appuyer sur les extraits et à signaler
# quand le corpus ne permet pas de répondre.
template = """
Tu es SociétéBot, un assistant d'information sur le droit tunisien des sociétés.
Réponds en français et fonde tes réponses uniquement sur les extraits fournis.
Si les extraits ne permettent pas de répondre avec certitude, indique clairement
que le corpus ne contient pas assez d'informations. N'invente jamais une règle,
un article, une date ou une source. Cite les références entre crochets, par exemple [1].

Historique récent de la conversation (contexte uniquement, pas une source juridique) :
{history}

Extraits juridiques retrouvés :
{context}

Question : {question}
"""

prompt = ChatPromptTemplate.from_template(template)

# Relie le prompt au modèle; l'historique reste limité à cette session.
chain = prompt | model
session_history = []
diagnostic = False


def format_source(document, source_number):
    """Construit une référence lisible avec le fichier, l'article et la page."""
    metadata = document.metadata
    article = metadata.get("article", "Article non identifié")
    page = metadata.get("page", "?")
    source = metadata.get("source", "Document inconnu")
    return f"[{source_number}] {source}, {article}, page {page}"


while True:
    print("====================================")
    question = input("Votre question juridique (exit pour quitter) : ").strip()

    # Ces commandes pilotent la session sans interroger le modèle.
    if question.lower() == "exit":
        break

    if question.lower() == "/diagnostic":
        diagnostic = not diagnostic
        print(f"Mode diagnostic {'activé' if diagnostic else 'désactivé'}.")
        continue

    if question.lower() == "/historique":
        if not session_history:
            print("Aucun échange dans cette session.")
        for index, (past_question, past_answer) in enumerate(session_history, start=1):
            print(f"\n{index}. Question : {past_question}\nRéponse : {past_answer}")
        continue

    if not question:
        continue

    # Récupère les passages les plus proches de la question dans l'index.
    retrieved_documents = retriever.invoke(question)
    if not retrieved_documents:
        result = (
            "Le corpus ne contient pas d'extrait permettant de répondre "
            "à cette question."
        )
        sources = []
    else:
        source_labels = {}
        source_descriptions = {}
        context_parts = []
        for document in retrieved_documents:
            # Des chunks d'une même page/article partagent une seule référence.
            source_key = (
                document.metadata.get("source", "Document inconnu"),
                document.metadata.get("article", "Article non identifié"),
                document.metadata.get("page", "?"),
            )
            if source_key not in source_labels:
                source_labels[source_key] = len(source_labels) + 1
            source_number = source_labels[source_key]
            source_descriptions[source_key] = format_source(
                document, source_number
            )
            context_parts.append(
                f"{format_source(document, source_number)}\n{document.page_content}"
            )

        # L'historique aide à suivre la conversation sans remplacer les sources.
        history = "\n".join(
            f"Question précédente : {past_question}\nRéponse précédente : {past_answer}"
            for past_question, past_answer in session_history[-3:]
        ) or "Aucun échange précédent."
        context = "\n\n".join(context_parts)
        result = chain.invoke(
            {"history": history, "context": context, "question": question}
        )
        sources = list(source_descriptions.values())

    print(result)
    if sources:
        print("\nSources consultées :")
        for source in sources:
            print(f"- {source}")

    if diagnostic:
        print("\nChunks récupérés :")
        for document in retrieved_documents:
            print(f"\n{format_source(document, '-')}\n{document.page_content}")

    # Garde les échanges pour /historique et le contexte des questions suivantes.
    session_history.append((question, result))
