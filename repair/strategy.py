from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable

MODEL_ONLY = "model_only"
MANUAL_REVIEW = "manual_review"
REPAIR_MODES = (MODEL_ONLY, MANUAL_REVIEW)


@dataclass
class RepairDecision:
    mode: str
    template_name: str = ""
    template_code: str = ""
    rationale: str = ""
    repair_instructions: list[str] = field(default_factory=list)


def _violation_kinds(violations: Iterable[Any]) -> set[str]:
    kinds: set[str] = set()
    for violation in violations or []:
        if isinstance(violation, dict):
            kind = violation.get("kind", "")
        else:
            kind = getattr(violation, "kind", "")
        if kind:
            kinds.add(kind)
    return kinds


def _diagnostic_refactor(violation: Any) -> str:
    evidence = (
        violation.get("evidence", {})
        if isinstance(violation, dict)
        else getattr(violation, "evidence", {})
    )
    diagnostic = evidence.get("diagnostic", {}) if isinstance(evidence, dict) else {}
    return diagnostic.get("recommended_refactor", "") if isinstance(diagnostic, dict) else ""


class RepairStrategyAgent:
    """Decides how to repair a draft after discrete verification fails.

    Inspects static violations, then chooses between letting a model repair
    freely (``model_only``) or bailing out to ``manual_review`` when there is
    no actionable path.
    """

    name = "agent-repair-strategy"

    def repair_instructions_for(
        self,
        violations: Iterable[Any] | None = None,
        language: str = "python",
    ) -> list[str]:
        """Translate policy failures into concrete repair instructions."""
        kinds = _violation_kinds(violations or [])
        instructions: list[str] = []
        for violation in violations or []:
            refactor = _diagnostic_refactor(violation)
            if refactor:
                instructions.append(f"REPAIR_INSTRUCTION: {refactor}")
        if "parse_error" in kinds:
            instructions.append(
                f"REPAIR_INSTRUCTION: Return syntactically valid {language} source only. "
                "Remove markdown fences, prose, partial code, and unresolved placeholders."
            )
        if "cyclomatic_complexity" in kinds:
            instructions.append(
                "REPAIR_INSTRUCTION: Reduce cyclomatic complexity by extracting small "
                "single-purpose helper functions. Prefer dictionaries, lookup tables, "
                "guard clauses, and simple data mappings over long if/elif chains."
            )
        if "loop_depth" in kinds:
            instructions.append(
                "REPAIR_INSTRUCTION: Reduce nested loop depth. Move inner-loop decisions "
                "into helper functions, use generator expressions where behavior stays "
                "clear, or precompute simple lookup structures."
            )
        if "global_mutation" in kinds or "module_state_mutation" in kinds:
            instructions.append(
                "REPAIR_INSTRUCTION: Remove global and module-state mutation. Pass state "
                "through function arguments and return updated state explicitly; do not "
                "use global statements or mutate module-level containers."
            )
        if "external_dependency" in kinds:
            instructions.append(
                "REPAIR_INSTRUCTION: Remove non-standard-library imports. Reimplement the "
                "required behavior with Python standard-library modules only."
            )
        if "unknown_api" in kinds:
            instructions.append(
                "REPAIR_INSTRUCTION: Use only APIs listed in the registered library schema. "
                "Replace invented or misplaced library calls with the documented namespace path."
            )
        if "import_risk_block" in kinds:
            instructions.append(
                "REPAIR_INSTRUCTION: Remove hard-blocked import/call risks "
                "(process execution, dynamic eval, unsafe memory)."
            )
        if "bounds_risk" in kinds:
            instructions.append(
                "REPAIR_INSTRUCTION: Guard index access. Prefer iterating values directly "
                "or using range(len(seq)) instead of indexing at len(seq)."
            )
        # Deduplicate while preserving order
        seen: set[str] = set()
        unique: list[str] = []
        for item in instructions:
            if item not in seen:
                seen.add(item)
                unique.append(item)
        return unique

    def decide(
        self,
        source: str,
        violations: Iterable[Any] | None = None,
        attempt_index: int = 0,
        max_retries: int = 0,
    ) -> RepairDecision:
        del source  # unused; kept for API compatibility with the monorepo agent
        violations = list(violations or [])
        kinds = _violation_kinds(violations)

        if "parse_error" in kinds:
            return RepairDecision(
                mode=MODEL_ONLY,
                rationale="Draft failed to parse; request valid code before structural repair.",
                repair_instructions=self.repair_instructions_for(violations),
            )

        if violations:
            if max_retries and attempt_index >= max_retries:
                return RepairDecision(
                    mode=MANUAL_REVIEW,
                    rationale=f"Retry budget exhausted after {attempt_index} attempt(s).",
                    repair_instructions=self.repair_instructions_for(violations),
                )
            return RepairDecision(
                mode=MODEL_ONLY,
                rationale="Actionable violations remain; iterate with engine feedback.",
                repair_instructions=self.repair_instructions_for(violations),
            )

        return RepairDecision(
            mode=MANUAL_REVIEW,
            rationale="No actionable repair path detected for the reported findings.",
        )
