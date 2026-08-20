from __future__ import annotations

import ast

from engines.base import BaseEngine, EngineDiagnostic, EngineFinding

PARSE_CONTRACT_ENGINE = "engine-parse-contract"


class SyntaxEngine(BaseEngine):
    """Python syntax / parse-contract gate."""

    name = PARSE_CONTRACT_ENGINE

    def scan(self, source: str) -> list[EngineFinding]:
        try:
            ast.parse(source)
        except SyntaxError as exc:
            return [
                EngineFinding(
                    engine=self.name,
                    severity="High",
                    summary="Draft parse failure",
                    details=f"Source is not valid Python: {exc.msg}",
                    metrics={
                        "line": exc.lineno or 0,
                        "offset": exc.offset or 0,
                        "error": exc.msg,
                    },
                    diagnostic=EngineDiagnostic(
                        violation="PARSE_ERROR",
                        threshold="valid Python syntax",
                        actual=exc.msg or "syntax error",
                        location=f"line {exc.lineno or 0}",
                        recommended_refactor=(
                            "Return syntactically valid Python only. "
                            "Remove markdown fences, prose, and partial code."
                        ),
                    ),
                )
            ]
        return [
            EngineFinding(
                engine=self.name,
                severity="Low",
                summary="Python syntax OK",
                details="Source parsed successfully with the standard AST.",
                metrics={"line": 0, "error": ""},
            )
        ]


def parse_or_fail(source: str) -> EngineFinding | None:
    """Return a parse finding on failure, otherwise None."""
    findings = SyntaxEngine().scan(source)
    if findings and findings[0].severity == "High":
        return findings[0]
    return None
