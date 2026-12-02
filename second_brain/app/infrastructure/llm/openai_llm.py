from collections.abc import Iterator
from typing import Any, Optional, Type

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app.domain.ports import LLMPort


class OpenAILLM(LLMPort):
    def __init__(self, api_key: str, model: str = "gpt-4o-mini", temperature: float = 0.2):
        self._llm = ChatOpenAI(
            api_key=api_key or None,
            model=model,
            temperature=temperature,
        )

    def _messages(self, prompt: str, system: Optional[str] = None) -> list:
        messages = []
        if system:
            messages.append(SystemMessage(content=system))
        messages.append(HumanMessage(content=prompt))
        return messages

    def complete(self, prompt: str, system: Optional[str] = None) -> str:
        response = self._llm.invoke(self._messages(prompt, system))
        return str(response.content)

    def complete_structured(
        self, prompt: str, schema: Type[BaseModel], system: Optional[str] = None
    ) -> Any:
        structured = self._llm.with_structured_output(schema)
        return structured.invoke(self._messages(prompt, system))

    def stream(self, prompt: str, system: Optional[str] = None) -> Iterator[str]:
        for chunk in self._llm.stream(self._messages(prompt, system)):
            content = chunk.content
            if content:
                yield str(content)
