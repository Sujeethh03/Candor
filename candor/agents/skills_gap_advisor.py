from candor.models.reports import GapReport
from candor.models.outputs import LearningPath
from candor.tools.model_router import ModelRouter


async def run_skills_gap_advisor(gap_report: GapReport, router: ModelRouter) -> LearningPath:
    missing = [m for m in gap_report.matches if m.status == "missing"]
    if not missing:
        return LearningPath(resources=[])

    missing_text = "\n".join(f"- {m.requirement_id}" for m in missing)
    messages = [
        {
            "role": "system",
            "content": (
                "For each missing requirement, recommend a specific learning resource. "
                "Include: resource name, URL if well-known, estimated time, a portfolio project idea, "
                "and whether it's a quick win (addressable in under 4 weeks). "
                "Only recommend well-known, current resources."
            ),
        },
        {"role": "user", "content": f"Missing requirements:\n{missing_text}"},
    ]
    return await router.complete("skills_gap_advisor", messages, response_format=LearningPath)
