"""LLM client abstraction.

Provides a ``BaseLLMClient`` protocol and a concrete ``OpenAIClient``
implementation.  You can supply any object that satisfies the protocol
when constructing an ``OmegaAgent``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from omegasql.models import Message


class BaseLLMClient(ABC):
    """Abstract base class for LLM chat completions."""

    @abstractmethod
    def chat(
        self,
        messages: list[Message],
        **kwargs: Any,
    ) -> str:
        """Send a list of messages and return the assistant reply as a string.

        Parameters
        ----------
        messages:
            The full conversation history (including the system prompt).
        **kwargs:
            Extra model-specific parameters (temperature, max_tokens, …).

        Returns
        -------
        str
            The raw text content of the assistant's reply.
        """


class OpenAIClient(BaseLLMClient):
    """LLM client backed by the OpenAI Chat Completions API.

    Compatible with any OpenAI-API-compatible endpoint (e.g. Azure OpenAI,
    Ollama, local vLLM servers) via the ``base_url`` parameter.

    Parameters
    ----------
    api_key:
        The API key.  Falls back to the ``OPENAI_API_KEY`` environment
        variable when ``None``.
    model:
        Chat model to use, e.g. ``"gpt-4o"`` or ``"gpt-4o-mini"``.
    base_url:
        Override the default OpenAI base URL.
    default_kwargs:
        Default parameters forwarded to every ``chat.completions.create``
        call (e.g. ``temperature=0``).  Can be overridden per call.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "gpt-4o",
        base_url: str | None = None,
        default_kwargs: dict[str, Any] | None = None,
    ) -> None:
        # Import lazily so the package doesn't break if openai is absent
        # and the user supplies their own client.
        from openai import OpenAI  # noqa: PLC0415

        self._model = model
        self._default_kwargs: dict[str, Any] = {"temperature": 0, **(default_kwargs or {})}
        client_kwargs: dict[str, Any] = {}
        if api_key is not None:
            client_kwargs["api_key"] = api_key
        if base_url is not None:
            client_kwargs["base_url"] = base_url
        self._client = OpenAI(**client_kwargs)

    def chat(self, messages: list[Message], **kwargs: Any) -> str:
        params = {**self._default_kwargs, **kwargs}
        response = self._client.chat.completions.create(
            model=self._model,
            messages=[m.to_dict() for m in messages],  # type: ignore[arg-type]
            **params,
        )
        content = response.choices[0].message.content
        return content if content is not None else ""
