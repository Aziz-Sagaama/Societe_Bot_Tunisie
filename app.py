import streamlit as st
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama.llms import OllamaLLM
from vector import retriever


st.set_page_config(page_title="SociétéBot", page_icon="⚖️")
st.title("SociétéBot")
st.caption("Assistant RAG d'information sur le droit tunisien des sociétés")
st.info("Information juridique générale uniquement — ceci ne constitue pas un conseil d'avocat.")


@st.cache_resource
def create_chain():
    template = """
Tu es SociétéBot, un assistant d'information sur le droit tunisien des sociétés.
Réponds en français et fonde tes réponses uniquement sur les extraits fournis.
Si les extraits ne permettent pas de répondre avec certitude, indique clairement
que le corpus ne contient pas assez d'informations. N'invente jamais une règle,
un article, une date ou une source. Cite les références entre crochets.

Historique récent (contexte uniquement, pas une source juridique) :
{history}

Extraits juridiques retrouvés :
{context}

Question : {question}
"""
    return ChatPromptTemplate.from_template(template) | OllamaLLM(model="llama3.2")


def source_label(document, number):
    metadata = document.metadata
    return (
        f"[{number}] {metadata.get('source', 'Document inconnu')}, "
        f"{metadata.get('article', 'Article non identifié')}, "
        f"page {metadata.get('page', '?')}"
    )


with st.sidebar:
    st.subheader("Options")
    diagnostic = st.checkbox("Afficher les chunks récupérés")
    if st.button("Effacer l'historique"):
        st.session_state.messages = []
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message["role"] == "assistant":
            for source in message.get("sources", []):
                st.caption(source)
            if diagnostic and message.get("chunks"):
                with st.expander("Chunks récupérés"):
                    for chunk in message["chunks"]:
                        st.markdown(f"**{chunk['source']}**")
                        st.text(chunk["content"])

question = st.chat_input("Posez votre question sur le droit des sociétés en Tunisie")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    retrieved_documents = retriever.invoke(question)
    if not retrieved_documents:
        answer = "Le corpus ne contient pas d'extrait permettant de répondre à cette question."
        sources = []
        chunks = []
    else:
        labels = {}
        context_parts = []
        sources = []
        chunks = []
        for document in retrieved_documents:
            metadata = document.metadata
            key = (
                metadata.get("source", "Document inconnu"),
                metadata.get("article", "Article non identifié"),
                metadata.get("page", "?"),
            )
            if key not in labels:
                labels[key] = len(labels) + 1
                sources.append(source_label(document, labels[key]))
            label = source_label(document, labels[key])
            context_parts.append(f"{label}\n{document.page_content}")
            chunks.append({"source": label, "content": document.page_content})

        history = "\n".join(
            f"{message['role']}: {message['content']}"
            for message in st.session_state.messages[:-1][-6:]
        ) or "Aucun échange précédent."
        answer = create_chain().invoke(
            {
                "history": history,
                "context": "\n\n".join(context_parts),
                "question": question,
            }
        )

    assistant_message = {
        "role": "assistant",
        "content": answer,
        "sources": sources,
        "chunks": chunks,
    }
    st.session_state.messages.append(assistant_message)

    with st.chat_message("assistant"):
        st.markdown(answer)
        for source in sources:
            st.caption(source)
        if diagnostic and chunks:
            with st.expander("Chunks récupérés", expanded=True):
                for chunk in chunks:
                    st.markdown(f"**{chunk['source']}**")
                    st.text(chunk["content"])
