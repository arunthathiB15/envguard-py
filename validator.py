"""
envguard/validator.py
Compares env vars found in code vs .env file and produces a report.
"""

from typing import Dict, List, Set
from dataclasses import dataclass, field


@dataclass
class EnvVarStatus:
    name: str
    status: str          # "ok", "missing", "unused"
    usages: List[dict] = field(default_factory=list)   # [{file, line}, ...]
    value_preview: str = ""   # first few chars of value (masked if sensitive)


@dataclass
class ValidationReport:
    ok: List[EnvVarStatus] = field(default_factory=list)
    missing: List[EnvVarStatus] = field(default_factory=list)
    unused: List[EnvVarStatus] = field(default_factory=list)

    @property
    def has_errors(self):
        return len(self.missing) > 0

    @property
    def total_vars(self):
        return len(self.ok) + len(self.missing)


# Names that look sensitive — mask their values in output
SENSITIVE_KEYWORDS = {
    "key", "secret", "password", "passwd", "token",
    "auth", "api", "private", "credential", "pwd"
}


def _mask_value(name: str, value: str) -> str:
    """Show first 3 chars then asterisks for sensitive-looking vars."""
    name_lower = name.lower()
    is_sensitive = any(kw in name_lower for kw in SENSITIVE_KEYWORDS)
    if is_sensitive and len(value) > 3:
        return value[:3] + "*" * (len(value) - 3)
    return value if value else "(empty)"


def validate(
    code_vars: Dict[str, List[dict]],
    env_vars: Dict[str, str],
    check_unused: bool = True,
) -> ValidationReport:
    """
    Compare vars found in code vs vars defined in .env file.

    Args:
        code_vars    : {VAR_NAME: [{file, line}, ...]} from scanner
        env_vars     : {VAR_NAME: value} from loader
        check_unused : Also report .env vars not used in code

    Returns:
        ValidationReport with ok / missing / unused lists
    """
    report = ValidationReport()
    code_var_names: Set[str] = set(code_vars.keys())
    env_var_names: Set[str] = set(env_vars.keys())

    # ── OK: in both code and .env ─────────────────────────────────────────────
    for name in sorted(code_var_names & env_var_names):
        value = env_vars[name]
        report.ok.append(EnvVarStatus(
            name=name,
            status="ok",
            usages=code_vars[name],
            value_preview=_mask_value(name, value),
        ))

    # ── Missing: used in code but not in .env ─────────────────────────────────
    for name in sorted(code_var_names - env_var_names):
        report.missing.append(EnvVarStatus(
            name=name,
            status="missing",
            usages=code_vars[name],
        ))

    # ── Unused: in .env but not used in code ──────────────────────────────────
    if check_unused:
        for name in sorted(env_var_names - code_var_names):
            value = env_vars[name]
            report.unused.append(EnvVarStatus(
                name=name,
                status="unused",
                value_preview=_mask_value(name, value),
            ))

    return report
