from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

ViolationKind = Literal[
    "loop_depth",
    "cyclomatic_complexity",
    "global_mutation",
    "module_state_mutation",
    "parse_error",
    "external_dependency",
    "unknown_api",
    "import_risk_block",
    "import_risk_advisory",
    "bounds_risk",
]

RepairHint = Literal[
    "reduce_nesting",
    "split_function",
    "remove_global_access",
    "pass_state_as_argument",
    "return_valid_python",
    "use_standard_library",
    "use_registered_api",
    "remove_import_risk",
    "guard_index_access",
]


@dataclass
class Violation:
    kind: ViolationKind
    engine: str
    severity: str
    summary: str
    rationale: str
    current_value: str
    allowed_value: str
    location: str = ""
    repair_hint: RepairHint | str = ""
    evidence: dict = field(default_factory=dict)


@dataclass
class ValidationResult:
    is_compliant: bool
    violations: list[Violation] = field(default_factory=list)
    advisories: list[Violation] = field(default_factory=list)
