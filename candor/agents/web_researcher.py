from candor.models.reports import CompanyContext
from candor.tools.model_router import ModelRouter
from candor.tools.search import web_search


async def run_web_researcher(company: str, role_title: str, router: ModelRouter) -> CompanyContext:
    queries = [
        f"{company} company news 2024 2025",
        f"{company} engineering tech stack",
        f"{company} {role_title} culture team",
    ]
    all_results: list[dict] = []
    for q in queries:
        results = await web_search(q, max_results=3)
        all_results.extend(results)

    snippets = "\n\n".join(f"[{r['url']}]\n{r['content']}" for r in all_results)
    messages = [
        {
            "role": "system",
            "content": (
                "Synthesize the search results into structured company context. "
                "Extract: recent news, tech stack signals, culture signals. Include source URLs."
            ),
        },
        {"role": "user", "content": snippets},
    ]
    result: CompanyContext = await router.complete("web_researcher", messages, response_format=CompanyContext)
    result.company = company
    result.role_title = role_title
    return result
