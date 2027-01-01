"""Interface web : streamlit run app_agentic.py"""
import uuid

import streamlit as st

from agentic.assistant import Assistant

st.title("SociétéBot Agentic")
st.info("Information juridique générale. Les entreprises de la base sont fictives.")

LABELS = {"single": "Agent unique", "multi": "Multi-agent", "classique": "RAG classique"}


@st.cache_resource
def get_assistant(mode):
    return Assistant(mode)


mode = st.sidebar.selectbox("Architecture", list(LABELS), format_func=LABELS.get)

if st.sidebar.button("Nouvelle conversation") or "thread" not in st.session_state:
    st.session_state.thread = uuid.uuid4().hex

question = st.chat_input("Posez votre question")
if question:
    st.chat_message("user").write(question)
    with st.spinner("Recherche en cours..."):
        result = get_assistant(mode).ask(question, st.session_state.thread)

    st.chat_message("assistant").write(result["answer"])
    st.subheader("Sources")
    for source in result["sources"]:
        with st.expander(f"[{source['id']}] {source['label']}"):
            st.write(source["url"] or "")
            st.text(source["content"])
    with st.expander("Actions et observations"):
        st.json(result["trace"])
    st.caption(f"{result['duration_s']} s, {result['llm_calls']} appels au modèle")