from candor.models import (
    ParsedResume, ResumeSpan,
    ParsedJD, JDRequirement,
    GapReport, GapMatch,
    ATSReport,
    TailorSuggestions, EditSuggestion,
    CriticReport, ClaimVerdict,
)


def test_parsed_resume():
    resume = ParsedResume(
        spans=[ResumeSpan(id="work_0_bullet_0", section="work", text="Led backend migration to microservices")],
        raw_text="Led backend migration to microservices",
    )
    assert len(resume.spans) == 1
    assert resume.spans[0].section == "work"


def test_gap_report_alignment_score():
    report = GapReport(
        matches=[GapMatch(requirement_id="req_0", status="matched", evidence_span_ids=["work_0_bullet_0"])],
        alignment_score=82,
        score_rationale="Strong backend match",
    )
    assert 0 <= report.alignment_score <= 100


def test_critic_report_unsupported_count():
    report = CriticReport(
        verdicts=[
            ClaimVerdict(claim_text="Expert in Kubernetes", verdict="unsupported"),
            ClaimVerdict(claim_text="Led Python migration", verdict="verified", evidence_span_id="work_0_bullet_0"),
        ],
        unsupported_count=1,
    )
    assert report.unsupported_count == 1
