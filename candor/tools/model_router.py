from typing import Type
from openai import AsyncOpenAI
from pydantic import BaseModel
from candor.config import get_model, settings


class ModelRouter:
    def __init__(self, preset: str = "default"):
        self.preset = preset
        self._openai = AsyncOpenAI(api_key=settings.openai_api_key)

    async def complete(
        self,
        agent: str,
        messages: list[dict],
        response_format: Type[BaseModel] | None = None,
    ) -> str | BaseModel:
        model = get_model(agent, self.preset)
        if response_format:
            resp = await self._openai.beta.chat.completions.parse(
                model=model,
                messages=messages,
                response_format=response_format,
            )
            return resp.choices[0].message.parsed
        resp = await self._openai.chat.completions.create(model=model, messages=messages)
        return resp.choices[0].message.content
