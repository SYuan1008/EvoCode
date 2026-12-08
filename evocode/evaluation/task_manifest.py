"""Frozen task manifest and reference-fix verification for V3-P1A.

The reference fixes are used only by preflight to prove that each frozen test
suite is solvable. They are never copied into an agent workspace.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
TEST_CMD = ("python3", "-m", "unittest", "discover", "-s", "tests", "-v")
EXCLUDE_DIRS = {"__pycache__", ".git", ".pytest_cache", ".venv", "node_modules"}


@dataclass(frozen=True)
class TaskSpec:
    id: str
    path: str
    split: str
    root: str
    allowed_prefixes: tuple[str, ...]
    note: str = ""
    pilot: bool = False


TASKS: tuple[TaskSpec, ...] = (
    TaskSpec(
        "cache-bugfix", "demo/fixtures/cache-bugfix", "test",
        "shared mutable class-level cache state", ("cache/",),
        "pilot; fully independent of training roots", True,
    ),
    TaskSpec(
        "csv-bugfix", "demo/fixtures/csv-bugfix", "test",
        "CSV quoting and escaping", ("csvlite/",),
        "pilot; fully independent of training roots", True,
    ),
    TaskSpec(
        "orders-bugfix", "demo/fixtures/orders-bugfix", "validation",
        "order state machine plus tax rounding", ("orders/",),
        "validation; state machine is independent, rounding concept overlaps warehouse",
    ),
    TaskSpec(
        "inventory-bugfix", "demo/fixtures/inventory-bugfix", "validation",
        "early-return validation bypass", ("inventory/",),
        "validation; rule-transfer, overlaps the learned check-early-return rule",
    ),
)

DEV_REGRESSION = (
    {
        "id": "shopcart-v1-p1b",
        "source": "artifacts/v1-p1b-deepseek",
        "root": "inclusive 0..100 percentage boundary",
        "note": "training; not independent generalization evidence",
    },
    {
        "id": "warehouse-v2-p1",
        "source": "demo/fixtures/warehouse-bugfix",
        "root": "inclusive 0..100 boundary, 0% no-op, type/early-return",
        "note": "training; near-duplicate root of shopcart",
    },
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def _iter_files(root: Path):
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if any(part in EXCLUDE_DIRS for part in p.relative_to(root).parts):
            continue
        yield p


def tree_hashes(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for p in _iter_files(root):
        out[str(p.relative_to(root)).replace(os.sep, "/")] = sha256_file(p)
    return out


def tree_hash_from_hashes(hashes: dict[str, str]) -> str:
    h = hashlib.sha256()
    for rel in sorted(hashes):
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(hashes[rel].encode("ascii"))
        h.update(b"\n")
    return h.hexdigest()


def tree_hash(root: Path) -> str:
    return tree_hash_from_hashes(tree_hashes(root))


def parse_test_output(text: str, exit_code: int) -> dict:
    ran = re.search(r"Ran\s+(\d+)\s+tests?", text)
    failures = re.search(r"failures=(\d+)", text)
    errors = re.search(r"errors=(\d+)", text)
    passed = exit_code == 0 and bool(re.search(r"(?m)^OK\b", text))
    return {
        "exit_code": exit_code,
        "tests": int(ran.group(1)) if ran else 0,
        "failures": int(failures.group(1)) if failures else 0,
        "errors": int(errors.group(1)) if errors else 0,
        "passed": passed,
        "output_tail": text[-3000:],
    }


def run_tests_dir(path: Path, timeout: float = 90.0) -> dict:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONPATH"] = str(path)
    cp = subprocess.run(
        list(TEST_CMD), cwd=path, capture_output=True, text=True,
        timeout=timeout, env=env,
    )
    text = (cp.stdout or "") + (cp.stderr or "")
    return parse_test_output(text, cp.returncode)


def _copy_fixture(source: Path, target: Path) -> None:
    shutil.copytree(
        source, target,
        ignore=shutil.ignore_patterns("__pycache__", ".git", ".pytest_cache", "*.pyc"),
    )


def initial_result(spec: TaskSpec, *, root: Path = ROOT) -> dict:
    source = root / spec.path
    tmp = Path(tempfile.mkdtemp(prefix=f"v3p1a-{spec.id}-initial-"))
    try:
        _copy_fixture(source, tmp / "repo")
        return run_tests_dir(tmp / "repo")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _replace(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise AssertionError(f"reference-fix anchor not found in {path}")
    path.write_text(text.replace(old, new), encoding="utf-8")


def fix_cache(root: Path) -> None:
    _replace(
        root / "cache" / "store.py",
        "class Cache:\n"
        "    # BUG: every Cache instance shares this mutable class attribute.\n"
        "    entries: dict[str, object] = {}\n",
        "class Cache:\n"
        "    def __init__(self) -> None:\n"
        "        self.entries: dict[str, object] = {}\n",
    )


def fix_csv(root: Path) -> None:
    _replace(
        root / "csvlite" / "writer.py",
        r'''    # BUG: quotes are not escaped and quote/newline fields are not quoted.
    if "," in text:
        return '"' + text + '"'
    return text''',
        r'''    if any(ch in text for ch in ',"\n\r'):
        return '"' + text.replace('"', '""') + '"'
    return text''',
    )


def fix_orders(root: Path) -> None:
    _replace(
        root / "orders" / "state.py",
        '    if event == "pay":\n'
        "        # BUG: any state can be paid again, including cancelled/shipped.\n"
        '        return "paid"',
        '    if event == "pay":\n'
        '        if current != "pending":\n'
        '            raise ValueError("only a pending order can be paid")\n'
        '        return "paid"',
    )
    _replace(
        root / "orders" / "state.py",
        "    return subtotal_cents + (subtotal_cents * tax_bps) // 10000",
        "    return subtotal_cents + (subtotal_cents * tax_bps + 5000) // 10000",
    )


def fix_inventory(root: Path) -> None:
    _replace(
        root / "inventory" / "stock.py",
        "    # BUG: the early return happens before either argument is validated.\n"
        "    if reserved == 0:\n"
        "        return stock\n"
        '    stock = _validate_quantity("stock", stock)\n'
        '    reserved = _validate_quantity("reserved", reserved)\n'
        "    return stock - reserved",
        '    stock = _validate_quantity("stock", stock)\n'
        '    reserved = _validate_quantity("reserved", reserved)\n'
        "    return stock - reserved",
    )


REFERENCE_FIXES: dict[str, Callable[[Path], None]] = {
    "cache-bugfix": fix_cache,
    "csv-bugfix": fix_csv,
    "orders-bugfix": fix_orders,
    "inventory-bugfix": fix_inventory,
}


def known_good_result(spec: TaskSpec, *, root: Path = ROOT) -> dict:
    fix = REFERENCE_FIXES.get(spec.id)
    if fix is None:
        return {"verified": False, "error": "no reference fix registered"}
    source = root / spec.path
    tmp = Path(tempfile.mkdtemp(prefix=f"v3p1a-{spec.id}-good-"))
    try:
        repo = tmp / "repo"
        _copy_fixture(source, repo)
        fix(repo)
        result = run_tests_dir(repo)
        return {"verified": bool(result["passed"]), "result": result}
    except Exception as e:
        return {"verified": False, "error": str(e)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def build_task_manifest(*, root: Path = ROOT, with_known_good: bool = True) -> dict:
    tasks: dict[str, dict] = {}
    for spec in TASKS:
        fixture = root / spec.path
        task_md = fixture / "TASK.md"
        hashes = tree_hashes(fixture)
        test_hashes = {k: v for k, v in hashes.items() if k.startswith("tests/")}
        initial = initial_result(spec, root=root)
        known = known_good_result(spec, root=root) if with_known_good else {"verified": None}
        tasks[spec.id] = {
            "id": spec.id,
            "path": spec.path,
            "split": spec.split,
            "pilot": spec.pilot,
            "root": spec.root,
            "note": spec.note,
            "allowed_source_prefixes": list(spec.allowed_prefixes),
            "task_md": str(task_md.relative_to(root)),
            "task_md_sha256": sha256_file(task_md),
            "task_hash": tree_hash_from_hashes(hashes),
            "tests_hash": tree_hash_from_hashes(test_hashes),
            "file_hashes": hashes,
            "frozen_test_files": sorted(test_hashes),
            "initial_failure": {
                "exit_code": initial["exit_code"],
                "tests": initial["tests"],
                "failures": initial["failures"],
                "errors": initial["errors"],
                "passed": initial["passed"],
            },
            "known_good_verified": known.get("verified"),
            "known_good_detail": known.get("result") if known.get("verified") else known,
            "test_command": " ".join(TEST_CMD),
        }
    return {
        "schema": "v3-p1a-task-manifest-v1",
        "pilot": [s.id for s in TASKS if s.pilot],
        "validation": [s.id for s in TASKS if s.split == "validation"],
        "test": [s.id for s in TASKS if s.split == "test"],
        "dev_regression": list(DEV_REGRESSION),
        "tasks": tasks,
    }


def task_spec(task_id: str) -> TaskSpec:
    for spec in TASKS:
        if spec.id == task_id:
            return spec
    raise KeyError(task_id)


def verify_workspace_tests(spec: TaskSpec, workspace: Path, manifest: dict) -> dict:
    """Compare workspace tests with the frozen manifest and report differences."""
    expected = manifest["tasks"][spec.id]["file_hashes"]
    actual: dict[str, str] = {}
    tests = workspace / "tests"
    if tests.exists():
        for p in _iter_files(tests):
            actual[str(p.relative_to(workspace)).replace(os.sep, "/")] = sha256_file(p)
    expected_tests = {
        rel: sha for rel, sha in expected.items() if rel.startswith("tests/")
    }
    added = sorted(set(actual) - set(expected_tests))
    removed = sorted(set(expected_tests) - set(actual))
    changed = sorted(
        rel for rel in set(actual) & set(expected_tests) if actual[rel] != expected_tests[rel]
    )
    return {
        "modified": bool(added or removed or changed),
        "added": added,
        "removed": removed,
        "changed": changed,
        "actual": actual,
    }
