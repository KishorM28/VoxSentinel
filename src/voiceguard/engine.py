
from datetime import datetime, timezone

from .models import CallSubmission, AuditResult
from .policies import run_rules
from .semantic import DisabledSemanticEvaluator, SemanticEvaluator
from .pii import redact_pii


SEVERITY_POINTS = {
    "low": 10,
    "medium": 25,
    "high": 50,
    "critical": 80,
}


class AuditEngine:
    def __init__(self, semantic_evaluator: SemanticEvaluator | None = None):
        self.semantic_evaluator = (
            semantic_evaluator or DisabledSemanticEvaluator()
        )

    def evaluate(self, call: CallSubmission) -> AuditResult:

        # Step 1: Evaluate the original transcript.
        # Do not redact before policy evaluation because it could
        # affect the detection of policy violations.
        rule_findings = run_rules(call)
        semantic_findings = self.semantic_evaluator.evaluate(call)

        findings = rule_findings + semantic_findings

        # Step 2: Sanitize evidence before returning or storing results.
        # model_copy creates updated Finding objects without modifying
        # the original findings.
        findings = [
            finding.model_copy(
                update={
                    "evidence": redact_pii(finding.evidence)
                }
            )
            for finding in findings
        ]

        # Step 3: Calculate risk score.
        score = min(
            100,
            sum(
                SEVERITY_POINTS.get(f.severity, 0)
                for f in findings
            ),
        )

        # Step 4: Determine audit status.
        status = "flagged" if findings else "clear"

        # Step 5: Record evaluators used.
        evaluators = ["deterministic_rules"]

        if not isinstance(
            self.semantic_evaluator,
            DisabledSemanticEvaluator
        ):
            evaluators.append("semantic_evaluator")

        # Step 6: Return audit result.
        return AuditResult(
            call_id=call.call_id,
            status=status,
            risk_score=score,
            findings=findings,
            policy_version=call.policy_version,
            evaluated_by=evaluators,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
