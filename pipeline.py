from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from engines.base import EngineFinding
from engines.bounds_engine import BoundsEngine
from engines.branching_engine import BranchingEngine
from engines.decomposition_engine import DecompositionEngine, StructuralIR
from engines.hazards_engine import HazardsEngine
from engines.math_engine import MathEngine
from engines.syntax_engine import SyntaxEngine, parse_or_fail
from repair.strategy import RepairDecision, RepairStrategyAgent
from validation.policy import DEFAULT_POLICY, serialize_validation_result, validate_findings
from validation.types import ValidationResult


@dataclass
class PipelineResult:
    source: str
    findings: list[EngineFinding] = field(default_factory=list)
    validation: ValidationResult | None = None
    repair: RepairDecision | None = None
    ir_summary: dict[str, Any] = field(default_factory=dict)
    attempt_index: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempt_index": self.attempt_index,
            "is_compliant": bool(self.validation and self.validation.is_compliant),
            "ir_summary": self.ir_summary,
            "findings": [asdict(finding) for finding in self.findings],
            "validation": serialize_validation_result(self.validation)
            if self.validation is not None
            else None,
            "repair": asdict(self.repair) if self.repair is not None else None,
        }


def _ir_summary(ir: StructuralIR) -> dict[str, Any]:
    return {
        "function_count": len(ir.functions),
        "loop_count": len(ir.loops),
        "branch_count": len(ir.branches),
        "max_loop_depth": max((loop.depth for loop in ir.loops), default=0),
        "import_count": len(ir.imports),
        "bounds_risk_count": len(ir.bounds_risks),
        "explicit_globals": list(ir.explicit_globals),
        "module_state_names": list(ir.module_state_names),
    }


def default_engines() -> list:
    return [
        MathEngine(),
        HazardsEngine(),
        BranchingEngine(),
        BoundsEngine(),
    ]


def run_discrete_pipeline(
    source: str,
    *,
    policy: dict | None = None,
    attempt_index: int = 0,
    max_retries: int = 3,
    include_syntax_ok: bool = False,
) -> PipelineResult:
    """Run syntax gate → structural IR → discrete engines → policy → repair strategy.

    This is intentionally model-free: it verifies a draft and emits repair
    instructions that a caller (or LLM) can apply on the next attempt.
    """
    policy = {**DEFAULT_POLICY, **(policy or {})}
    result = PipelineResult(source=source, attempt_index=attempt_index)

    parse_finding = parse_or_fail(source)
    if parse_finding is not None:
        result.findings = [parse_finding]
        result.validation = validate_findings(result.findings, policy=policy)
        result.repair = RepairStrategyAgent().decide(
            source,
            violations=result.validation.violations,
            attempt_index=attempt_index,
            max_retries=max_retries,
        )
        return result

    if include_syntax_ok:
        result.findings.extend(SyntaxEngine().scan(source))

    ir = DecompositionEngine().decompose(source)
    result.ir_summary = _ir_summary(ir)

    for engine in default_engines():
        result.findings.extend(engine.scan(source, ir=ir))

    result.validation = validate_findings(result.findings, policy=policy)
    result.repair = RepairStrategyAgent().decide(
        source,
        violations=result.validation.violations,
        attempt_index=attempt_index,
        max_retries=max_retries,
    )
    return result


def run_with_retries(
    drafts: list[str],
    *,
    policy: dict | None = None,
    max_retries: int | None = None,
) -> list[PipelineResult]:
    """Evaluate a sequence of drafts as successive repair attempts.

    ``drafts[0]`` is the initial draft; subsequent entries are repaired versions.
    Stops early once a draft is policy-compliant or the repair strategy requests
    manual review.
    """
    if not drafts:
        return []
    limit = max_retries if max_retries is not None else max(0, len(drafts) - 1)
    outcomes: list[PipelineResult] = []
    for index, draft in enumerate(drafts):
        outcome = run_discrete_pipeline(
            draft,
            policy=policy,
            attempt_index=index,
            max_retries=limit,
        )
        outcomes.append(outcome)
        if outcome.validation and outcome.validation.is_compliant:
            break
        if outcome.repair and outcome.repair.mode == "manual_review":
            break
        if index >= limit:
            break
    return outcomes
