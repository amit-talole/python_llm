from collections.abc import Iterator
from typing import Any, Optional

from app.application.chains.answer_chains import build_web_answer_chain
from app.application.price_classifier import PriceQueryClassifier
from app.application.query_rewrite import expand_web_queries
from app.domain.models import Intent, PipelineResult, Source
from app.domain.ports import LLMPort, WebSearchPort

WEB_SYSTEM = (
    "You are a helpful assistant answering with LIVE web search results.\n"
    "Rules:\n"
    "- Extract concrete numbers when present (prices, scores, temperatures).\n"
    "- State city/region, unit, and currency (₹/INR or USD) when relevant.\n"
    "- If multiple sources disagree, show the range and name sources.\n"
    "- If snippets lack an explicit number, say so — do NOT invent prices.\n"
    "- Be concise. Prefer short bullets."
)


class WebSearchPipeline:
    def __init__(
        self,
        llm: LLMPort,
        search: WebSearchPort,
        max_results: int = 8,
        price_classifier: Optional[PriceQueryClassifier] = None,
    ):
        self._llm = llm
        self._search = search
        self._max_results = max_results
        self._price_classifier = price_classifier
        # LCEL: ChatPromptTemplate | RunnableLambda(LLMPort)
        self._answer_chain = build_web_answer_chain(llm)

    def _variants(self, query: str) -> list[str]:
        return expand_web_queries(query, price_classifier=self._price_classifier)[:3]

    def _multi_search(self, query: str) -> list[dict[str, str]]:
        variants = self._variants(query)
        merged: list[dict[str, str]] = []
        seen: set[str] = set()

        for variant in variants:
            per_query = max(4, self._max_results // 2)
            for item in self._search.search(variant, max_results=per_query):
                key = (item.get("url") or "") + "|" + (item.get("title") or "")
                if key in seen:
                    continue
                seen.add(key)
                merged.append(item)
            if len(merged) >= self._max_results:
                break

        return merged[: self._max_results]

    def _build_context(self, results: list[dict[str, str]]) -> str:
        blocks = []
        for i, item in enumerate(results, start=1):
            blocks.append(
                f"[{i}] {item.get('title', '')}\n"
                f"{item.get('snippet', '')}\n"
                f"URL: {item.get('url', '')}"
            )
        return "\n\n".join(blocks)

    def _build_prompt(self, query: str, results: list[dict[str, str]]) -> str:
        return (
            f"User question: {query}\n\n"
            f"Web search results:\n\n{self._build_context(results)}\n\n"
            "Answer based ONLY on the results. Be specific with numbers and units."
        )

    def _to_sources(self, results: list[dict[str, str]]) -> list[Source]:
        sources: list[Source] = []
        for i, item in enumerate(results, start=1):
            sources.append(
                Source(
                    title=item.get("title") or f"Result {i}",
                    snippet=item.get("snippet") or "",
                    uri=item.get("url"),
                )
            )
        return sources

    def run(self, query: str) -> PipelineResult:
        results = self._multi_search(query)
        if not results:
            return PipelineResult(
                answer=(
                    "I could not find live web results for that query. "
                    "Try adding city, size/pack, or model details."
                ),
                intent=Intent.WEB_SEARCH,
                sources=[],
                memory_used=False,
            )

        context = self._build_context(results)
        answer = self._answer_chain.invoke({"question": query, "context": context})
        sources = self._to_sources(results)
        return PipelineResult(
            answer=answer,
            intent=Intent.WEB_SEARCH,
            sources=sources,
            memory_used=False,
            metadata={
                "web_results": len(results),
                "search_queries": self._variants(query),
                "answer_chain": "web_lcel",
            },
        )

    def stream(self, query: str) -> Iterator[dict[str, Any]]:
        results = self._multi_search(query)
        sources = self._to_sources(results)
        yield {
            "type": "sources",
            "sources": [s.model_dump() for s in sources],
        }
        if not results:
            msg = (
                "I could not find live web results for that query. "
                "Try adding city, size/pack, or model details."
            )
            for word in msg.split(" "):
                yield {"type": "token", "content": word + " "}
            return

        prompt = self._build_prompt(query, results)
        for chunk in self._llm.stream(prompt, system=WEB_SYSTEM):
            yield {"type": "token", "content": chunk}
