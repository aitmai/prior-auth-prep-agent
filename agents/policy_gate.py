"""
Policy gate — the deterministic check between the policy check agent and the
draft agent. This code, not the model, decides whether a case may proceed.

It fails closed. It starts from the payer's rules on file, not from whatever
the model returned, and every rule needs exactly one verdict of literally
true. A rule the model skipped, renamed, or answered ambiguously is
"unresolved" and goes to a human, just like a failed one.
"""
from collections import Counter
from dataclasses import dataclass

UNRESOLVED_NOTE = "No usable verdict from the policy check agent — needs human review."


@dataclass(frozen=True)
class RuleVerdict:
    policy: dict
    passed: bool
    resolved: bool
    notes: str | None


@dataclass(frozen=True)
class GateDecision:
    verdicts: list[RuleVerdict]     # one per policy on file, in order
    unexpected_rules: list[str]     # returned by the model, not on file

    @property
    def can_proceed(self) -> bool:
        return (
            bool(self.verdicts)
            and all(v.passed for v in self.verdicts)
            and not self.unexpected_rules
        )

    @property
    def reason(self) -> str:
        """Why the case was stopped. Empty when it can proceed."""
        if not self.verdicts:
            return "No policy rules to check."
        failed = [v.policy["rule_name"] for v in self.verdicts if v.resolved and not v.passed]
        unresolved = [v.policy["rule_name"] for v in self.verdicts if not v.resolved]
        parts = []
        if failed:
            parts.append(f"Policy check failed: {', '.join(failed)}")
        if unresolved:
            parts.append(f"No usable verdict for: {', '.join(unresolved)}")
        if self.unexpected_rules:
            parts.append(f"Agent returned rules not on file: {', '.join(self.unexpected_rules)}")
        return "; ".join(parts)


def evaluate(policies: list[dict], results: list[dict]) -> GateDecision:
    """Match the model's results against the payer's rules on file."""
    name_counts = Counter(p["rule_name"] for p in policies)
    verdicts = [_verdict_for(p, name_counts, results) for p in policies]
    # A list, not a set: the model may return an unhashable rule_name.
    known_names = list(name_counts)
    unexpected = [str(r.get("rule_name")) for r in results if r.get("rule_name") not in known_names]
    return GateDecision(verdicts, unexpected)


def _verdict_for(policy, name_counts, results) -> RuleVerdict:
    name = policy["rule_name"]
    matches = [r for r in results if r.get("rule_name") == name]

    # Two policies sharing a name can't be told apart in the model's output.
    if name_counts[name] != 1 or len(matches) != 1:
        return RuleVerdict(policy, passed=False, resolved=False, notes=UNRESOLVED_NOTE)

    passed = matches[0].get("passed")
    # Only a real JSON boolean counts: bool("false") is True in Python.
    if not isinstance(passed, bool):
        return RuleVerdict(policy, passed=False, resolved=False, notes=UNRESOLVED_NOTE)

    notes = matches[0].get("notes")
    return RuleVerdict(policy, passed, resolved=True, notes=notes if isinstance(notes, str) else None)
