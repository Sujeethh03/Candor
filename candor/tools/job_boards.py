import httpx
from candor.models.jobs import JobSearchResult


async def search_adzuna(title: str, location: str = "", max_results: int = 20) -> list[JobSearchResult]:
    from candor.config import settings
    if not settings.adzuna_app_id or not settings.adzuna_api_key:
        return []
    params = {
        "app_id": settings.adzuna_app_id,
        "app_key": settings.adzuna_api_key,
        "results_per_page": max_results,
        "what": title,
        "where": location,
        "content-type": "application/json",
    }
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            "https://api.adzuna.com/v1/api/jobs/us/search/1",
            params=params,
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
    return [
        JobSearchResult(
            title=job["title"],
            company=job.get("company", {}).get("display_name", ""),
            location=job.get("location", {}).get("display_name", ""),
            jd_snippet=job.get("description", "")[:500],
            url=job.get("redirect_url", ""),
            source="adzuna",
        )
        for job in data.get("results", [])
    ]
