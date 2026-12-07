# Contributing to TGX

TGX grades exploratory findings in clinical tables and prioritises findings for human review.

## Before you start

- Open an issue first for anything larger than a typo, and say what you want to change and why.
- Use documented public aggregate results or made-up test data. Never add real patient rows, even from a
  public source, or a file that could identify a person to the repository, an issue or a pull request.
  Made-up test tables belong in `tests/hidden_kit/`.
- The grading rules are in `docs/grading-rules.md`. A change to what the engine computes is a rule change:
  write the new rule into that file before you look at any result it gives, and say so in the pull request.

## Set up and check your work

On macOS, LightGBM also needs the OpenMP runtime. If it reports a missing `libomp.dylib`, install
`libomp` with Homebrew before running the tests.

```
python3.13 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python -m pytest tests -q
ruff format --check .
ruff check .
```

A pull request is ready when all of these pass. If your change can change a grade or a list, also run:

```
TGX_ATTACK=1 python -m pytest tests/test_pinned_results.py -k attack_kit -s -q
```

This runs the made-up stress-test tables and fails if a wrong item reaches Act (priority for human review).
GitHub Actions runs the suite without real patient rows. Changes to the engine leave the archived
benchmark results as a record of the original runs.

## Style

- `ruff format` and `ruff check` (settings in `pyproject.toml`).
- Plain words in reports and messages: the reader is a department lead, not a statistician.
- Every number on a page comes from code. No hand-typed numbers in result files.

## Conduct

Be respectful. The rules are in `CODE_OF_CONDUCT.md`. Never share patient data in any channel of this project.

## Licence

By contributing you agree that your contribution is licensed under the Apache License 2.0 (`LICENSE`).
