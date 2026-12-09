"""Core RAG logic: read documents, split into chunks, store, search, answer."""
import io
import os
import uuid

import chromadb
from docx import Document
from openai import OpenAI
from pypdf import PdfReader

import storage

DB_PATH = os.getenv("DATA_DIR", "chroma_db")  # on the server this is a folder on the permanent disk
COLLECTION = "project_knowledge"
CHUNK_SIZE = 1000      # characters per chunk
CHUNK_OVERLAP = 200    # characters shared between neighbouring chunks
TOP_K = 5              # how many chunks to give the model
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o")  # change via env var if you prefer another model

_client = chromadb.PersistentClient(path=DB_PATH)
# Chroma embeds text locally by default, so no embedding API key is needed.
_collection = _client.get_or_create_collection(COLLECTION)


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    if name.endswith(".docx"):
        return "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
    return data.decode("utf-8", errors="ignore")  # .txt, .md, etc.


def split_text(text: str) -> list[str]:
    chunks, start = [], 0
    while start < len(text):
        chunk = text[start:start + CHUNK_SIZE].strip()
        if chunk:
            chunks.append(chunk)
        start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks


def add_document(filename: str, data: bytes, backup: bool = True) -> int:
    """Store a document. Re-uploading the same filename replaces the old copy.

    backup=True also saves the original file to S3 (if S3_BUCKET is set).
    """
    _collection.delete(where={"source": filename})
    if backup:
        storage.save(filename, data)
    chunks = split_text(extract_text(filename, data))
    if chunks:
        _collection.add(
            ids=[str(uuid.uuid4()) for _ in chunks],
            documents=chunks,
            metadatas=[{"source": filename, "chunk": i} for i in range(len(chunks))],
        )
    return len(chunks)


def delete_document(filename: str) -> None:
    _collection.delete(where={"source": filename})
    storage.delete(filename)


def restore_from_backup() -> int:
    """If the search store is empty, rebuild it from the files saved in S3."""
    if _collection.count() > 0:
        return 0
    restored = 0
    for name, data in storage.load_all():
        add_document(name, data, backup=False)
        restored += 1
    return restored


def list_documents() -> list[str]:
    metas = _collection.get(include=["metadatas"])["metadatas"]
    return sorted({m["source"] for m in metas})


def ask(question: str) -> tuple[str, list[dict]]:
    """Return (answer, sources). Answers only from the uploaded documents."""
    if _collection.count() == 0:
        return "No documents uploaded yet. Please upload some first.", []

    hits = _collection.query(query_texts=[question], n_results=TOP_K)
    docs, metas = hits["documents"][0], hits["metadatas"][0]
    context = "\n\n".join(f"[{m['source']}]\n{d}" for d, m in zip(docs, metas))

    prompt = (
        "Answer the question using ONLY the context below. "
        "If the answer is not in the context, say you don't know. "
        "Mention the source file names you relied on.\n\n"
        f"<context>\n{context}\n</context>\n\nQuestion: {question}"
    )
    # Reads OPENAI_API_KEY from the environment.
    reply = OpenAI().chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    sources = [{"source": m["source"], "text": d} for d, m in zip(docs, metas)]
    return reply.choices[0].message.content, sources
