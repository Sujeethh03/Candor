from candor.models.resume import ParsedResume
from candor.models.jd import ParsedJD
from candor.models.reports import GapReport
from candor.tools.model_router import ModelRouter


async def run_gap_analyst(resume: ParsedResume, jd: ParsedJD, router: ModelRouter) -> GapReport:
    span_text = "\n".join(f"[{s.id}] {s.text}" for s in resume.spans)
    req_text = "\n".join(f"[{r.id}] ({r.priority}, {r.type}) {r.text}" for r in jd.requirements)
    messages = [
        {
            "role": "system",
            "content": (
                "Compare the resume spans against the JD requirements. "
                "For each requirement classify as matched/partial/missing. "
                "For matched and partial, cite the resume span IDs as evidence. "
                "Produce an alignment score 0-100 with a brief rationale."
            ),
        },
        {"role": "user", "content": f"Resume spans:\n{span_text}\n\nJD requirements:\n{req_text}"},
    ]
    return await router.complete("gap_analyst", messages, response_format=GapReport)
