# poc-python

Isolated proof-of-concept for the **discrete static analysis + repair strategy**
pipeline extracted from the larger agent harness.

No LLM, no harness kernel, no multi-language tooling — just Python AST engines,
policy validation, and retry guidance.

## What is included

| Component | Role |
| --- | --- |
| `engines/syntax_engine.py` | Parse / syntax gate |
| `engines/math_engine.py` | Loop nesting depth |
| `engines/hazards_engine.py` | Globals, module-state mutation, import risks, unknown APIs |
| `engines/branching_engine.py` | Cyclomatic complexity / branching density |
| `engines/bounds_engine.py` | High-confidence out-of-bounds index patterns |
| `engines/decomposition_engine.py` | Shared structural IR used by the engines above |
| `validation/` | Policy thresholds → violations |
| `repair/strategy.py` | `RepairStrategyAgent` retry / instruction selection |
| `pipeline.py` | Glue: syntax → IR → engines → policy → repair |
| `main.py` | CLI entry point |

## Requirements

- Python 3.10+
- Standard library only (optional: `pylint` is **not** required here)

## Run

From this directory:

```bash
# Built-in failing + passing demos
python3 main.py --demo

# Analyze a file
python3 main.py examples/failing_draft.py
python3 main.py examples/passing_draft.py

# Machine-readable output
python3 main.py examples/failing_draft.py --json

# Treat bounds warnings as blocking
python3 main.py examples/failing_draft.py --strict-bounds

# Pipe source on stdin
cat examples/passing_draft.py | python3 main.py
```

Exit code is `0` when the draft is policy-compliant, otherwise `1`.

## Library usage

```python
from pipeline import run_discrete_pipeline, run_with_retries

result = run_discrete_pipeline(open("examples/failing_draft.py").read())
print(result.validation.is_compliant)
print(result.repair.mode)
print(result.repair.repair_instructions)

# Simulate successive repair drafts without a model
history = run_with_retries([
    open("examples/failing_draft.py").read(),
    open("examples/passing_draft.py").read(),
])
```

## Layout

```
poc-python/
  main.py
  pipeline.py
  engines/
  validation/
  repair/
  data/                 # import-risk + library allow-list JSON
  examples/
  README.md
```

## Notes

- Paths inside engines resolve data files relative to this package root.
- Multi-language / tree-sitter / compilation engines intentionally live only in
  the parent monorepo, not here.
