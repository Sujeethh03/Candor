import streamlit as st
import requests
import time

API_BASE = "http://localhost:8000"

st.set_page_config(page_title="Candor", layout="wide")
st.title("Candor — Job-Search Co-Pilot")

tab_input, tab_results, tab_tracker, tab_trace = st.tabs(["Input", "Results", "Tracker", "Trace"])

# ── Input ──────────────────────────────────────────────────────────────────────
with tab_input:
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Your Resume")
        resume_file = st.file_uploader("Upload PDF or DOCX", type=["pdf", "docx"])
        resume_paste = st.text_area("Or paste plain text", height=200)
    with col2:
        st.subheader("Job Description")
        jd_text = st.text_area("Paste job description", height=200)

    preset = st.selectbox("Model preset", ["hybrid", "local-only"])

    if st.button("Analyze →", type="primary"):
        if not (resume_file or resume_paste.strip()) or not jd_text.strip():
            st.error("Please provide both a resume and a job description.")
        else:
            with st.spinner("Running analysis… this takes ~60–90 seconds"):
                if resume_file:
                    files = {"resume": (resume_file.name, resume_file.getvalue(), resume_file.type)}
                else:
                    files = {"resume": ("resume.txt", resume_paste.encode(), "text/plain")}

                resp = requests.post(f"{API_BASE}/analyze", files=files, data={"jd_text": jd_text, "preset": preset})
                run_id = resp.json()["run_id"]
                st.session_state["run_id"] = run_id

                for _ in range(180):
                    time.sleep(1)
                    status = requests.get(f"{API_BASE}/run/{run_id}").json()
                    if status["status"] in ("complete", "error"):
                        st.session_state["result"] = status
                        break

            if st.session_state.get("result", {}).get("status") == "complete":
                st.success("Done! Open the Results tab.")
            else:
                st.error(f"Analysis failed: {st.session_state.get('result', {}).get('error', 'timeout')}")

# ── Results ────────────────────────────────────────────────────────────────────
with tab_results:
    result = st.session_state.get("result")
    if not result or result.get("status") != "complete":
        st.info("Run an analysis in the Input tab to see results.")
    else:
        data = result.get("result", {})

        # ATS
        ats = data.get("ats_report")
        if ats:
            st.subheader("ATS Check")
            verdict = ats.get("verdict", "unknown")
            st.markdown(f"**Verdict:** {'✅ PASS' if verdict == 'pass' else '❌ FAIL'}")
            if ats.get("keyword_gaps"):
                with st.expander(f"Keyword gaps ({len(ats['keyword_gaps'])})"):
                    for gap in ats["keyword_gaps"]:
                        st.write(f"- {gap}")
            if ats.get("formatting_issues"):
                with st.expander("Formatting issues"):
                    for issue in ats["formatting_issues"]:
                        st.write(f"- [{issue.get('severity','').upper()}] {issue.get('issue','')} → {issue.get('fix','')}")

        st.divider()

        # Alignment score
        gap = data.get("gap_report")
        if gap:
            st.subheader("Alignment Score")
            st.metric("Score", f"{gap.get('alignment_score', 0)} / 100")
            st.caption(gap.get("score_rationale", ""))

        st.divider()

        # Resume edits
        tailor = data.get("tailor_suggestions")
        if tailor and tailor.get("suggestions"):
            st.subheader("Resume Edits")
            for i, s in enumerate(tailor["suggestions"]):
                emoji = {"supported": "✓", "unsupported": "✗"}.get(s.get("status", ""), "~")
                with st.expander(f"{emoji} {s.get('span_id', f'Edit {i+1}')}"):
                    c1, c2 = st.columns(2)
                    c1.markdown("**Original**")
                    c1.write(s.get("original", ""))
                    c2.markdown("**Suggested**")
                    c2.write(s.get("proposed", ""))
                    st.caption(f"Rationale: {s.get('rationale', '')}")
                    if s.get("status") == "unsupported":
                        st.warning("⚠ This claim could not be grounded in your resume.")

        st.divider()

        # Interview prep
        interview = data.get("interview_prep")
        if interview and interview.get("questions"):
            st.subheader("Interview Prep")
            buckets: dict[str, list] = {"likely": [], "gap": [], "company": []}
            for q in interview["questions"]:
                buckets.get(q.get("bucket", "likely"), []).append(q)
            t1, t2, t3 = st.tabs(["Likely", "Gap", "Company"])
            for tab, questions in zip([t1, t2, t3], buckets.values()):
                with tab:
                    for q in questions:
                        st.markdown(f"**{q.get('question', '')}**")
                        if q.get("star_prompt"):
                            st.caption(f"STAR: {q['star_prompt']}")

        st.divider()

        # Cover letters
        cover = data.get("cover_letter_drafts")
        if cover and cover.get("variants"):
            st.subheader("Cover Letter")
            tone_tabs = st.tabs([v["tone"].capitalize() for v in cover["variants"]])
            for tab, variant in zip(tone_tabs, cover["variants"]):
                with tab:
                    st.text_area("", value=variant.get("text", ""), height=300, key=f"cl_{variant['tone']}")

        st.divider()

        # Skills gap
        path = data.get("learning_path")
        if path and path.get("resources"):
            st.subheader("Skills Gap Learning Path")
            for r in path["resources"]:
                label = "⚡ Quick win — " if r.get("is_quick_win") else ""
                st.markdown(f"**{r.get('requirement', '')}** — {label}{r.get('resource_name', '')} ({r.get('time_estimate', '')})")
                if r.get("resource_url"):
                    st.caption(r["resource_url"])
                if r.get("project_idea"):
                    st.caption(f"Project: {r['project_idea']}")

        st.divider()

        # Outreach
        outreach = data.get("outreach_drafts")
        if outreach:
            st.subheader("Outreach Drafts")
            c1, c2 = st.columns(2)
            c1.markdown("**Recruiter Email**")
            c1.text_area("", value=outreach.get("recruiter_email", ""), height=150, key="email_out")
            c2.markdown("**LinkedIn DM**")
            c2.text_area("", value=outreach.get("linkedin_dm", ""), height=150, key="linkedin_out")

# ── Tracker ────────────────────────────────────────────────────────────────────
with tab_tracker:
    st.subheader("Application Tracker")
    st.info("Tracker coming in Week 4.")

# ── Trace ──────────────────────────────────────────────────────────────────────
with tab_trace:
    if st.toggle("Show developer trace"):
        run_id = st.session_state.get("run_id")
        if run_id:
            trace = requests.get(f"{API_BASE}/run/{run_id}/trace").json()
            st.json(trace)
        else:
            st.info("Run an analysis first.")
