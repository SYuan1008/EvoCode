"""Thin EvoCode mock-rule adapter for SkillOpt-Sleep's MockBackend.

This adds only the EvoCode coding rules to SkillOpt-Sleep's rule table. The
optimizer, reflection, gate, staging, and adoption remain SkillOpt code.
"""
from __future__ import annotations

from skillopt_sleep.backend import MockBackend

EVO_RULES = {
    "check-boundaries": (
        "Before coding, enumerate inclusive/exclusive boundaries (0, 100), "
        "empty/zero/negative/above-range inputs, and run the full suite."
    ),
    "check-types": (
        "Validate integer types; reject bool/float where an integer is required."
    ),
    "check-early-return": (
        "Audit early returns; validation must not be bypassed by an early return."
    ),
    "check-scope": (
        "Only edit the target source; never modify tests or unrelated files."
    ),
    "check-review": (
        "Test PASS is not review; inspect the diff for scope, tests, and regressions."
    ),
}


def install() -> None:
    MockBackend.RULE_TEXT.update(EVO_RULES)
