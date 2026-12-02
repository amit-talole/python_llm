from app.domain.ports import WebSearchPort


class DuckDuckGoSearch(WebSearchPort):
    def search(self, query: str, max_results: int = 5) -> list[dict[str, str]]:
        try:
            from duckduckgo_search import DDGS
        except ImportError:
            from ddgs import DDGS

        results: list[dict[str, str]] = []
        seen_urls: set[str] = set()

        try:
            ddgs = DDGS()
        except TypeError:
            ddgs = DDGS()

        # Prefer India-focused region for INR commodity/fuel prices
        search_kwargs = {"max_results": max_results}
        try:
            iterator = ddgs.text(query, region="in-en", **search_kwargs)
        except TypeError:
            iterator = ddgs.text(query, **search_kwargs)

        for item in iterator:
            url = item.get("href") or item.get("link") or ""
            if url and url in seen_urls:
                continue
            if url:
                seen_urls.add(url)
            results.append(
                {
                    "title": item.get("title") or "",
                    "snippet": item.get("body") or item.get("snippet") or "",
                    "url": url,
                }
            )
        return results
