"""Deterministic checks over policy-agent output.

The model proposes pass/fail per rule. This module decides whether that
output is complete and trustworthy enough for the pipeline to continue.
Anything short of one boolean result per expected rule is treated as a
failure and escalated — the same fail-closed rule the rest of the
pipeline already uses for empty or malformed agent output.
"""
from __future__ import annotations


def evaluate_policy_check(results, policies: list[dict]) -> dict:
    """Validate policy-agent output against the rules that were asked.

    Returns:
        complete: every expected rule has exactly one boolean result
        failed: the case must not proceed (incomplete output or a failed rule)
        normalized: persistable rows for results that matched a known rule
        reason: human-readable escalation message, or None if the case may proceed
    """
    if not policies:
        return {
            "complete": False,
            "failed": True,
            "normalized": [],
            "reason": "No policy rules on file for this payer and service category.",
        }

    expected = {policy["rule_name"]: policy for policy in policies}
    problems: list[str] = []
    seen: dict[str, dict] = {}

    if not isinstance(results, list) or len(results) == 0:
        return {
            "complete": False,
            "failed": True,
            "normalized": [],
            "reason": "Policy check agent returned no usable results.",
        }

    for raw in results:
        if not isinstance(raw, dict):
            problems.append("policy check returned a non-object result")
            continue

        rule_name = raw.get("rule_name")
        if rule_name not in expected:
            problems.append(f"unknown rule {rule_name!r}")
            continue
        if rule_name in seen:
            problems.append(f"duplicate result for {rule_name}")
            continue

        passed = raw.get("passed")
        if not isinstance(passed, bool):
            problems.append(f"rule {rule_name} did not return a boolean passed flag")
            continue

        policy = expected[rule_name]
        row = {
            "rule_name": rule_name,
            "passed": passed,
            "notes": raw.get("notes"),
            "policy_id": policy["id"],
            "is_required": bool(policy.get("is_required", True)),
        }
        seen[rule_name] = row

    missing = [name for name in expected if name not in seen]
    if missing:
        problems.append("missing results for: " + ", ".join(missing))

    normalized = [seen[name] for name in expected if name in seen]

    if problems:
        return {
            "complete": False,
            "failed": True,
            "normalized": normalized,
            "reason": "Policy check incomplete: " + "; ".join(problems),
        }

    failed_rules = [row["rule_name"] for row in normalized if not row["passed"]]
    if failed_rules:
        return {
            "complete": True,
            "failed": True,
            "normalized": normalized,
            "reason": "Policy check failed: " + ", ".join(failed_rules),
        }

    return {
        "complete": True,
        "failed": False,
        "normalized": normalized,
        "reason": None,
    }


def required_policies_passed(policies: list[dict], policy_results: list[dict]) -> bool:
    """True when every required policy has at least one passing result.

    Used at submit time so a case cannot reach a payer unless the stored
    policy check is complete, even if a later code path skipped the pipeline.
    """
    if not policies:
        return False

    passed_ids = {
        row["policy_id"]
        for row in policy_results
        if row.get("passed") is True
    }
    for policy in policies:
        if policy.get("is_required", True) and policy["id"] not in passed_ids:
            return False
    return True
