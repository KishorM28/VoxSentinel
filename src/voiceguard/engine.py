
import os
import time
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
    def __init__(
        self,
        semantic_evaluator: SemanticEvaluator | None = None,
    ):
        self.semantic_evaluator = (
            semantic_evaluator
            if semantic_evaluator is not None
            else DisabledSemanticEvaluator()
        )

    def evaluate(self, call: CallSubmission) -> AuditResult:
        total_start = time.perf_counter()

        # 1. Deterministic policy evaluation
        rule_start = time.perf_counter()
        rule_findings = run_rules(call)
        rule_time = time.perf_counter() - rule_start

        # 2. Semantic evaluation
        semantic_start = time.perf_counter()
        semantic_findings = self.semantic_evaluator.evaluate(call)
        semantic_time = time.perf_counter() - semantic_start

        # 3. Combine findings
        findings = rule_findings + semantic_findings

        # 4. Redact PII from finding evidence
        redaction_start = time.perf_counter()

        findings = [
            finding.model_copy(
                update={
                    "evidence": redact_pii(finding.evidence)
                }
            )
            for finding in findings
        ]

        redaction_time = time.perf_counter() - redaction_start

        # 5. Calculate risk score
        risk_start = time.perf_counter()

        score = min(
            100,
            sum(
                SEVERITY_POINTS.get(finding.severity, 0)
                for finding in findings
            ),
        )

        risk_time = time.perf_counter() - risk_start

        # 6. Determine audit status
        status = "flagged" if findings else "clear"

        # 7. Record evaluators used
        evaluated_by = ["deterministic_rules"]

        if not isinstance(
            self.semantic_evaluator,
            DisabledSemanticEvaluator,
        ):
            evaluated_by.append("semantic")

        # 8. Construct audit result
        result = AuditResult(
            call_id=call.call_id,
            policy_version=call.policy_version,
            status=status,
            risk_score=score,
            findings=findings,
            created_at=datetime.now(timezone.utc).isoformat(),
            evaluated_by=evaluated_by,
        )

        total_time = time.perf_counter() - total_start

        # 9. Optional profiling
        if os.getenv("VOXSENTINEL_PROFILE") == "1":
            print(
                f"[PROFILE] call_id={call.call_id} "
                f"rules={rule_time * 1000:.3f}ms "
                f"semantic={semantic_time * 1000:.3f}ms "
                f"redaction={redaction_time * 1000:.3f}ms "
                f"risk={risk_time * 1000:.3f}ms "
                f"engine_total={total_time * 1000:.3f}ms"
            )

        return result
