from candor.models.jobs import JobSearchResult
from candor.tools.job_boards import search_adzuna


async def run_job_search(
    title: str,
    location: str = "",
    max_results: int = 20,
) -> list[JobSearchResult]:
    return await search_adzuna(title=title, location=location, max_results=max_results)
