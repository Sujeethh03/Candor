from candor.models.resume import ParsedResume
from candor.models.jd import ParsedJD
from candor.models.reports import ATSReport
from candor.tools.model_router import ModelRouter


async def run_ats_scanner(resume: ParsedResume, jd: ParsedJD, router: ModelRouter) -> ATSReport:
    jd_keywords = [req.text for req in jd.requirements]
    messages = [
        {
            "role": "system",
            "content": (
                "You are an ATS analyzer. Check the resume for: "
                "missing JD keywords, formatting issues (tables, columns, headers/footers that parse badly), "
                "missing standard sections (Work Experience, Education, Skills). "
                "Return a structured verdict with severity and fix for each issue."
            ),
        },
        {
            "role": "user",
            "content": f"Resume:\n{resume.raw_text}\n\nJD keywords:\n" + "\n".join(jd_keywords),
        },
    ]
    return await router.complete("ats_scanner", messages, response_format=ATSReport)
