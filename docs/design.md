# Candor — Product Design Document

**Version:** 0.3  
**Status:** Pre-implementation  
**Last updated:** 2026-05-14

---

## Table of Contents

1. [Overview](#1-overview)
2. [Goals and Success Criteria](#2-goals-and-success-criteria)
3. [Feature Set](#3-feature-set)
4. [Product Flow](#4-product-flow)
5. [System Architecture](#5-system-architecture)
6. [Agent Specifications](#6-agent-specifications)
7. [Tech Stack](#7-tech-stack)
8. [Data Models](#8-data-models)
9. [API Endpoints](#9-api-endpoints)
10. [UI Structure](#10-ui-structure)
11. [Persistence](#11-persistence)
12. [Evaluation](#12-evaluation)
13. [Risks and Open Questions](#13-risks-and-open-questions)
14. [Milestones](#14-milestones)

---

## 1. Overview

Candor is a multi-agent job-search co-pilot. A candidate provides their resume and either pastes a job description or lets Candor find relevant jobs automatically. The system returns a complete application package: an ATS compatibility check, fit analysis, tailored resume edits, interview prep, cover letter variants, a skills gap learning path, and cold outreach drafts — all grounded in the candidate's actual resume with no fabricated claims.

### 1.1 The core differentiator

Most LLM resume tools silently hallucinate skills or experiences onto resumes. Candor's **critic agent** inspects every generated claim and classifies it as verified, inferred, or unsupported — surfacing fabrications instead of hiding them. Claims the system can't ground in your resume are flagged, not polished up and shipped.

### 1.2 What the user gets

| Output | Description |
|---|---|
| ATS report | Keyword gaps, formatting issues, pass/fail verdict before human review |
| Fit analysis | Matched, partially matched, and missing requirements with evidence spans |
| Alignment score | Semantic score (0–100) with rationale, not a naive keyword count |
| Resume edits | Suggested diffs per bullet, source-grounded, accept/reject per item |
| Interview prep | Likely questions, gap questions, company-specific questions, STAR story prompts |
| Cover letter | 3 tone variants (confident, collaborative, concise), each with cited evidence |
| Skills gap path | For each missing requirement, a specific course, cert, or project recommendation |
| Outreach drafts | Cold email/LinkedIn DM to a recruiter or hiring manager at the target company |
| Application tracker | Pipeline view (Saved → Applied → Interview → Offer) with follow-up reminders |

### 1.3 Non-goals (v1)

- Auto-applying to jobs
- Mock interview with voice/video
- Salary negotiation guidance
- Multi-candidate comparison
- Mobile app

---

## 2. Goals and Success Criteria

### 2.1 Product goals

- A candidate can go from resume + job search to a complete application package in under 120 seconds.
- Every claim in the tailored resume is traceable to a span in the original resume, or flagged.
- Interview questions and cover letter content feel specific to the candidate, not generic to the role.
- The application tracker keeps candidates organized across multiple active applications.

### 2.2 Engineering goals

- All inter-agent messages are Pydantic-typed and logged.
- The critic's precision and recall on hallucinated claims are measured on a labeled eval set.
- Model choice is configurable per agent so cost/quality tradeoffs are explicit.
- Every PR that touches a prompt or graph node runs the eval harness automatically.

### 2.3 Success metrics

| Metric | Target |
|---|---|
| Critic precision on injected fabrications | ≥ 0.85 |
| Critic recall on injected fabrications | ≥ 0.75 |
| ATS scanner keyword recall vs. manual audit | ≥ 0.90 |
| End-to-end latency p50 (analysis pipeline) | ≤ 90s |
| End-to-end latency p95 | ≤ 150s |
| User "would use again" on pilot set (n=10) | ≥ 7/10 |

---

## 3. Feature Set

### 3.1 Job Discovery

Given a parsed resume, Candor queries job board APIs (Indeed, LinkedIn, or Adzuna) and returns a ranked list of matching postings. Each posting gets a lightweight fit pre-score from the gap analyst before the user selects one for full analysis. Users can also save searches and receive alerts when new matching roles appear.

This replaces the v1 requirement for the user to paste a JD manually. Both paths remain supported — paste a JD directly, or discover via search.

### 3.2 ATS Scanner

Before the gap analyst runs, the ATS scanner checks whether the resume will survive automated filtering:

- **Keyword coverage** — which JD keywords are present/missing in the resume
- **Formatting issues** — tables, multi-column layouts, headers/footers, non-standard fonts that parse badly in most ATS systems
- **File format warning** — DOCX parses better than PDF in most ATS; surfaced if relevant
- **Section detection** — are Work Experience, Education, and Skills clearly labeled

Output: a pass/fail verdict with an itemized list of fixable issues, prioritized by impact.

### 3.3 Resume Tailoring with Critic Loop

The tailor proposes edits per bullet, each with a rationale and source evidence spans from the original resume. The critic inspects every claim and classifies it:

- **Verified** — directly grounded in a resume span
- **Inferred** — a reasonable extrapolation (e.g. "distributed systems experience" when resume mentions Kafka and Cassandra)
- **Unsupported** — not grounded; potentially fabricated

If any claim is unsupported, the graph routes back to the tailor with the flagged spans. After 2 retries, remaining unsupported claims surface to the user with a red warning rather than being silently dropped.

### 3.4 Interview Prep

Three buckets of questions, each grounded in real data:

- **Likely questions** — drawn from the JD requirements
- **Gap questions** — probing the candidate's missing or weak areas, as identified by the gap analyst
- **Company-specific questions** — drawn from the web researcher's findings (recent news, tech strategy, team priorities)

Each question includes a STAR story prompt using specific experiences from the candidate's resume.

### 3.5 Cover Letter Variants

Three cover letter drafts with different tones, each citing specific resume evidence for every claim:

- **Confident** — direct, achievement-led, suitable for competitive roles
- **Collaborative** — culture-fit focused, suitable for team-oriented or mission-driven orgs
- **Concise** — 3 short paragraphs, suitable for busy hiring managers or senior roles

The critic applies to cover letter claims with the same verified/inferred/unsupported logic.

### 3.6 Skills Gap Learning Path

For each requirement flagged as missing by the gap analyst, the system surfaces a concrete path to address it:

- Specific course or certification (Coursera, Udemy, official docs)
- Estimated time investment
- A portfolio project idea that would demonstrate the skill
- Whether it's a "quick win" (addressable in weeks) or a "long-term investment"

### 3.7 Cold Outreach Drafts

Two outreach templates per application:

- **Recruiter email** — short, specific to the role, references the company's recent activity from the web researcher
- **LinkedIn DM** — even shorter, designed for a hiring manager or team lead

Both are grounded in the candidate's actual experience. The critic checks these too.

### 3.8 Application Tracker

A persistent pipeline per candidate:

```
Saved → Applied → Phone Screen → Interview → Offer → Closed
```

Each application stores:
- The tailored resume version used
- The cover letter variant selected
- Follow-up reminder dates
- Notes field
- Status history with timestamps

---

## 4. Product Flow

### 4.1 Top-level flow

```
┌─────────────────────────────────────────────────────────┐
│                        USER INPUT                        │
│                                                         │
│   Resume (PDF / DOCX / paste)                           │
│   + either:                                             │
│     (A) Paste a job description directly                │
│     (B) Search for jobs → pick one from ranked list     │
│                                                         │
│   Model preset: local-only | hybrid                     │
└───────────────────────────┬─────────────────────────────┘
                            │
                            ▼
              ┌─────────────────────────┐
              │      PARSER AGENT       │
              │                         │
              │ Resume → structured     │
              │ spans (contact, work,   │
              │ education, skills)      │
              │                         │
              │ JD → typed requirements │
              │ (must-have / nice-to-   │
              │ have, skill / exp /     │
              │ credential)             │
              └────────────┬────────────┘
                           │
              ┌────────────▼────────────┐
              │      ATS SCANNER        │
              │                         │
              │ Keyword coverage        │
              │ Formatting issues       │
              │ Section detection       │
              │ File format warning     │
              │                         │
              │ → Pass / Fail + issues  │
              └────────────┬────────────┘
                           │
           ┌───────────────┴───────────────┐
           │           (parallel)          │
           ▼                               ▼
  ┌─────────────────┐            ┌──────────────────┐
  │   GAP ANALYST   │            │  WEB RESEARCHER  │
  │                 │            │                  │
  │ Matched reqs    │            │ Company context  │
  │ Partial matches │            │ Tech stack       │
  │ Missing reqs    │            │ Culture signals  │
  │ Alignment score │            │ Recent news      │
  │ Evidence spans  │            │ Cached 24h       │
  └────────┬────────┘            └────────┬─────────┘
           └───────────────┬───────────────┘
                           │
                           ▼
              ┌────────────────────────┐
              │      TAILOR AGENT      │◄──────────────┐
              │                        │               │
              │ Edit suggestions with  │               │ retry
              │ source evidence spans  │               │ (max 2x)
              │ Rationale per bullet   │               │
              └────────────┬───────────┘               │
                           │                           │
        ┌──────────────────┼──────────────────┐        │
        │                  │                  │        │
        ▼                  ▼                  ▼        │
┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│   INTERVIEW  │  │ COVER LETTER │  │   OUTREACH   │  │
│    COACH     │  │   AGENT      │  │   DRAFTER    │  │
│              │  │              │  │              │  │
│ Likely Qs    │  │ 3 tone       │  │ Recruiter    │  │
│ Gap Qs       │  │ variants     │  │ email        │  │
│ Company Qs   │  │ Cited claims │  │ LinkedIn DM  │  │
│ STAR prompts │  │              │  │              │  │
└──────┬───────┘  └──────┬───────┘  └──────┬───────┘  │
       └─────────────────┼─────────────────┘          │
                         │                             │
                         ▼                             │
            ┌────────────────────────┐                 │
            │    SKILLS GAP ADVISOR  │                 │
            │                        │                 │
            │ Course recommendations │                 │
            │ Project ideas          │                 │
            │ Time estimates         │                 │
            └────────────┬───────────┘                 │
                         │                             │
                         ▼                             │
            ┌────────────────────────┐                 │
            │     CRITIC AGENT       │─────────────────┘
            │                        │
            │ Per-claim verdict:     │
            │ ✓ Verified             │
            │ ~ Inferred             │
            │ ✗ Unsupported          │
            │                        │
            │ Applies to: resume,    │
            │ cover letter, outreach │
            └────────────┬───────────┘
                         │
                         ▼
            ┌────────────────────────┐
            │        OUTPUT          │
            │                        │
            │ ATS report             │
            │ Resume diff (R/Y/G)    │
            │ Interview prep         │
            │ Cover letter x3        │
            │ Skills gap path        │
            │ Outreach drafts        │
            │ Trace tab              │
            └────────────┬───────────┘
                         │
                         ▼
            ┌────────────────────────┐
            │   APPLICATION TRACKER  │
            │                        │
            │ Save to pipeline       │
            │ Set follow-up date     │
            │ Track status           │
            └────────────────────────┘
```

### 4.2 Job Discovery flow (path B)

```
User enters: job title + location (optional filters)
         │
         ▼
  [Job Search Agent]
  Queries job board APIs
  Returns 20–50 raw postings
         │
         ▼
  [Fit Pre-screener]  (lightweight gap analyst)
  Scores each posting against parsed resume
  Ranks by fit score
  Returns top 10 with scores
         │
         ▼
  User picks one posting
         │
         ▼
  (continues into main analysis pipeline)
```

### 4.3 Critic revision loop detail

```
Tailor output
     │
     ▼
Critic inspects all claims
     │
     ├─── All verified/inferred? ──► pass to output
     │
     └─── Any unsupported?
               │
               ▼
         retry count < 2?
               │
         yes ──┤──► route back to Tailor with flagged spans
               │
         no ───┤──► surface unsupported claims to user
                    with red warning label
                    (do not silently drop)
```

---

## 5. System Architecture

### 5.1 System layers

```
┌──────────────────────────────────────────────────────────────┐
│                        UI LAYER (Streamlit)                   │
│                                                              │
│  Tab 1: Input          Tab 2: Results         Tab 3: Trace   │
│  ─────────────         ──────────────         ───────────    │
│  Resume upload         ATS report             Per-agent      │
│  JD paste / search     Alignment score        input/output   │
│  Model preset          Resume diff            Latency        │
│  Job tracker link      Interview prep         Token count    │
│                        Cover letters          Prompt text    │
│                        Skills gap path                       │
│                        Outreach drafts                       │
│                        Save to tracker                       │
└──────────────────────────────┬───────────────────────────────┘
                               │ HTTP (polling / SSE)
┌──────────────────────────────▼───────────────────────────────┐
│                       API LAYER (FastAPI)                     │
│                                                              │
│  POST /analyze          kick off a run                       │
│  GET  /run/{id}         poll status or fetch result          │
│  GET  /run/{id}/trace   per-agent execution log              │
│  POST /search           job discovery                        │
│  GET  /tracker          list saved applications              │
│  POST /tracker          save application                     │
│  PATCH /tracker/{id}    update status / notes                │
└──────────────────────────────┬───────────────────────────────┘
                               │
┌──────────────────────────────▼───────────────────────────────┐
│                  ORCHESTRATION LAYER (LangGraph)              │
│                                                              │
│  Graph state: typed Pydantic object                          │
│  Nodes: one per agent                                        │
│  Edges: sequential, parallel, conditional (critic loop)      │
│  Checkpointing: sqlite for resume/recovery                   │
└──────────────────────────────┬───────────────────────────────┘
                               │
┌──────────────────────────────▼───────────────────────────────┐
│              AGENT + TOOL LAYER                               │
│                                                              │
│  Agents (Pydantic in/out):                                   │
│  Parser │ ATS Scanner │ Gap Analyst │ Web Researcher          │
│  Tailor │ Interview Coach │ Cover Letter │ Outreach Drafter   │
│  Skills Gap Advisor │ Critic │ Job Search │ Fit Pre-screener  │
│                                                              │
│  Tool adapters:                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────┐ │
│  │ Model router │  │  Web search  │  │   Vector store     │ │
│  │ Ollama       │  │  Tavily /    │  │   Chroma / FAISS   │ │
│  │ Hosted API   │  │  Serper      │  │   (resume spans)   │ │
│  └──────────────┘  └──────────────┘  └────────────────────┘ │
│  ┌──────────────┐  ┌──────────────┐                         │
│  │  Job board   │  │  SQLite DB   │                         │
│  │  APIs        │  │  (tracker)   │                         │
│  └──────────────┘  └──────────────┘                         │
└──────────────────────────────────────────────────────────────┘
```

### 5.2 Agent model assignment

All hosted inference uses the OpenAI API. Three model tiers:

- **Local** — Ollama (Llama 3.1 8B). Used on the `local-only` preset and for cheap/fast structured tasks in `hybrid`.
- **Mid** — `gpt-4o-mini`. Fast, cheap, sufficient for bounded generation and synthesis tasks.
- **Frontier** — `gpt-4o`. Best quality for the two highest-stakes agents: tailor and critic.

| Agent | Model | Rationale |
|---|---|---|
| Parser | Llama 3.1 8B (Ollama) | Structured extraction; cheap; no PII leaves machine |
| ATS Scanner | Llama 3.1 8B (Ollama) | Rule-based + keyword matching; no frontier needed |
| Gap Analyst | gpt-4o-mini | Quality matters; everything downstream depends on it |
| Web Researcher | gpt-4o-mini | Synthesis over snippets; bounded scope |
| Tailor | gpt-4o | Highest-leverage agent; quality directly visible to user |
| Interview Coach | gpt-4o-mini | Generation but well-bounded task |
| Cover Letter | gpt-4o-mini | Template-guided; gpt-4o-mini sufficient |
| Outreach Drafter | gpt-4o-mini | Short output; gpt-4o-mini sufficient |
| Skills Gap Advisor | gpt-4o-mini | Retrieval + recommendation |
| Critic | gpt-4o | False negatives defeat the product's core value |
| Job Search | None (API calls only) | No LLM needed; pure job board API calls |
| Fit Pre-screener | Llama 3.1 8B (Ollama) | Runs 10–50x per search; must be fast and free |

### 5.3 Model presets

| Preset | Local agents | OpenAI agents |
|---|---|---|
| `local-only` | All | None (privacy default — no data leaves the machine) |
| `hybrid` (default) | Parser, ATS, Job Search, Fit Pre-screener | Gap Analyst, Tailor, Critic, and all other mid/frontier agents |

Both presets are benchmarked in the eval harness with identical metrics.

---

## 6. Agent Specifications

### 6.1 Parser
- **Input:** raw resume text or file bytes, raw JD text
- **Output:** `ParsedResume` (contact, work history, education, skills, each bullet as a citable span with ID), `ParsedJD` (requirements list with type and priority)
- **Behavior:** soft-fails if structure is unclear; asks user to paste plain text rather than returning garbage
- **Model:** local

### 6.2 ATS Scanner
- **Input:** `ParsedResume`, `ParsedJD`
- **Output:** `ATSReport` (verdict: pass/fail, keyword_gaps: list, formatting_issues: list, section_issues: list, severity per item)
- **Behavior:** runs before gap analyst; issues are prioritized by impact on ATS pass rate
- **Model:** local

### 6.3 Gap Analyst
- **Input:** `ParsedResume`, `ParsedJD`
- **Output:** `GapReport` (matched: list with evidence spans, partial: list, missing: list, alignment_score: 0–100 with rationale)
- **Behavior:** falls back to soft analysis if JD is too vague; evidence spans cite specific resume bullet IDs
- **Model:** mid

### 6.4 Web Researcher
- **Input:** company name, role title
- **Output:** `CompanyContext` (news: list, tech_stack: list, culture_signals: list, sources: list)
- **Behavior:** caches by (company, role) for 24 hours; surfaces disambiguation prompt if company name is ambiguous
- **Model:** mid

### 6.5 Tailor
- **Input:** `ParsedResume`, `ParsedJD`, `GapReport`, `CompanyContext`, optional `CriticFlags`
- **Output:** `TailorSuggestions` (list of edits, each with: span_id, original, proposed, rationale, evidence_span_ids, status: supported/unsupported)
- **Behavior:** marks suggestions `unsupported` internally rather than producing ungrounded claims; critic will catch anyway
- **Model:** gpt-4o

### 6.6 Interview Coach
- **Input:** `ParsedJD`, `GapReport`, `CompanyContext`, `ParsedResume`
- **Output:** `InterviewPrep` (likely_questions, gap_questions, company_questions, star_prompts — each with context and grounding)
- **Behavior:** degrades to generic questions if company context is thin; never invents experiences for STAR prompts
- **Model:** mid

### 6.7 Cover Letter Agent
- **Input:** `ParsedResume`, `ParsedJD`, `GapReport`, `CompanyContext`
- **Output:** `CoverLetterDrafts` (confident, collaborative, concise — each with inline evidence citations)
- **Behavior:** each paragraph cites the resume span it draws from; critic applies to all three variants
- **Model:** mid

### 6.8 Outreach Drafter
- **Input:** `ParsedResume`, `CompanyContext`, role title
- **Output:** `OutreachDrafts` (recruiter_email, linkedin_dm — each under 150 words, with evidence citations)
- **Behavior:** references specific company context (recent news, known tech stack) to avoid generic templates
- **Model:** mid

### 6.9 Skills Gap Advisor
- **Input:** `GapReport` (missing requirements only)
- **Output:** `LearningPath` (list of: requirement, resource_name, resource_url, time_estimate, project_idea, is_quick_win)
- **Behavior:** surfaces only well-known, current resources; does not hallucinate courses
- **Model:** mid

### 6.10 Critic
- **Input:** `TailorSuggestions`, `CoverLetterDrafts`, `OutreachDrafts`, `ParsedResume` (as vector store)
- **Output:** `CriticReport` (per-claim verdict: verified/inferred/unsupported, evidence span, confidence)
- **Behavior:** retrieves top-k resume spans per claim via vector store; triggers revision loop on any unsupported claim; after 2 retries surfaces warnings to user
- **Model:** gpt-4o

### 6.11 Job Search Agent
- **Input:** parsed resume skills summary, optional filters (location, seniority, remote)
- **Output:** `JobSearchResults` (list of: title, company, location, jd_snippet, url, source)
- **Behavior:** queries job board APIs; no LLM call needed; deduplicates across sources
- **Model:** none (API calls only)

### 6.12 Fit Pre-screener
- **Input:** `ParsedResume`, list of `JobSearchResults`
- **Output:** `RankedJobList` (each job with: fit_score 0–100, top_matches: list, top_gaps: list)
- **Behavior:** lightweight gap analyst; skips web research and vector store; runs fast across many postings
- **Model:** local

---

## 7. Tech Stack

| Layer | Technology | Rationale |
|---|---|---|
| Orchestration | LangGraph | Native support for conditional edges (critic loop) and parallel branches (gap analyst + researcher). Explicit typed state. |
| Data contracts | Pydantic v2 | Runtime validation at every agent boundary. Free JSON schema generation doubles as LLM structured-output target. |
| Local model serving | Ollama (Llama 3.1 8B) | Privacy default; PII never leaves machine on `local-only` preset. Used for parser, ATS scanner, and fit pre-screener. |
| Hosted model API | OpenAI API (`gpt-4o`, `gpt-4o-mini`) | `gpt-4o` for tailor and critic (highest-stakes agents); `gpt-4o-mini` for all mid-tier agents. Wrapped behind a thin interface so the model is swappable per agent via config. |
| Web search | Tavily (primary) / Serper (fallback) | Tavily returns clean LLM-ready snippets. Serper is cheaper for high-volume use. Adapter pattern. |
| Vector store | Chroma (dev) / FAISS (prod) | In-session, in-memory resume indexing for critic lookups. No cross-session corpus in v1; no hosted DB needed. |
| API layer | FastAPI | Async-first; Pydantic integration; native SSE for streaming partial results to UI; free OpenAPI docs. |
| UI | Streamlit | Fast to build; supports diff view and trace tab without a frontend build pipeline. Right tool for a portfolio project. |
| Persistence | SQLite (via SQLAlchemy) | Application tracker; run history; cache for web research. Zero-infra for v1. Swap to Postgres if multi-user. |
| Language | Python 3.11+ | LangGraph, Pydantic, Ollama, and all LLM tooling are Python-first. |

---

## 8. Data Models

Key Pydantic models. These are the typed contracts flowing between agents.

```python
class ResumeSpan(BaseModel):
    id: str                   # stable ID, e.g. "work_0_bullet_2"
    section: str              # "work" | "education" | "skills" | "summary"
    text: str
    metadata: dict            # company, role, dates if applicable

class ParsedResume(BaseModel):
    spans: list[ResumeSpan]
    contact: dict
    raw_text: str

class JDRequirement(BaseModel):
    id: str
    text: str
    type: Literal["skill", "experience", "credential"]
    priority: Literal["must-have", "nice-to-have"]

class ParsedJD(BaseModel):
    requirements: list[JDRequirement]
    company: str
    role_title: str
    raw_text: str

class ATSReport(BaseModel):
    verdict: Literal["pass", "fail"]
    keyword_gaps: list[str]
    formatting_issues: list[dict]   # {issue, severity, fix}
    section_issues: list[str]

class GapMatch(BaseModel):
    requirement_id: str
    status: Literal["matched", "partial", "missing"]
    evidence_span_ids: list[str]
    note: str

class GapReport(BaseModel):
    matches: list[GapMatch]
    alignment_score: int            # 0–100
    score_rationale: str

class EditSuggestion(BaseModel):
    span_id: str
    original: str
    proposed: str
    rationale: str
    evidence_span_ids: list[str]
    status: Literal["supported", "unsupported"]

class ClaimVerdict(BaseModel):
    claim_text: str
    verdict: Literal["verified", "inferred", "unsupported"]
    evidence_span_id: str | None
    confidence: float

class CriticReport(BaseModel):
    verdicts: list[ClaimVerdict]
    unsupported_count: int
    retry_count: int

class Application(BaseModel):
    id: str
    created_at: datetime
    company: str
    role_title: str
    jd_url: str | None
    status: Literal["saved", "applied", "phone_screen", "interview", "offer", "closed"]
    resume_version_id: str
    cover_letter_variant: Literal["confident", "collaborative", "concise"] | None
    follow_up_date: date | None
    notes: str
    status_history: list[dict]
```

---

## 9. API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/analyze` | Start analysis run. Body: resume file + JD text + preset. Returns `run_id`. |
| `GET` | `/run/{run_id}` | Poll run status or fetch final result when complete. |
| `GET` | `/run/{run_id}/trace` | Per-agent logs: input, output, latency, token count, prompt text. |
| `POST` | `/search` | Job discovery. Body: resume summary + optional filters. Returns ranked job list. |
| `GET` | `/tracker` | List all saved applications for the session. |
| `POST` | `/tracker` | Save a new application to the tracker. |
| `PATCH` | `/tracker/{app_id}` | Update status, follow-up date, or notes. |
| `DELETE` | `/tracker/{app_id}` | Remove application from tracker. |

All analysis endpoints are async. Clients poll `/run/{id}` or subscribe to server-sent events for streaming partial results.

---

## 10. UI Structure

### 10.1 Tabs

```
┌──────────────────────────────────────────────────────────────┐
│  CANDOR                                    [Model preset ▼]  │
├──────────┬───────────────┬──────────────────┬────────────────┤
│  INPUT   │    RESULTS    │  TRACKER         │  TRACE         │
└──────────┴───────────────┴──────────────────┴────────────────┘
```

### 10.2 Input tab

```
┌─────────────────────────────────────────────────┐
│  Your Resume                                    │
│  [ Upload PDF / DOCX ]  or  [ Paste text ]      │
├─────────────────────────────────────────────────┤
│  Job Description                                │
│  ○ Search for jobs   ● Paste JD                 │
│                                                 │
│  [  Search: job title + location  ] [Search]    │
│  ── or ──                                       │
│  [ Paste job description here... ]              │
├─────────────────────────────────────────────────┤
│  [ Analyze →  ]                                 │
└─────────────────────────────────────────────────┘
```

### 10.3 Results tab

```
┌─────────────────────────────────────────────────┐
│  ATS Check        ● PASS  /  ✗ FAIL             │
│  [expand for issues]                            │
├─────────────────────────────────────────────────┤
│  Alignment Score   72 / 100                     │
│  [rationale text]                               │
├─────────────────────────────────────────────────┤
│  Resume Edits                  [Accept All]     │
│  ─────────────────────────────────────────────  │
│  ● Work / Company A / Bullet 2                  │
│  Original:   Led backend migration...           │
│  Suggested:  Architected and led migration...   │
│  Verdict:    ✓ Verified  [Accept] [Reject]      │
│                                                 │
│  ● Work / Company A / Bullet 4                  │
│  Original:   Worked on data pipelines...        │
│  Suggested:  Designed real-time pipelines...    │
│  Verdict:    ~ Inferred  [Accept] [Reject]      │
├─────────────────────────────────────────────────┤
│  Interview Prep                                 │
│  [Likely] [Gap] [Company]                       │
│  Q1: Tell me about a time you...                │
│  STAR prompt: Use your experience at [Company]  │
├─────────────────────────────────────────────────┤
│  Cover Letter   [Confident] [Collaborative] [Concise] │
│  [editable text area]                           │
├─────────────────────────────────────────────────┤
│  Skills Gap Path                                │
│  ✗ Kubernetes — "Docker to K8s" (Udemy, 8h)    │
│  ✗ System Design — "Designing Data-Intensive    │
│    Applications" (book, 3 weeks)               │
├─────────────────────────────────────────────────┤
│  Outreach Drafts                                │
│  [Recruiter Email]  [LinkedIn DM]               │
│  [editable text area]                           │
├─────────────────────────────────────────────────┤
│  [ Save to Tracker → ]                          │
└─────────────────────────────────────────────────┘
```

### 10.4 Tracker tab

```
┌─────────────────────────────────────────────────┐
│  Applications                  [+ Add manually] │
│                                                 │
│  ● Stripe — Software Engineer                   │
│    Applied 2026-05-10  │  Status: Interview      │
│    Follow-up: 2026-05-17  [Set reminder]        │
│    [View analysis]  [Update status ▼]  [Notes]  │
│                                                 │
│  ○ Anthropic — ML Engineer                      │
│    Applied 2026-05-12  │  Status: Applied        │
│    [View analysis]  [Update status ▼]  [Notes]  │
└─────────────────────────────────────────────────┘
```

### 10.5 Trace tab (developer toggle, hidden by default)

```
┌─────────────────────────────────────────────────┐
│  Run ID: abc123   Total: 67s   Tokens: 14,200   │
│                                                 │
│  ▶ Parser          0.8s    312 tokens           │
│  ▶ ATS Scanner     1.2s    480 tokens           │
│  ▶ Gap Analyst     8.4s   2,100 tokens  [expand]│
│  ▶ Web Researcher  12.1s  1,840 tokens  [expand]│
│  ▶ Tailor          22.3s  4,200 tokens  [expand]│
│  ▶ Critic          11.2s  3,100 tokens  [expand]│
│    └─ retry 1      9.8s   2,800 tokens          │
│  ▶ Interview Coach  5.4s  1,900 tokens  [expand]│
│  ▶ Cover Letter     4.2s  1,440 tokens  [expand]│
│  ▶ Outreach         2.1s    820 tokens  [expand]│
│  ▶ Skills Advisor   2.6s    908 tokens  [expand]│
└─────────────────────────────────────────────────┘
```

---

## 11. Persistence

SQLite via SQLAlchemy for v1. Three tables:

**`runs`** — one row per analysis run  
`id, created_at, resume_hash, jd_text, preset, status, result_json, trace_json, latency_ms`

**`applications`** — application tracker  
`id, created_at, run_id (FK), company, role_title, jd_url, status, resume_version_id, cover_letter_variant, follow_up_date, notes, status_history_json`

**`search_cache`** — web researcher results  
`id, company, role_title, result_json, cached_at` (TTL 24h enforced in application layer)

Resume files are stored on disk (hashed by content) and referenced by hash. No raw resume text persisted in the DB — only the structured parsed output and the hash pointer.

---

## 12. Evaluation

### 12.1 Eval set

20 (resume, JD) pairs across software engineering, data science, product management, design, and marketing. Both junior and senior levels. For each pair:

- Manual labels for matched/partial/missing requirements
- Expected alignment score range (±10)
- 5 injected fabrications in a "polluted" tailored resume for critic testing

### 12.2 Metrics

| Metric | Description | Target |
|---|---|---|
| Critic precision | Of flagged claims, % that are actual fabrications | ≥ 0.85 |
| Critic recall | Of injected fabrications, % that are caught | ≥ 0.75 |
| ATS keyword recall | Of manually audited keyword gaps, % that ATS scanner finds | ≥ 0.90 |
| Gap analyst agreement | Jaccard similarity vs. manual labels on matched requirements | ≥ 0.80 |
| Tailor groundedness | % of suggestions where evidence spans actually support the claim (sampled) | ≥ 0.90 |
| Latency p50 | End-to-end, hybrid preset | ≤ 90s |
| Latency p95 | End-to-end, hybrid preset | ≤ 150s |

### 12.3 Regression harness

Every PR that touches an agent prompt or graph structure triggers the eval harness. Results posted as a markdown comment on the PR with metric deltas vs. baseline. A PR that drops critic recall below 0.75 is blocked from merge.

---

## 13. Risks and Open Questions

| Risk | Mitigation |
|---|---|
| Critic false positive rate makes output annoying | Tune via eval; `inferred` middle category absorbs reasonable extrapolations |
| Job board APIs change or rate-limit aggressively | Adapter pattern; swap sources without touching agent logic |
| Web researcher returns stale or wrong company info | Always cite sources in UI; users can override |
| Local Ollama models too weak for complex resumes | `hybrid` preset is the documented recommendation |
| PII in resumes | `local-only` preset sends nothing to hosted APIs; documented clearly |
| Latency stacks past 150s | Parallel branches in LangGraph; cache web research; stream partial results via SSE |
| SQLite bottlenecks under concurrent users | Acceptable for v1 solo use; migrate to Postgres for multi-user |
| Skills gap resources go stale | Source from well-maintained aggregators (Coursera, official docs); note resource dates |

**Open questions:**

- Should job alerts use polling (cron) or webhook subscriptions where available?
- Cover letter: allow user to edit inline before saving, or export to DOCX first?
- Should the trace tab be accessible to all users or behind a `?debug=true` URL param?
- How long to retain run history in SQLite before pruning?

---

## 14. Milestones

| Week | Deliverable |
|---|---|
| 1 | Pydantic contracts for all agents; parser + ATS scanner + gap analyst working end-to-end on 3 hand-picked pairs; basic Streamlit UI (input + results stub) |
| 2 | Web researcher; tailor + critic with revision loop; eval set (10 pairs); first critic metrics |
| 3 | Interview coach; cover letter (3 variants); outreach drafter; skills gap advisor |
| 4 | Job search agent + fit pre-screener; application tracker (SQLite + Streamlit tracker tab) |
| 5 | Full eval set (20 pairs); hybrid vs. local-only benchmarks; trace tab; SSE streaming |
| 6 | Polish, README, demo video, eval harness on CI |

**If anything slips:** drop outreach drafter and skills gap advisor before dropping the eval harness or the critic loop. Quality and measurability are non-negotiable.
