from datetime import datetime, timezone
from .models import CallSubmission, AuditResult
from .policies import run_rules
from .semantic import DisabledSemanticEvaluator, SemanticEvaluator


SEVERITY_POINTS = {"low": 10, "medium": 25, "high": 50, "critical": 80}


class AuditEngine:
    def __init__(self, semantic_evaluator: SemanticEvaluator | None = None):
        self.semantic_evaluator = semantic_evaluator or DisabledSemanticEvaluator()

    def evaluate(self, call: CallSubmission) -> AuditResult:
        rule_findings = run_rules(call)
        semantic_findings = self.semantic_evaluator.evaluate(call)
        findings = rule_findings + semantic_findings
        score = min(100, sum(SEVERITY_POINTS.get(f.severity, 0) for f in findings))
        status = "flagged" if findings else "clear"
        evaluators = ["deterministic_rules"]
        if not isinstance(self.semantic_evaluator, DisabledSemanticEvaluator):
            evaluators.append("semantic_evaluator")
        return AuditResult(
            call_id=call.call_id,
            status=status,
            risk_score=score,
            findings=findings,
            policy_version=call.policy_version,
            evaluated_by=evaluators,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
