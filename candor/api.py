import uuid
import asyncio
from datetime import datetime
from typing import Any

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from candor.graph import compiled_graph, CandorState
from candor.tools.document_parser import extract_text

app = FastAPI(title="Candor API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_runs: dict[str, dict] = {}


class RunStatus(BaseModel):
    run_id: str
    status: str  # pending | running | complete | error
    result: Any | None = None
    error: str | None = None
    created_at: str


@app.post("/analyze")
async def analyze(
    resume: UploadFile = File(...),
    jd_text: str = Form(...),
    preset: str = Form(default="hybrid"),
):
    run_id = str(uuid.uuid4())
    resume_bytes = await resume.read()
    resume_text = extract_text(resume_bytes, resume.filename or "resume.txt")

    _runs[run_id] = {
        "status": "running",
        "result": None,
        "error": None,
        "created_at": datetime.utcnow().isoformat(),
    }
    asyncio.create_task(_run_graph(run_id, resume_text, jd_text, preset))
    return {"run_id": run_id}


@app.get("/run/{run_id}", response_model=RunStatus)
async def get_run(run_id: str):
    if run_id not in _runs:
        raise HTTPException(status_code=404, detail="Run not found")
    return RunStatus(run_id=run_id, **_runs[run_id])


@app.get("/run/{run_id}/trace")
async def get_trace(run_id: str):
    if run_id not in _runs:
        raise HTTPException(status_code=404, detail="Run not found")
    return _runs[run_id].get("trace", {})


async def _run_graph(run_id: str, resume_text: str, jd_text: str, preset: str) -> None:
    try:
        initial_state: CandorState = {
            "resume_text": resume_text,
            "jd_text": jd_text,
            "preset": preset,
            "run_id": run_id,
            "parsed_resume": None,
            "parsed_jd": None,
            "ats_report": None,
            "gap_report": None,
            "company_context": None,
            "tailor_suggestions": None,
            "interview_prep": None,
            "cover_letter_drafts": None,
            "outreach_drafts": None,
            "learning_path": None,
            "critic_report": None,
            "critic_flags": [],
            "retry_count": 0,
            "errors": [],
        }
        final_state = await compiled_graph.ainvoke(initial_state)
        _runs[run_id]["status"] = "complete"
        _runs[run_id]["result"] = final_state
    except Exception as e:
        _runs[run_id]["status"] = "error"
        _runs[run_id]["error"] = str(e)
