"""OmegaSQL – Connect LLMs to your relational database like a senior DBA."""

from omegasql.agent import OmegaAgent
from omegasql.llm.client import BaseLLMClient, OpenAIClient
from omegasql.models import QueryResult, SafetyMode

__all__ = [
    "OmegaAgent",
    "BaseLLMClient",
    "OpenAIClient",
    "QueryResult",
    "SafetyMode",
]

__version__ = "0.1.0"
