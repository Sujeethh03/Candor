from typing import Type
from openai import AsyncOpenAI
from pydantic import BaseModel
from candor.config import get_model, settings


class ModelRouter:
    def __init__(self, preset: str = "hybrid"):
        self.preset = preset
        self._openai = AsyncOpenAI(api_key=settings.openai_api_key)

    async def complete(
        self,
        agent: str,
        messages: list[dict],
        response_format: Type[BaseModel] | None = None,
    ) -> str | BaseModel:
        model = get_model(agent, self.preset)
        if model.startswith("gpt"):
            return await self._openai_complete(model, messages, response_format)
        return await self._ollama_complete(model, messages, response_format)

    async def _openai_complete(
        self,
        model: str,
        messages: list[dict],
        response_format: Type[BaseModel] | None,
    ) -> str | BaseModel:
        if response_format:
            resp = await self._openai.beta.chat.completions.parse(
                model=model,
                messages=messages,
                response_format=response_format,
            )
            return resp.choices[0].message.parsed
        resp = await self._openai.chat.completions.create(model=model, messages=messages)
        return resp.choices[0].message.content

    async def _ollama_complete(
        self,
        model: str,
        messages: list[dict],
        response_format: Type[BaseModel] | None,
    ) -> str | BaseModel:
        import ollama
        client = ollama.AsyncClient(host=settings.ollama_host)
        if response_format:
            resp = await client.chat(
                model=model,
                messages=messages,
                format=response_format.model_json_schema(),
            )
            return response_format.model_validate_json(resp.message.content)
        resp = await client.chat(model=model, messages=messages)
        return resp.message.content
