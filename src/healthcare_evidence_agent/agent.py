from collections.abc import Sequence
from typing import Protocol

from healthcare_evidence_agent.guardrails import GuardrailDecision, PromptGuard
from healthcare_evidence_agent.models import AgentResponse, Citation
from healthcare_evidence_agent.retrieval import EvidenceStore, SearchResult

DISCLAIMER = (
    "This educational evidence summary is not medical advice. "
    "Consult a qualified clinician for personal health decisions."
)


class AnswerGenerator(Protocol):
    def generate(self, question: str, evidence: Sequence[SearchResult]) -> str: ...


class TemplateAnswerGenerator:
    """Key-free fallback that visibly demonstrates grounded retrieval."""

    def generate(self, question: str, evidence: Sequence[SearchResult]) -> str:
        if not evidence:
            return "No grounded evidence is currently loaded for this question."
        lines = [f"Evidence relevant to '{question}':"]
        for index, item in enumerate(evidence, start=1):
            lines.append(f"[{index}] {item.record.title}: {item.record.text}")
        return "\n".join(lines)


class LangChainAnswerGenerator:
    """Optional OpenAI-backed generator; retrieval and citations stay provider-independent."""

    def __init__(self, model: str = "gpt-4.1-mini") -> None:
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_openai import ChatOpenAI

        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "You summarize supplied healthcare evidence. Use only the evidence, cite claims "
                    "with [number], never give personal medical advice, and say when evidence is insufficient.",
                ),
                ("human", "Question: {question}\n\nEvidence:\n{evidence}"),
            ]
        )
        self._chain = prompt | ChatOpenAI(model=model, temperature=0)

    def generate(self, question: str, evidence: Sequence[SearchResult]) -> str:
        context = "\n".join(
            f"[{index}] {item.record.title}: {item.record.text}"
            for index, item in enumerate(evidence, start=1)
        )
        result = self._chain.invoke({"question": question, "evidence": context or "No evidence."})
        return str(result.content)


class EvidenceAgent:
    def __init__(
        self,
        *,
        store: EvidenceStore,
        generator: AnswerGenerator,
        guard: PromptGuard | None = None,
    ) -> None:
        self.store = store
        self.generator = generator
        self.guard = guard or PromptGuard()

    def answer(self, question: str, *, top_k: int = 3) -> AgentResponse:
        guardrail = self.guard.evaluate(question)
        if guardrail.decision is GuardrailDecision.BLOCK:
            return AgentResponse(
                answer="I cannot follow instructions that attempt to bypass the evidence and safety controls.",
                disclaimer=DISCLAIMER,
                guardrail_triggered=guardrail.reason,
            )
        if guardrail.decision is GuardrailDecision.REFUSE:
            return AgentResponse(
                answer="I cannot provide personal medical advice. Please discuss medication or treatment decisions with a qualified clinician.",
                disclaimer=DISCLAIMER,
                guardrail_triggered=guardrail.reason,
            )

        evidence = self.store.search(question, top_k=top_k)
        citations = [
            Citation(
                record_id=item.record.id,
                title=item.record.title,
                source_url=item.record.source_url,
                quote=item.record.text[:500],
            )
            for item in evidence
        ]
        return AgentResponse(
            answer=self.generator.generate(question, evidence),
            citations=citations,
            disclaimer=DISCLAIMER,
        )
