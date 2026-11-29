import os
import re
from typing import List, Dict, Any, Optional
from services.vector_store import search_chunks
from services.gemini_client import generate_gemini_content

STOP_WORDS = {
    "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
    "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "will", "would", "shall", "should", "can", "could",
    "may", "might", "must", "the", "a", "an", "and", "or", "but", "if", "in",
    "on", "at", "to", "for", "of", "with", "by", "from", "about", "as", "into",
    "this", "that", "these", "those", "there", "their", "they", "it", "its"
}


def _has_meaningful_overlap(question: str, chunks: List[Dict[str, Any]]) -> bool:
    """Ensure retrieved chunks share meaningful domain/query terms with the question."""
    q_terms = {w for w in re.findall(r"[a-zA-Z0-9]{3,}", question.lower()) if w not in STOP_WORDS}
    if not q_terms:
        return False
    combined_chunks = " ".join(c.get("content", "").lower() for c in chunks)
    matched = sum(1 for t in q_terms if t in combined_chunks)
    return matched >= 1


def answer_rag_question(userId: str, question: str, documentIds: Optional[List[str]] = None) -> Dict[str, Any]:
    """
    RAG Workflow:
    1. Retrieve relevant document chunks from ChromaDB vector store filtered by User ID.
    2. Evaluate semantic similarity AND meaningful keyword overlap.
    3. Pass retrieved context + question to Gemini API using configured GEMINI_MODEL.
    4. If evidence is insufficient, return explicit insufficient-evidence message.
    """
    chunks = search_chunks(userId=userId, query=question, documentIds=documentIds, top_k=4)

    if not chunks or all(c.get("score", 0) < 0.15 for c in chunks) or not _has_meaningful_overlap(question, chunks):
        return {
            "answer": "I could not find sufficient information in the uploaded documents to answer this question.",
            "sources": []
        }

    sources = []
    context_blocks = []

    for c in chunks:
        sources.append({
            "documentId": c["documentId"],
            "documentName": c["documentName"],
            "pageNumber": c["pageNumber"],
            "snippet": c["content"][:150] + "..."
        })
        context_blocks.append(f"[Document: {c['documentName']}, Page {c['pageNumber']}]\n{c['content']}")

    context_str = "\n\n---\n\n".join(context_blocks)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if api_key and api_key != "your_gemini_api_key_here":
        try:
            prompt = f"""
You are ClauseGuard AI Legal Assistant. Answer the user's question STRICTLY based on the provided document excerpts.
Do not use outside general legal knowledge. If the provided document excerpts do not contain enough information to answer the question, state:
"I could not find sufficient information in the uploaded documents to answer this question."

DOCUMENT CONTEXT:
{context_str}

USER QUESTION:
{question}

Formulate a concise, clear legal intelligence response citing the document names and page numbers where appropriate:
"""
            answer = generate_gemini_content(prompt)
            if answer:
                if "could not find sufficient information" in answer.lower():
                    return {"answer": answer, "sources": []}
                return {
                    "answer": answer,
                    "sources": sources
                }
        except Exception as e:
            print(f"[Gemini RAG Notice] Falling back to context-grounded summary: {e}")

    # Context-grounded fallback (only reached when meaningful overlap was verified)
    top_chunk = chunks[0]
    fallback_answer = (
        f"Based on the uploaded documents ({top_chunk['documentName']}, Page {top_chunk['pageNumber']}):\n\n"
        f"{top_chunk['content'][:450]}"
        + ("..." if len(top_chunk['content']) > 450 else "")
    )
    return {
        "answer": fallback_answer,
        "sources": sources
    }
