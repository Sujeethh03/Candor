from candor.models.resume import ParsedResume
from candor.models.jd import ParsedJD
from candor.models.reports import GapReport, CompanyContext
from candor.models.outputs import CoverLetterDrafts
from candor.tools.model_router import ModelRouter


async def run_cover_letter(
    resume: ParsedResume,
    jd: ParsedJD,
    gap_report: GapReport,
    company_context: CompanyContext,
    router: ModelRouter,
) -> CoverLetterDrafts:
    span_map = {s.id: s.text for s in resume.spans}
    matched = [m for m in gap_report.matches if m.status == "matched"]
    evidence = "\n".join(
        f"[{m.requirement_id}]: " + "; ".join(span_map.get(sid, "") for sid in m.evidence_span_ids)
        for m in matched
    )
    messages = [
        {
            "role": "system",
            "content": (
                "Write three cover letter variants: confident, collaborative, concise. "
                "Each paragraph must cite a specific resume span as evidence. "
                "Reference the company's recent context where relevant. Keep each under 300 words."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Role: {jd.role_title} at {jd.company}\n"
                f"Alignment score: {gap_report.alignment_score}/100\n"
                f"Evidence:\n{evidence}\n"
                f"Company context: {company_context.model_dump_json()}"
            ),
        },
    ]
    return await router.complete("cover_letter", messages, response_format=CoverLetterDrafts)
