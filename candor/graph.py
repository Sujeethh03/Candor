import asyncio
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, END

from candor.models.resume import ParsedResume
from candor.models.jd import ParsedJD
from candor.models.reports import ATSReport, GapReport, CompanyContext
from candor.models.outputs import (
    TailorSuggestions, InterviewPrep, CoverLetterDrafts,
    OutreachDrafts, LearningPath, CriticReport,
)
from candor.config import settings
from candor.tools.model_router import ModelRouter
from candor.agents.parser import run_parser
from candor.agents.ats_scanner import run_ats_scanner
from candor.agents.gap_analyst import run_gap_analyst
from candor.agents.web_researcher import run_web_researcher
from candor.agents.tailor import run_tailor
from candor.agents.interview_coach import run_interview_coach
from candor.agents.cover_letter import run_cover_letter
from candor.agents.outreach_drafter import run_outreach_drafter
from candor.agents.skills_gap_advisor import run_skills_gap_advisor
from candor.agents.critic import run_critic


class CandorState(TypedDict):
    resume_text: str
    jd_text: str
    preset: str
    run_id: str
    parsed_resume: Optional[ParsedResume]
    parsed_jd: Optional[ParsedJD]
    ats_report: Optional[ATSReport]
    gap_report: Optional[GapReport]
    company_context: Optional[CompanyContext]
    tailor_suggestions: Optional[TailorSuggestions]
    interview_prep: Optional[InterviewPrep]
    cover_letter_drafts: Optional[CoverLetterDrafts]
    outreach_drafts: Optional[OutreachDrafts]
    learning_path: Optional[LearningPath]
    critic_report: Optional[CriticReport]
    critic_flags: list[str]
    retry_count: int
    errors: list[str]


def build_graph():
    graph = StateGraph(CandorState)

    async def parse_node(state: CandorState) -> dict:
        router = ModelRouter(preset=state["preset"])
        resume, jd = await run_parser(state["resume_text"], state["jd_text"], router)
        return {"parsed_resume": resume, "parsed_jd": jd}

    async def ats_node(state: CandorState) -> dict:
        router = ModelRouter(preset=state["preset"])
        report = await run_ats_scanner(state["parsed_resume"], state["parsed_jd"], router)
        return {"ats_report": report}

    async def analysis_node(state: CandorState) -> dict:
        router = ModelRouter(preset=state["preset"])
        gap_report, company_context = await asyncio.gather(
            run_gap_analyst(state["parsed_resume"], state["parsed_jd"], router),
            run_web_researcher(state["parsed_jd"].company, state["parsed_jd"].role_title, router),
        )
        return {"gap_report": gap_report, "company_context": company_context}

    async def tailor_node(state: CandorState) -> dict:
        router = ModelRouter(preset=state["preset"])
        suggestions = await run_tailor(
            state["parsed_resume"],
            state["parsed_jd"],
            state["gap_report"],
            state["company_context"],
            router,
            critic_flags=state.get("critic_flags"),
        )
        return {"tailor_suggestions": suggestions}

    async def generation_node(state: CandorState) -> dict:
        router = ModelRouter(preset=state["preset"])
        interview_prep, cover_letters, outreach, learning_path = await asyncio.gather(
            run_interview_coach(state["parsed_resume"], state["parsed_jd"], state["gap_report"], state["company_context"], router),
            run_cover_letter(state["parsed_resume"], state["parsed_jd"], state["gap_report"], state["company_context"], router),
            run_outreach_drafter(state["parsed_resume"], state["parsed_jd"], state["company_context"], router),
            run_skills_gap_advisor(state["gap_report"], router),
        )
        return {
            "interview_prep": interview_prep,
            "cover_letter_drafts": cover_letters,
            "outreach_drafts": outreach,
            "learning_path": learning_path,
        }

    async def critic_node(state: CandorState) -> dict:
        router = ModelRouter(preset=state["preset"])
        report = await run_critic(
            state["parsed_resume"],
            state["tailor_suggestions"],
            state["cover_letter_drafts"],
            router,
            run_id=state["run_id"],
            retry_count=state.get("retry_count", 0),
        )
        flags = [v.claim_text for v in report.verdicts if v.verdict == "unsupported"]
        return {
            "critic_report": report,
            "critic_flags": flags,
            "retry_count": state.get("retry_count", 0) + 1,
        }

    def should_retry(state: CandorState) -> str:
        report = state.get("critic_report")
        if report and report.unsupported_count > 0 and state.get("retry_count", 0) < settings.max_critic_retries:
            return "retry"
        return "end"

    graph.add_node("parse", parse_node)
    graph.add_node("ats", ats_node)
    graph.add_node("analysis", analysis_node)
    graph.add_node("tailor", tailor_node)
    graph.add_node("generate", generation_node)
    graph.add_node("critic", critic_node)

    graph.set_entry_point("parse")
    graph.add_edge("parse", "ats")
    graph.add_edge("ats", "analysis")
    graph.add_edge("analysis", "tailor")
    graph.add_edge("tailor", "generate")
    graph.add_edge("generate", "critic")
    graph.add_conditional_edges("critic", should_retry, {"retry": "tailor", "end": END})

    return graph.compile()


compiled_graph = build_graph()
