# Job-Search Co-Pilot: Design Document

**Version:** 0.1 (Draft)
**Status:** Pre-implementation

---

## 1. Overview

Job-Search Co-Pilot is a multi-agent system that takes a candidate's resume and a target job posting and produces a complete application package: a fit analysis, tailored resume edits, an alignment score, custom interview prep, and a draft cover letter.

The system's defining feature is a **critic agent** that inspects every generated artifact and flags claims not supported by the source resume — preventing the system from inventing skills or experiences the candidate doesn't actually have. Most LLM resume tools silently hallucinate; this one surfaces and blocks fabrications.

### 1.1 What the user gets

1. **Fit analysis** — strengths, gaps, and a calibrated alignment score with rationale
2. **Tailored resume edits** — suggestions with diffs, never silent rewrites
3. **JD-alignment score** — semantic, not naive keyword match
4. **Interview prep** — questions grounded in both the JD and the candidate's specific gaps
5. **Draft cover letter** — editable, with cited evidence from the resume

### 1.2 Non-goals (v1)

- Auto-applying to jobs
- Scraping job boards
- Multi-resume management or resume database
- Mock interview voice/video
- Salary negotiation guidance

These are deferred to keep v1 focused on output quality and evaluation, not surface area. Job discovery specifically is planned for v2 — see §11.

---

## 2. Goals and success criteria

### 2.1 Product goals

- A candidate can paste a resume and a JD and get usable output in under 90 seconds.
- Every claim in the tailored resume is traceable to a span in the original resume, or flagged.
- Interview questions feel specific to the candidate, not generic to the role.

### 2.2 Engineering goals

- All inter-agent messages are typed and logged.
- The critic's precision and recall on hallucinated claims are measured on a labeled eval set.
- Model choice is configurable per agent so cost/quality tradeoffs are explicit, not hidden.

### 2.3 Success metrics

| Metric | Target |
|---|---|
| Critic precision on injected fabrications | ≥ 0.85 |
| Critic recall on injected fabrications | ≥ 0.75 |
| End-to-end latency (p50) | ≤ 60s |
| End-to-end latency (p95) | ≤ 120s |
| User-perceived "would use again" on pilot set (n=10) | ≥ 7/10 |

---

## 3. Tech stack and rationale

Every choice below has a justification. If a tool can't earn its slot, it doesn't go in.

### 3.1 Orchestration: LangGraph

**Why:** Two specific things justify a graph framework over a linear chain. First, the critic produces a revision loop — if it flags unsupported claims, the graph routes back to the tailor with the flags, up to N retries. Second, the gap analyst and web researcher can run in parallel since they don't depend on each other's output. Both patterns are awkward in a vanilla chain. LangGraph specifically (over LangChain or custom) because it has first-class support for conditional edges and parallel branches, and its state model is explicit rather than implicit.

**Alternatives considered:** Plain LangChain (no native loop/branch support), CrewAI (more opinionated, less suited to a workflow with one critical revision loop), custom asyncio orchestration (more code, no observability story).

### 3.2 Data contracts: Pydantic

**Why:** Inter-agent messages need to be typed. A failure in one agent should produce a validation error at the boundary, not a corrupted prompt three steps later. Pydantic also gives free JSON schema generation, which doubles as the structured-output target for LLM calls.

**Alternatives considered:** Dataclasses (no validation), attrs (similar to Pydantic but worse LLM ecosystem support), TypedDict (no runtime validation).

### 3.3 Local model serving: Ollama

**Why:** Privacy default. A user uploading a resume is handing over PII; routing every call to a hosted API is a real concern for some users. Ollama lets the `local-only` preset run end-to-end without anything leaving the machine. Also useful for cheap iteration during development.

**Tradeoff:** Local models (Llama 3.1 8B class) are noticeably weaker on the tailor and critic tasks. The system handles this with a `hybrid` preset that uses Ollama for the cheap structured tasks (parser, gap extraction) and a hosted frontier model for tailor and critic. Both presets are benchmarked.

### 3.4 Hosted model API: provider-agnostic

**Why:** The hybrid preset needs a frontier model for the critic and tailor. The codebase wraps model calls behind a thin interface so the underlying provider (Claude, OpenAI, others) is swappable via config. No hard dependency on any one vendor.

### 3.5 Web search: Tavily or Serper

**Why:** Live company and role context can't come from training data. Tavily is built for LLM use cases (returns clean, deduplicated snippets), Serper is cheaper and more general. The researcher agent works with either via a thin adapter.

**Alternatives considered:** Direct scraping (fragile, rate-limited, legal gray area), Bing/Google APIs directly (more setup, worse defaults for LLM consumption).

### 3.6 RAG: local vector store (Chroma or FAISS)

**Why:** The critic needs to look up claims against the candidate's full resume, not just the bullet being edited. Embedding the resume at the span level and retrieving top-k matches for each claim is the cleanest way to do this. Chroma for ease of setup; FAISS if performance becomes an issue.

**Why not a hosted vector DB:** Per-session, in-memory indexing is sufficient. There's no cross-session corpus to maintain in v1, and persisting embedded resumes server-side raises privacy questions the project doesn't need to answer yet.

### 3.7 API layer: FastAPI

**Why:** Analysis is async (60s+ end-to-end), so the API needs to support long-running jobs with status polling. FastAPI's async-first design and Pydantic integration make this trivial. Also generates OpenAPI docs for free, useful for the trace endpoint.

**Alternatives considered:** Flask (synchronous-first, async retrofitted), Django (overkill for a thin API gateway).

### 3.8 UI: Streamlit

**Why:** The UI's job is to show results clearly, not to be a polished SaaS product. Streamlit gets a working interface in hours, supports the diff view and trace tab without a frontend build pipeline, and is the right tool for a portfolio/demo project. If this ever became a real product, the UI would be rewritten in Next.js — but doing that now is premature.

**Tradeoff:** Streamlit's interactivity model is limited. The accept/reject-per-bullet diff view will be a little clunky compared to a custom React UI. Acceptable for v1.

### 3.9 Language: Python

**Why:** LangGraph, Pydantic, Ollama clients, and most LLM tooling are Python-first. No reason to fight the ecosystem.

---

## 4. Product flow

This is what happens, in order, when a user runs the system.

### 4.1 End-to-end flow

**Step 1 — Input.** The user uploads a resume (PDF, DOCX, or pasted text) and pastes a job description into the UI. Optionally, they pick a model preset (`local-only` or `hybrid`).

**Step 2 — Parsing.** The parser agent converts the raw resume into a structured representation: contact info, work history, education, skills, with each bullet preserved as a citable span. The JD is parsed in parallel into a list of typed requirements (must-have vs. nice-to-have, skill vs. experience vs. credential).

**Step 3 — Parallel analysis.** Two agents run simultaneously:
- The **gap analyst** compares the parsed resume to the JD requirements and produces a structured report: matched, partially matched, missing. Each match cites the resume span as evidence.
- The **web researcher** queries Tavily/Serper for current information about the company and role: recent news, tech stack signals, culture signals. Results are cached for 24 hours.

**Step 4 — Tailoring.** The tailor agent takes the resume, JD, gap report, and company context, and produces a list of edit suggestions. Each suggestion includes the original span, the proposed rewrite, a rationale, and the source spans that ground the claim. Nothing is silently rewritten — the user always sees what changed and why.

**Step 5 — Interview prep.** The interview coach generates questions in three buckets: likely questions (based on the JD), gap questions (probing the candidate's weak areas), and company-specific questions (drawn from the researcher's findings). It also drafts STAR-format story prompts using the candidate's actual experience.

**Step 6 — Cover letter draft.** A short cover letter is generated, citing specific resume evidence for each claim it makes.

**Step 7 — Critic pass.** The critic inspects every claim in the tailored resume and cover letter. Each claim is classified as:
- **Verified** — directly grounded in a resume span
- **Inferred** — a reasonable extrapolation (e.g. "experienced in distributed systems" when the resume mentions Kafka and Cassandra)
- **Unsupported** — not grounded; potentially fabricated

If any claim is `unsupported`, the graph routes back to the tailor with the flagged spans. After 2 retries, any remaining unsupported claims are surfaced to the user with a clear warning rather than silently dropped.

**Step 8 — Output.** The user sees the alignment score, the resume diff with color-coded claim verdicts (green/yellow/red), the interview prep, and the cover letter draft. The trace tab shows every agent's input, output, latency, and token count.

### 4.2 What the user does next

The user reviews suggestions per-bullet, accepts or rejects each, and exports the final resume. They own the edits. The system is a co-pilot, not an autopilot — a deliberate framing choice that also reduces liability for the bad suggestions any LLM system will occasionally produce.

---

## 5. Agent responsibilities

A short specification per agent. Detailed contracts are out of scope for this doc.

### 5.1 Parser
Converts raw resume into a structured object with citable spans. Uses a local model — structured extraction doesn't need a frontier LLM. Soft-fails if it can't extract meaningful structure and asks the user to paste plain text.

### 5.2 Gap analyst
Compares resume against JD requirements, produces matched/partial/missing report with evidence spans and an alignment score. Mid-tier model. Quality matters because everything downstream depends on it. Falls back to a "soft" analysis if the JD is too vague to extract clear requirements.

### 5.3 Web researcher
Pulls company and role context via search API. Mid-tier model for synthesis. Caches by (company, role) for 24 hours. Surfaces a disambiguation prompt if the company name is ambiguous, rather than guessing.

### 5.4 Tailor
Proposes resume edits grounded in source evidence. Frontier-tier model — this is the highest-leverage agent for quality. If the tailor cannot ground a suggestion in evidence, it marks the suggestion `unsupported` rather than producing it anyway; the critic will catch this regardless.

### 5.5 Interview coach
Generates contextual interview questions and STAR story prompts. Mid-tier model. Degrades gracefully to generic questions if company context is thin.

### 5.6 Critic
Inspects every claim in the tailored resume and cover letter. Classifies each as verified/inferred/unsupported with source spans. Frontier-tier model — false negatives here defeat the purpose of the project. Triggers the revision loop in the tailor when it flags unsupported claims.

---

## 6. Architecture overview

The system has four layers:

**UI layer (Streamlit).** Three tabs: Input (upload and paste), Results (score, diff view, interview prep, cover letter), and Trace (per-agent logs for transparency and debugging). The diff view is the most important UI element — side-by-side original vs. suggested, per-bullet accept/reject, with claim verdicts color-coded green (verified), yellow (inferred), or red (unsupported).

**API layer (FastAPI).** Thin gateway. Exposes endpoints to kick off a run, fetch status or final result, and pull the per-agent execution trace. Analysis is async; the UI polls or uses server-sent events.

**Orchestration layer (LangGraph).** The graph defined in §4. Owns the revision loop, the parallel branches, and the typed state that flows between nodes.

**Agent and tool layer.** Individual agents (Pydantic-typed inputs and outputs) plus external tool adapters: model providers (Ollama, hosted), web search (Tavily/Serper), vector store (Chroma/FAISS).

Model assignment summary:

| Agent | Tier | Rationale |
|---|---|---|
| Parser | Local | Structured extraction; cheap; private |
| Gap analyst | Mid | Quality matters; latency budget tight |
| Researcher | Mid | Synthesis over snippets |
| Tailor | Frontier | Highest-leverage agent for quality |
| Interview coach | Mid | Generation but bounded |
| Critic | Frontier | False negatives are catastrophic |

Two shipped presets: `local-only` (all Ollama) and `hybrid` (Ollama plus hosted for tailor and critic). Both are benchmarked in the eval harness.

---

## 7. Evaluation

This is the part most portfolio projects skip. It is non-optional here.

### 7.1 Eval set construction

Twenty (resume, JD) pairs covering software engineering, data science, product management, design, and marketing — both junior and senior levels. For each pair, manually label the matched requirements, missing requirements, and an expected alignment score range. For critic testing, inject five known fabrications per pair into a "polluted" tailored resume.

### 7.2 Metrics tracked

- **Critic precision and recall** on injected fabrications (primary metric — the project's whole value proposition depends on this)
- **Gap analyst agreement** with manual labels (Jaccard similarity on matched requirements)
- **Tailor groundedness** — percentage of suggestions where source evidence is non-empty and actually supports the claim (sampled human review)
- **Latency** p50 and p95 end-to-end
- **Preset comparison** — same metrics for `local-only` vs. `hybrid` to make the quality/cost tradeoff explicit

### 7.3 Regression harness

The eval set runs on every PR that touches an agent prompt or graph structure. Results posted as a markdown comment on the PR. This is the single highest-value piece of engineering infrastructure in the project — without it, every prompt change is a guess.

---

## 8. Risks and open questions

| Risk | Mitigation |
|---|---|
| Critic produces too many false positives, making output unusable | Tune via eval set; `inferred` middle category absorbs reasonable extrapolations |
| Web research returns stale or wrong company info | Always cite sources in the UI; let users override |
| Local Ollama models too weak for parsing complex resumes | Hybrid preset is the documented recommendation |
| User uploads resumes with PII; concerns about data leaving the machine | `local-only` preset routes nothing to hosted APIs; document this clearly |
| Multi-agent latency stacks up past the 90s budget | Parallel branches in LangGraph; cache web research; consider streaming partial results to UI |
| Scope creep into job scraping or auto-apply | Explicitly out of scope in §1.2; defer to v2 |
| The "agentic" framing oversells a workflow | Be honest in the README: this is a workflow with one genuine agentic loop (critic→tailor revisions), not a fully autonomous system |

**Open questions to resolve before implementation:**

- Do we support multiple JDs at once for compare-and-rank? Leaning no for v1.
- Cover letter: single draft or 2–3 variants with different tones? Leaning variants — low marginal cost, high user value.
- Do we need an "explain this suggestion" follow-up on each edit? Probably yes; cheap to add and improves trust.
- Should the trace tab be visible by default or behind a developer toggle? Probably behind a toggle for non-technical users.

---

## 9. Milestones

| Week | Deliverable |
|---|---|
| 1 | Pydantic contracts; parser and gap analyst working end-to-end on 3 hand-picked pairs; basic Streamlit UI |
| 2 | Tailor and critic with revision loop; eval set built (10 pairs); first metrics |
| 3 | Researcher and interview coach; cover letter; full eval set (20 pairs) |
| 4 | Trace UI; hybrid vs. local benchmarks; README and demo video; polish |

If anything slips, drop cover letter variants and trace UI polish — never the eval harness.

---

## 10. What makes this project worth doing

Most LLM resume tools either silently hallucinate skills onto resumes (getting candidates caught in interviews) or produce generic output that adds nothing. Two design choices distinguish this project from both failure modes:

1. **The critic with source-grounded verdicts**, surfacing fabrications instead of hiding them. The system tells the user when it doesn't have evidence for a claim, rather than dressing the claim up confidently.
2. **A real evaluation harness**, so claims about quality are measured against a labeled set, not asserted in a README.

Everything else — the orchestration, the UI, the agent decomposition — is supporting infrastructure for those two ideas.

---

## 11. V2: Job Discovery

V1 is input-driven — the user brings their own job description. V2 closes the loop by finding jobs for the user based on their resume.

### 11.1 What's added

**Job board search.** Given the parsed resume, query job board APIs (LinkedIn, Indeed, or aggregators like Adzuna) for matching roles. The parsed resume's skills and experience are used to construct the query — the user doesn't have to keyword-search manually.

**Fit pre-screening.** Run a lightweight version of the gap analyst against each search result to produce a quick fit score. This lets the system rank and filter a list of 20–50 postings down to the 5–10 most worth pursuing, before the user commits to a full analysis on any one of them.

**Job alerts.** Monitor saved searches on a schedule and notify the user when new postings appear that match their profile. Useful for candidates in a slow market who want to stay current without checking boards daily.

### 11.2 How it fits into the existing architecture

The job board search and fit pre-screening slot in as a new entry point before the existing flow. The user can either paste a JD (v1 path) or trigger a search (v2 path); once they select a posting to pursue, the rest of the pipeline is unchanged.

```
[Resume] ──► [Job Board Search] ──► [Fit Pre-screening] ──► user picks one
                                                                    │
                                                                    ▼
                                                            (existing v1 flow)
```

The fit pre-screening agent reuses the gap analyst's logic but runs on a truncated budget (fewer tokens, no web research) since it's scoring many postings rather than deeply analyzing one.

### 11.3 Why this is deferred to v2

- Job board APIs require OAuth setup, per-provider rate limits, and terms-of-service review — non-trivial overhead before v1 is even validated.
- Pre-screening quality depends on the gap analyst being reliable first. Building job discovery on top of an unvalidated gap analyst compounds errors.
- The eval harness needs to cover the pre-screening path, which means extending the labeled dataset. This should happen after the v1 eval set is stable.

### 11.4 Non-goals for v2 job discovery

- Auto-applying to jobs remains out of scope. The co-pilot framing is intentional.
- Building or maintaining a proprietary job index. The system queries existing boards, not scrapes and stores postings.
