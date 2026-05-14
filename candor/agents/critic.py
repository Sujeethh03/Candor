from typing import Literal
from pydantic import BaseModel
from candor.models.resume import ParsedResume
from candor.models.outputs import TailorSuggestions, CoverLetterDrafts, CriticReport, ClaimVerdict
from candor.tools.model_router import ModelRouter
from candor.tools.vector_store import ResumeVectorStore


class _VerifyResult(BaseModel):
    verdict: Literal["verified", "inferred", "unsupported"]
    evidence_span_id: str | None = None
    confidence: float = 1.0


async def run_critic(
    resume: ParsedResume,
    tailor_suggestions: TailorSuggestions,
    cover_letter_drafts: CoverLetterDrafts,
    router: ModelRouter,
    run_id: str,
    retry_count: int = 0,
) -> CriticReport:
    store = ResumeVectorStore(run_id=f"{run_id}_{retry_count}")
    store.index(resume)

    verdicts: list[ClaimVerdict] = []

    for suggestion in tailor_suggestions.suggestions:
        result = await _verify_claim(suggestion.proposed, store, router)
        verdicts.append(ClaimVerdict(claim_text=suggestion.proposed, **result.model_dump()))

    for variant in cover_letter_drafts.variants:
        sentences = [s.strip() for s in variant.text.split(".") if len(s.strip()) > 20][:5]
        for sentence in sentences:
            result = await _verify_claim(sentence, store, router)
            verdicts.append(ClaimVerdict(claim_text=sentence, **result.model_dump()))

    unsupported = sum(1 for v in verdicts if v.verdict == "unsupported")
    return CriticReport(verdicts=verdicts, unsupported_count=unsupported, retry_count=retry_count)


async def _verify_claim(claim: str, store: ResumeVectorStore, router: ModelRouter) -> _VerifyResult:
    top_spans = store.query(claim, n_results=3)
    span_text = "\n".join(f"[{s.id}] {s.text}" for s in top_spans)
    messages = [
        {
            "role": "system",
            "content": (
                "Classify this claim as: "
                "verified (directly supported by a resume span), "
                "inferred (reasonable extrapolation from resume evidence), "
                "or unsupported (not grounded — potentially fabricated). "
                "Return the verdict, the most relevant evidence_span_id, and confidence 0.0–1.0."
            ),
        },
        {"role": "user", "content": f"Claim: {claim}\n\nClosest resume spans:\n{span_text}"},
    ]
    return await router.complete("critic", messages, response_format=_VerifyResult)
