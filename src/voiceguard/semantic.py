from typing import Protocol
from .models import CallSubmission, Finding


class SemanticEvaluator(Protocol):
    def evaluate(self, call: CallSubmission) -> list[Finding]:
        """Return contextual findings. Implement with a provider only when configured."""


class DisabledSemanticEvaluator:
    """Safe default: no external model call and no fabricated semantic result."""

    def evaluate(self, call: CallSubmission) -> list[Finding]:
        return []
