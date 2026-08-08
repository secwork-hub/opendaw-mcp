#!/usr/bin/env python3
"""Read and edit files that are too large to reach through the GitHub API.

``server.py`` is 2.8 MB, which puts it past two hard limits at once:

* GitHub code search does not index files larger than 384 KB, so a query for a
  string that demonstrably exists in the file comes back with zero hits and
  ``incomplete_results: true``.
* The contents API will not hand the file back, and the endpoints that write
  files require the entire new body, which no API-driven contributor can
  realistically upload.

Together those mean nobody working without a checkout -- an agent, a bot, any
automation -- can read one specific line of ``server.py`` or change one
character in it. Issue #15 fixes that properly by splitting the module up.
Until then, this script lends the work a machine that does have a checkout: CI.

Usage::

    python scripts/remote_edit.py apply [--dry-run]

A spec is a JSON file in ``codemods/pending/``, applied in filename order::

    {
      "description": "why this exists",
      "issue": 63,
      "actions": [
        {"type": "report",  "path": "server.py",
         "pattern": ".audioEffects.adapters()", "context": 8, "limit": 20},
        {"type": "replace", "path": "server.py",
         "find": "...", "replace": "...", "expect_count": 1}
      ]
    }

``report`` writes matches with line numbers to ``codemods/reports/<spec>.md``,
which lands in the repository, where the API *can* read it. That is the only
way to see inside the monolith from outside.

``replace`` matches exact strings, never regular expressions, and every action
declares how many matches it expects. If reality disagrees, the whole run
aborts before a single byte is written, so a spec either applies exactly as it
was reviewed or not at all.

Specs that apply cleanly move to ``codemods/applied/``, so a rerun is a no-op.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CODEMODS = REPO_ROOT / "codemods"
PENDING = CODEMODS / "pending"
APPLIED = CODEMODS / "applied"
REPORTS = CODEMODS / "reports"

# Reports are meant to be pulled back through the contents API, so they have to
# stay small enough to be worth reading.
MAX_MATCHES = 200
MAX_CONTEXT = 200


class SpecError(RuntimeError):
    """A spec is malformed, or the file does not look the way it claims."""


def resolve(path_value: str) -> Path:
    """Resolve a repo-relative path, refusing anything outside the repository."""
    target = (REPO_ROOT / path_value).resolve()
    if REPO_ROOT not in target.parents:
        raise SpecError(f"path escapes the repository: {path_value!r}")
    if not target.is_file():
        raise SpecError(f"no such file: {path_value!r}")
    return target


def build_report(action: dict, text: str) -> str:
    """Render every line containing ``pattern``, with line numbers and context."""
    path = action["path"]
    pattern = action.get("pattern")
    if not pattern:
        raise SpecError("a report action needs a non-empty pattern")
    context = min(int(action.get("context", 0)), MAX_CONTEXT)
    limit = min(int(action.get("limit", 40)), MAX_MATCHES)

    lines = text.splitlines()
    hits = [number for number, line in enumerate(lines) if pattern in line]

    out = [f"### `{pattern}`", "", f"in `{path}` -- **{len(hits)}** match(es)."]
    if len(hits) > limit:
        out.append(f"Showing the first {limit}.")
    out.append("")
    for index in hits[:limit]:
        start = max(0, index - context)
        stop = min(len(lines), index + context + 1)
        out.append("```python")
        for number in range(start, stop):
            marker = ">" if number == index else " "
            out.append(f"{marker} {number + 1:>7}  {lines[number]}")
        out.append("```")
        out.append("")
    return "\n".join(out)


def apply_replacement(action: dict, text: str) -> tuple[str, str]:
    """Apply one exact-string replacement, verifying the expected match count."""
    path = action["path"]
    find = action.get("find")
    if not find:
        raise SpecError("a replace action needs a non-empty find string")
    if "replace" not in action:
        raise SpecError("a replace action needs a replace string")
    new = action["replace"]
    if find == new:
        raise SpecError(f"{path}: find and replace are identical")

    expected = action.get("expect_count", 1)
    found = text.count(find)
    if expected == "any":
        if found == 0:
            raise SpecError(f"{path}: expected at least one match of {find!r}, found none")
    elif found != int(expected):
        raise SpecError(
            f"{path}: expected {expected} match(es) of {find!r}, found {found}"
        )
    return text.replace(find, new), f"- `{path}`: replaced **{found}** occurrence(s)"


def run_spec(spec_path: Path, buffers: dict[Path, str], dirty: set[Path]) -> str:
    """Run every action in one spec against the shared buffers, return its report."""
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    actions = spec.get("actions")
    if not isinstance(actions, list) or not actions:
        raise SpecError(f"{spec_path.name}: no actions")

    out = [f"# {spec_path.stem}", ""]
    if spec.get("description"):
        out += [str(spec["description"]), ""]
    if spec.get("issue"):
        out += [f"Tracked in #{spec['issue']}.", ""]

    changes: list[str] = []
    for position, action in enumerate(actions, start=1):
        kind = action.get("type")
        target = resolve(action["path"])
        if target not in buffers:
            buffers[target] = target.read_text(encoding="utf-8")
        if kind == "report":
            out.append(build_report(action, buffers[target]))
        elif kind == "replace":
            buffers[target], note = apply_replacement(action, buffers[target])
            dirty.add(target)
            changes.append(note)
        else:
            raise SpecError(f"{spec_path.name}: action {position} has unknown type {kind!r}")

    out += ["## Changes", ""]
    out += changes if changes else ["None -- this spec only reports."]
    out.append("")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply codemod specs to oversized files.")
    parser.add_argument("command", choices=["apply"])
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate every spec and print its report without writing anything",
    )
    args = parser.parse_args()

    specs = sorted(PENDING.glob("*.json")) if PENDING.is_dir() else []
    if not specs:
        print("No pending specs in codemods/pending/ -- nothing to do.")
        return 0

    buffers: dict[Path, str] = {}
    dirty: set[Path] = set()
    reports: list[tuple[Path, str]] = []

    for spec_path in specs:
        print(f"==> {spec_path.relative_to(REPO_ROOT)}")
        try:
            reports.append((spec_path, run_spec(spec_path, buffers, dirty)))
        except SpecError as exc:
            print(f"FAILED: {exc}", file=sys.stderr)
            print("Nothing was written.", file=sys.stderr)
            return 1
        except (OSError, ValueError, TypeError, KeyError) as exc:
            print(f"FAILED: {spec_path.name}: {exc}", file=sys.stderr)
            print("Nothing was written.", file=sys.stderr)
            return 1

    if args.dry_run:
        for _, body in reports:
            print(body)
        print("Dry run -- no files written.")
        return 0

    REPORTS.mkdir(parents=True, exist_ok=True)
    APPLIED.mkdir(parents=True, exist_ok=True)

    # Only rewrite files a replacement actually touched. Rewriting a file that
    # was merely read would be a no-op on Linux but could still normalise line
    # endings elsewhere, and a 2.8 MB no-op write is not free.
    for target in sorted(dirty):
        target.write_text(buffers[target], encoding="utf-8")
        print(f"    edited -> {target.relative_to(REPO_ROOT)}")

    for spec_path, body in reports:
        report_path = REPORTS / f"{spec_path.stem}.md"
        report_path.write_text(body + "\n", encoding="utf-8")
        print(f"    report -> {report_path.relative_to(REPO_ROOT)}")
        spec_path.rename(APPLIED / spec_path.name)
        print(f"    spec   -> {(APPLIED / spec_path.name).relative_to(REPO_ROOT)}")

    print(f"Applied {len(reports)} spec(s); edited {len(dirty)} file(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
