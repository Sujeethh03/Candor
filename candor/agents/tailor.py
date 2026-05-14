from candor.models.resume import ParsedResume
from candor.models.jd import ParsedJD
from candor.models.reports import GapReport, CompanyContext
from candor.models.outputs import TailorSuggestions
from candor.tools.model_router import ModelRouter


async def run_tailor(
    resume: ParsedResume,
    jd: ParsedJD,
    gap_report: GapReport,
    company_context: CompanyContext,
    router: ModelRouter,
    critic_flags: list[str] | None = None,
) -> TailorSuggestions:
    span_text = "\n".join(f"[{s.id}] {s.text}" for s in resume.spans)
    missing_ids = [m.requirement_id for m in gap_report.matches if m.status == "missing"]
    partial_ids = [m.requirement_id for m in gap_report.matches if m.status == "partial"]

    flag_note = ""
    if critic_flags:
        flag_note = "\n\nPrevious unsupported claims to fix:\n" + "\n".join(f"- {f}" for f in critic_flags)

    messages = [
        {
            "role": "system",
            "content": (
                "You are a resume tailor. Propose edits to resume bullets to better match the JD. "
                "Each suggestion must cite the resume span IDs that ground the claim. "
                "Never invent skills or experiences not in the resume. "
                "If you cannot ground a suggestion in evidence, mark it unsupported."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Resume spans:\n{span_text}\n\n"
                f"Missing requirements: {missing_ids}\n"
                f"Partial matches: {partial_ids}\n"
                f"Company context: {company_context.model_dump_json()}"
                f"{flag_note}"
            ),
        },
    ]
    return await router.complete("tailor", messages, response_format=TailorSuggestions)
