"""
Small LCEL answer chains using ChatPromptTemplate | RunnableLambda(LLMPort).

Pipelines can use these for grounded generation instead of raw string prompts.
"""

from __future__ import annotations

from langchain_core.messages import BaseMessage
from langchain_core.prompt_values import ChatPromptValue
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable, RunnableLambda

from app.domain.ports import LLMPort

RAG_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a personal memory assistant. Answer ONLY using the provided memory "
            "context. If the context is insufficient, say you do not have that information "
            "in memory. Cite relevant titles/sources briefly.",
        ),
        (
            "human",
            "Question: {question}\n\nMemory context:\n{context}\n\nAnswer:",
        ),
    ]
)

WEB_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a helpful assistant answering with LIVE web search results. "
            "Extract concrete numbers when present. Do NOT invent prices. Be concise.",
        ),
        (
            "human",
            "User question: {question}\n\nWeb search results:\n{context}\n\n"
            "Answer based ONLY on the results. Be specific with numbers and units.",
        ),
    ]
)


def _messages_from_prompt_output(output) -> list[BaseMessage]:
    if isinstance(output, ChatPromptValue):
        return output.to_messages()
    if isinstance(output, list):
        return output
    if hasattr(output, "to_messages"):
        return output.to_messages()
    raise TypeError(f"Unexpected prompt output type: {type(output)}")


def _llm_caller(llm: LLMPort):
    def _call(output) -> str:
        messages = _messages_from_prompt_output(output)
        system = ""
        human_parts: list[str] = []
        for m in messages:
            role = getattr(m, "type", "") or m.__class__.__name__.lower()
            content = str(m.content)
            if "system" in role:
                system = content
            else:
                human_parts.append(content)
        return llm.complete("\n".join(human_parts), system=system or None)

    return _call


def build_rag_answer_chain(llm: LLMPort) -> Runnable:
    """prompt | llm.complete  (LCEL)"""
    return (RAG_PROMPT | RunnableLambda(_llm_caller(llm), name="rag_llm")).with_config(
        {"run_name": "rag_answer_chain"}
    )


def build_web_answer_chain(llm: LLMPort) -> Runnable:
    """prompt | llm.complete  (LCEL)"""
    return (WEB_PROMPT | RunnableLambda(_llm_caller(llm), name="web_llm")).with_config(
        {"run_name": "web_answer_chain"}
    )
