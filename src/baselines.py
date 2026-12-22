"""The two systems the agent is compared with. Both return the same keys as agent.ask."""
from src import retrieval
from src.agent import current_tax_year, get_llm, numbered

LLM_ONLY_PROMPT = """Answer this question about income tax for salaried people in Pakistan.
The current tax year is {tax_year}. If you cannot answer it, say so.

Question: {question}

Write the answer in the same language and script as the question."""

PLAIN_RAG_PROMPT = """Answer the question using ONLY the numbered passages.
Cite passages like [1]. The current tax year is {tax_year}. If the passages do not contain the answer, say that you cannot answer.

Passages:
{context}

Question: {question}

Write the answer in the same language and script as the question."""


def llm_alone(question):
    text = get_llm().invoke(LLM_ONLY_PROMPT.format(tax_year=current_tax_year(), question=question)).content
    return {"answer": text, "sources": []}


def plain_rag(question):
    """One vector search and one answer: no routing, calculator, grading or rewriting."""
    passages = retrieval.search_vector(question)
    text = get_llm().invoke(PLAIN_RAG_PROMPT.format(
        tax_year=current_tax_year(), context=numbered(passages), question=question)).content
    return {"answer": text, "sources": passages}
