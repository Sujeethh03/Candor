from candor.models.resume import ParsedResume
from candor.models.jd import ParsedJD
from candor.models.reports import GapReport, CompanyContext
from candor.models.outputs import InterviewPrep
from candor.tools.model_router import ModelRouter


async def run_interview_coach(
    resume: ParsedResume,
    jd: ParsedJD,
    gap_report: GapReport,
    company_context: CompanyContext,
    router: ModelRouter,
) -> InterviewPrep:
    missing = [m.requirement_id for m in gap_report.matches if m.status in ("missing", "partial")]
    work_spans = "\n".join(f"[{s.id}] {s.text}" for s in resume.spans if s.section == "work")
    messages = [
        {
            "role": "system",
            "content": (
                "Generate interview questions in three buckets: "
                "likely (from JD requirements), gap (probing missing/partial skills), "
                "company (from company context). "
                "For each question write a STAR story prompt using the candidate's specific resume experiences. "
                "Never invent experiences not present in the resume."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Role: {jd.role_title} at {jd.company}\n"
                f"Work spans:\n{work_spans}\n"
                f"Gaps: {missing}\n"
                f"Company context: {company_context.model_dump_json()}"
            ),
        },
    ]
    return await router.complete("interview_coach", messages, response_format=InterviewPrep)
