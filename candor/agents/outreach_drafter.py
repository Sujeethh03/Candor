from candor.models.resume import ParsedResume
from candor.models.jd import ParsedJD
from candor.models.reports import CompanyContext
from candor.models.outputs import OutreachDrafts
from candor.tools.model_router import ModelRouter


async def run_outreach_drafter(
    resume: ParsedResume,
    jd: ParsedJD,
    company_context: CompanyContext,
    router: ModelRouter,
) -> OutreachDrafts:
    top_spans = [s.text for s in resume.spans if s.section == "work"][:3]
    messages = [
        {
            "role": "system",
            "content": (
                "Write two outreach drafts: a recruiter email (under 150 words) and a LinkedIn DM (under 75 words). "
                "Reference the company's recent news or tech stack to avoid generic templates. "
                "Ground every claim in the candidate's actual experience."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Role: {jd.role_title} at {jd.company}\n"
                f"Top experience:\n" + "\n".join(top_spans) + "\n"
                f"Company context: {company_context.model_dump_json()}"
            ),
        },
    ]
    return await router.complete("outreach_drafter", messages, response_format=OutreachDrafts)
