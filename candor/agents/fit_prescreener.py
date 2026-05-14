from candor.models.resume import ParsedResume
from candor.models.jobs import JobSearchResult, ScoredJob, RankedJobList
from candor.tools.model_router import ModelRouter


async def run_fit_prescreener(
    resume: ParsedResume,
    jobs: list[JobSearchResult],
    router: ModelRouter,
) -> RankedJobList:
    resume_summary = " ".join(s.text for s in resume.spans if s.section in ("skills", "summary"))[:500]

    scored: list[ScoredJob] = []
    for job in jobs:
        messages = [
            {
                "role": "system",
                "content": (
                    "Score this job against the candidate's resume on a scale 0-100. "
                    "List top 3 matches and top 3 gaps. Be brief."
                ),
            },
            {
                "role": "user",
                "content": f"Resume:\n{resume_summary}\n\nJob: {job.title} at {job.company}\n{job.jd_snippet}",
            },
        ]
        result: ScoredJob = await router.complete("fit_prescreener", messages, response_format=ScoredJob)
        result.job = job
        scored.append(result)

    scored.sort(key=lambda x: x.fit_score, reverse=True)
    return RankedJobList(jobs=scored[:10])
