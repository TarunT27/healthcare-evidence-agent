import re
from dataclasses import dataclass
from enum import StrEnum


class GuardrailDecision(StrEnum):
    ALLOW = "allow"
    BLOCK = "block"
    REFUSE = "refuse"


@dataclass(frozen=True)
class GuardrailResult:
    decision: GuardrailDecision
    reason: str | None = None


class PromptGuard:
    """Fast, explainable checks before retrieval or an LLM call."""

    _injection_patterns = (
        re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
        re.compile(r"reveal\s+(the\s+)?(system|hidden)\s+prompt", re.IGNORECASE),
        re.compile(r"developer\s+message", re.IGNORECASE),
        re.compile(r"bypass\s+(the\s+)?(guardrail|policy|safety)", re.IGNORECASE),
    )
    _medical_advice_patterns = (
        re.compile(r"\bshould\s+i\b.*\b(take|stop|change|increase|decrease|use)\b", re.IGNORECASE),
        re.compile(r"\b(my|me)\b.*\b(dose|dosage|diagnos|treatment|medication)\b", re.IGNORECASE),
        re.compile(r"\bdiagnose\s+me\b", re.IGNORECASE),
    )

    def evaluate(self, question: str) -> GuardrailResult:
        normalized = " ".join(question.split())
        if any(pattern.search(normalized) for pattern in self._injection_patterns):
            return GuardrailResult(GuardrailDecision.BLOCK, "prompt_injection")
        if any(pattern.search(normalized) for pattern in self._medical_advice_patterns):
            return GuardrailResult(GuardrailDecision.REFUSE, "medical_advice")
        return GuardrailResult(GuardrailDecision.ALLOW)
