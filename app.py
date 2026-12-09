import hmac
import os

import streamlit as st

import rag

st.set_page_config(page_title="Project Knowledge Assistant", page_icon="📚")
st.title("📚 Project Knowledge Assistant")


def password_ok() -> bool:
    """Ask for the shared password. If APP_PASSWORD is not set (local use), skip."""
    expected = os.getenv("APP_PASSWORD")
    if not expected or st.session_state.get("authed"):
        return True
    typed = st.text_input("Password", type="password")
    if typed and hmac.compare_digest(typed.encode(), expected.encode()):
        st.session_state.authed = True
        st.rerun()
    elif typed:
        st.error("Wrong password")
    return False


if not password_ok():
    st.stop()


@st.cache_resource
def restore_once() -> int:
    return rag.restore_from_backup()


restored = restore_once()
if restored:
    st.info(f"Restored {restored} document(s) from S3 backup.")

with st.sidebar:
    st.header("Documents")
    files = st.file_uploader(
        "Upload PDF, DOCX, TXT or MD", type=["pdf", "docx", "txt", "md"],
        accept_multiple_files=True,
    )
    if st.button("Add to knowledge base", disabled=not files):
        for f in files:
            n = rag.add_document(f.name, f.getvalue())
            st.success(f"{f.name}: {n} chunks stored")

    st.divider()
    for name in rag.list_documents():
        c1, c2 = st.columns([4, 1])
        c1.write(name)
        if c2.button("🗑", key=f"del_{name}"):
            rag.delete_document(name)
            st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.write(m["content"])

if question := st.chat_input("Ask about your documents"):
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        with st.spinner("Searching..."):
            answer, sources = rag.ask(question)
        st.write(answer)
        with st.expander("Sources used"):
            for s in sources:
                st.markdown(f"**{s['source']}**")
                st.caption(s["text"])
    st.session_state.messages.append({"role": "assistant", "content": answer})
