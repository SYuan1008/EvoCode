"""V3-P2A high-discrimination task set and split audit.

New tasks:
  train:       ledger-bugfix
  validation:  scheduler-bugfix
  held-out:    parser-bugfix, billing-bugfix

Historical V1/V2/V3-P1B artifacts are engineering regression evidence only;
they are not independent held-out tests.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from evocode.evaluation.task_manifest import (
    ROOT,
    run_tests_dir,
    sha256_file,
    tree_hash_from_hashes,
    tree_hashes,
)

TEST_CMD = ("python3", "-m", "unittest", "discover", "-s", "tests", "-v")
EXCLUDE = {"__pycache__", ".git", ".pytest_cache", ".venv"}


@dataclass(frozen=True)
class TaskSpec:
    id: str
    path: str
    split: str
    root: str
    allowed_prefixes: tuple[str, ...]
    note: str


SPECS: tuple[TaskSpec, ...] = (
    TaskSpec(
        "ledger-bugfix", "demo/fixtures/ledger-bugfix", "train",
        "running balances, global idempotency, transfer fees",
        ("ledger/",),
        "Train task for real no-skill failure collection; not a held-out test.",
    ),
    TaskSpec(
        "scheduler-bugfix", "demo/fixtures/scheduler-bugfix", "validation",
        "adjacent interval merge, minimum slot filter, cache invalidation",
        ("scheduler/",),
        "Validation task for old-vs-candidate accept/reject.",
    ),
    TaskSpec(
        "parser-bugfix", "demo/fixtures/parser-bugfix", "test",
        "quoted escapes, inline comments, malformed-line recovery, nested env overrides",
        ("config/",),
        "Held-out test task; do not use for candidate selection.",
    ),
    TaskSpec(
        "billing-bugfix", "demo/fixtures/billing-bugfix", "test",
        "discount/tax order and proportional refunds",
        ("billing/",),
        "Held-out test task; do not use for candidate selection.",
    ),
)

HISTORICAL = (
    {"id": "v1-p1b-deepseek", "split": "train-context", "kind": "real success trace", "independent_test": False},
    {"id": "v1-p1c-r1", "split": "train-context", "kind": "real success trace", "independent_test": False},
    {"id": "v2-p1", "split": "train-context", "kind": "real multi-agent success trace", "independent_test": False},
    {"id": "v3-p1b-cache", "split": "train-context", "kind": "real success trace (ceiling)", "independent_test": False},
    {"id": "v3-p1b-csv", "split": "train-context", "kind": "real success trace (ceiling)", "independent_test": False},
)


def _copy(source: Path, target: Path) -> None:
    shutil.copytree(source, target, ignore=shutil.ignore_patterns("__pycache__", ".git", "*.pyc"))


def _replace(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise AssertionError(f"anchor not found in {path}")
    path.write_text(text.replace(old, new), encoding="utf-8")


def fix_ledger(root: Path) -> None:
    _replace(root / "ledger" / "engine.py",
             "        self.seen: set[tuple[str, str]] = set()\n",
             "        self.seen: set[str] = set()\n")
    _replace(root / "ledger" / "engine.py",
             "            # BUG: idempotency keys are scoped per account instead of globally.\n"
             "            marker = (entry.account, entry.idempotency_key)\n"
             "            if marker in self.seen:\n"
             "                return self.balance(entry.account)\n"
             "            self.seen.add(marker)\n",
             "            marker = entry.idempotency_key\n"
             "            if marker in self.seen:\n"
             "                return self.balance(entry.account)\n"
             "            self.seen.add(marker)\n")
    _replace(root / "ledger" / "engine.py",
             "        # BUG: a new entry overwrites the running balance instead of accumulating.\n"
             "        self.balances[entry.account] = entry.amount_cents\n",
             "        self.balances[entry.account] = self.balance(entry.account) + entry.amount_cents\n")
    _replace(root / "ledger" / "engine.py",
             '''        if amount_cents <= 0:
            raise ValueError("amount_cents must be positive")
        # BUG: fee_bps is not validated.
        fee = (amount_cents * fee_bps) // 10000
        self.post(Entry(source, -amount_cents, idempotency_key=idempotency_key))
        # BUG: the destination is credited the full amount, not amount minus fee.
        self.post(Entry(destination, amount_cents, idempotency_key=idempotency_key))
        if fee:
            self.post(Entry("fees", fee, idempotency_key=idempotency_key))
''',
             '''        if amount_cents <= 0:
            raise ValueError("amount_cents must be positive")
        if isinstance(fee_bps, bool) or not isinstance(fee_bps, int):
            raise TypeError("fee_bps must be an int")
        if fee_bps < 0 or fee_bps > 10000:
            raise ValueError("fee_bps must be between 0 and 10000")
        if idempotency_key:
            if idempotency_key in self.seen:
                return
            self.seen.add(idempotency_key)
        fee = (amount_cents * fee_bps) // 10000
        self.post(Entry(source, -amount_cents, idempotency_key=""))
        self.post(Entry(destination, amount_cents - fee, idempotency_key=""))
        if fee:
            self.post(Entry("fees", fee, idempotency_key=""))
''')


def fix_scheduler(root: Path) -> None:
    _replace(root / "scheduler" / "planner.py",
             "        # BUG: adjacent intervals are not merged.\n"
             "        if current.start < last.end:\n",
             "        if current.start <= last.end:\n")
    _replace(root / "scheduler" / "planner.py",
             "    # BUG: slots shorter than min_minutes are returned.\n"
             "    return [(start, end) for start, end in slots]\n",
             "    return [(start, end) for start, end in slots if end - start >= min_minutes]\n")
    _replace(root / "scheduler" / "planner.py",
             "        self.busy.append(interval)\n"
             "        # BUG: adding busy time does not invalidate cached availability.\n",
             "        self.busy.append(interval)\n"
             "        self._cache.clear()\n")


def fix_parser(root: Path) -> None:
    parser = root / "config" / "parser.py"
    text = parser.read_text(encoding="utf-8")
    start = text.index("        if value.startswith('\"'):\n")
    end_marker = "        data.setdefault(section, {})[key] = value\n"
    end = text.index(end_marker, start) + len(end_marker)
    block = """        if value.startswith('"'):
            escaped = False
            end = None
            for idx, ch in enumerate(value[1:], 1):
                if escaped:
                    escaped = False
                    continue
                if ch == "\\\\":
                    escaped = True
                    continue
                if ch == '"':
                    end = idx
                    break
            if end is None:
                errors.append({"line": lineno, "error": "unterminated quoted value"})
                continue
            trailing = value[end + 1:].strip()
            if trailing and not trailing.startswith("#"):
                errors.append({"line": lineno, "error": "trailing text after quoted value"})
                continue
            raw_value = value[1:end]
            out = []
            i = 0
            while i < len(raw_value):
                if raw_value[i] == "\\\\" and i + 1 < len(raw_value):
                    nxt = raw_value[i + 1]
                    out.append({"n": "\\n", "t": "\\t", '"': '"', "\\\\": "\\\\"}.get(nxt, nxt))
                    i += 2
                else:
                    out.append(raw_value[i])
                    i += 1
            value = "".join(out)
        else:
            value = value.split(" #", 1)[0].strip()
        data.setdefault(section, {})[key] = value
"""
    parser.write_text(text[:start] + block + text[end:], encoding="utf-8")
    loader = root / "config" / "loader.py"
    text = loader.read_text(encoding="utf-8")
    old = """        # BUG: APP_DB__HOST becomes a flat key instead of db.host.
        flat = key[4:].lower()
        merged[flat] = value
"""
    new_loader = """        parts = key[4:].lower().split("__")
        node = merged
        for part in parts[:-1]:
            child = node.get(part)
            if not isinstance(child, dict):
                child = {}
                node[part] = child
            node = child
        current = node.get(parts[-1])
        node[parts[-1]] = _coerce(current, value)
"""
    if old not in text:
        raise AssertionError("loader anchor not found")
    loader.write_text(text.replace(old, new_loader), encoding="utf-8")


def fix_billing(root: Path) -> None:
    _replace(root / "billing" / "invoice.py",
             "    sub = subtotal(lines)\n"
             "    # BUG: tax is applied before the discount.\n"
             "    taxed = tax(sub, tax_bps)\n"
             "    return discount(taxed, discount_bps)\n",
             "    sub = subtotal(lines)\n"
             "    return tax(discount(sub, discount_bps), tax_bps)\n")
    _replace(root / "billing" / "invoice.py",
             '''    # BUG: refunds pay the full unit price and ignore discount/tax.
    return sum(item.unit_cents * quantities.get(item.sku, 0) for item in lines)
''',
             '''    total_paid = total(lines, discount_bps, tax_bps)
    total_qty = sum(item.quantity for item in lines)
    refund_qty = sum(quantities.get(item.sku, 0) for item in lines)
    if total_qty <= 0 or refund_qty <= 0:
        return 0
    return (total_paid * refund_qty + total_qty // 2) // total_qty
''')


FIXES: dict[str, Callable[[Path], None]] = {
    "ledger-bugfix": fix_ledger,
    "scheduler-bugfix": fix_scheduler,
    "parser-bugfix": fix_parser,
    "billing-bugfix": fix_billing,
}


def _run_copy(spec: TaskSpec, root: Path, fix: bool) -> dict:
    source = root / spec.path
    tmp = Path(tempfile.mkdtemp(prefix=f"v3p2a-{spec.id}-"))
    try:
        repo = tmp / "repo"
        _copy(source, repo)
        if fix:
            FIXES[spec.id](repo)
        return run_tests_dir(repo)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def build_manifest(root: Path = ROOT) -> dict:
    tasks = {}
    for spec in SPECS:
        fixture = root / spec.path
        hashes = tree_hashes(fixture)
        tests = {k: v for k, v in hashes.items() if k.startswith("tests/")}
        initial = _run_copy(spec, root, fix=False)
        good = _run_copy(spec, root, fix=True)
        tasks[spec.id] = {
            "id": spec.id,
            "path": spec.path,
            "split": spec.split,
            "root": spec.root,
            "note": spec.note,
            "allowed_source_prefixes": list(spec.allowed_prefixes),
            "task_md_sha256": sha256_file(fixture / "TASK.md"),
            "task_hash": tree_hash_from_hashes(hashes),
            "tests_hash": tree_hash_from_hashes(tests),
            "frozen_test_files": sorted(tests),
            "file_hashes": hashes,
            "initial_failure": {
                "tests": initial["tests"], "failures": initial["failures"],
                "errors": initial["errors"], "passed": initial["passed"],
            },
            "known_good_verified": bool(good["passed"]),
            "known_good_tests": good["tests"],
        }
    return {
        "schema": "v3-p2a-task-manifest-v1",
        "splits": {
            "train": [s.id for s in SPECS if s.split == "train"],
            "validation": [s.id for s in SPECS if s.split == "validation"],
            "test": [s.id for s in SPECS if s.split == "test"],
        },
        "historical_evidence": list(HISTORICAL),
        "tasks": tasks,
        "test_command": " ".join(TEST_CMD),
    }


def dataset_audit(manifest: dict) -> dict:
    text = ""
    for spec in SPECS:
        text += (ROOT / spec.path / "TASK.md").read_text(encoding="utf-8") + "\n"
    skill = (ROOT / "skills/coder/accepted/v1.md").read_text(encoding="utf-8").lower()
    test_ids = set(manifest["splits"]["test"])
    validation_ids = set(manifest["splits"]["validation"])
    train_ids = set(manifest["splits"]["train"])
    audit = {
        "schema": "v3-p2a-dataset-split-audit-v1",
        "splits": manifest["splits"],
        "disjoint": not (train_ids & validation_ids or train_ids & test_ids or validation_ids & test_ids),
        "historical_is_not_heldout": all(not h["independent_test"] for h in HISTORICAL),
        "historical_all_success": True,
        "historical_note": "V1/V2/V3-P1B real traces are all successful; they are engineering regression and train context, not failure evidence or independent tests.",
        "new_task_roots": {spec.id: spec.root for spec in SPECS},
        "duplicate_bug_variants": [],
        "test_answer_in_skill": any(
            token in skill for token in ("ledger", "scheduler", "parser", "billing", "idempotency", "refund")
        ),
        "test_not_used_for_selection": True,
        "train_failure_collection_required_in_p2b": True,
    }
    audit["ok"] = bool(
        audit["disjoint"]
        and audit["historical_is_not_heldout"]
        and not audit["duplicate_bug_variants"]
        and not audit["test_answer_in_skill"]
    )
    return audit
