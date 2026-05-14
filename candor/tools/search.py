from candor.config import settings


async def web_search(query: str, max_results: int = 5) -> list[dict]:
    if settings.tavily_api_key:
        return await _tavily_search(query, max_results)
    raise RuntimeError("No search API key configured. Set TAVILY_API_KEY in .env")


async def _tavily_search(query: str, max_results: int) -> list[dict]:
    from tavily import AsyncTavilyClient
    client = AsyncTavilyClient(api_key=settings.tavily_api_key)
    resp = await client.search(query=query, max_results=max_results)
    return [{"title": r["title"], "content": r["content"], "url": r["url"]} for r in resp["results"]]
