from candor.models.resume import ParsedResume
from candor.models.jd import ParsedJD
from candor.tools.model_router import ModelRouter


async def run_parser(resume_text: str, jd_text: str, router: ModelRouter) -> tuple[ParsedResume, ParsedJD]:
    resume, jd = await _parse_resume(resume_text, router), await _parse_jd(jd_text, router)
    return resume, jd


async def _parse_resume(text: str, router: ModelRouter) -> ParsedResume:
    messages = [
        {
            "role": "system",
            "content": (
                "Extract the resume into structured spans. Each bullet or sentence is a separate span "
                "with a unique id like 'work_0_bullet_1'. Sections: work, education, skills, summary, contact."
            ),
        },
        {"role": "user", "content": text},
    ]
    result: ParsedResume = await router.complete("parser", messages, response_format=ParsedResume)
    result.raw_text = text
    return result


async def _parse_jd(text: str, router: ModelRouter) -> ParsedJD:
    messages = [
        {
            "role": "system",
            "content": (
                "Extract the job description into typed requirements. "
                "Classify each as skill/experience/credential and must-have/nice-to-have. "
                "Extract the company name and role title."
            ),
        },
        {"role": "user", "content": text},
    ]
    result: ParsedJD = await router.complete("parser", messages, response_format=ParsedJD)
    result.raw_text = text
    return result
