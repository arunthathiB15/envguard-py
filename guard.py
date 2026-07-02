"""
envguard/guard.py
Runtime guard — use inside your Python app to validate env vars at startup.

Usage:
    from envguard import guard

    guard.require("DB_HOST", "API_KEY", "SECRET_TOKEN")
    guard.typed("PORT", int)
    guard.typed("DEBUG", bool)
    guard.start()   # raises EnvGuardError if anything is missing/wrong
"""

import os
import sys
from typing import Any, Dict, List, Tuple, Type


class EnvGuardError(Exception):
    """Raised when required environment variables are missing or invalid."""
    pass


class Guard:
    """
    Fluent runtime validator for environment variables.

    Example:
        guard = Guard()
        guard.require("DB_HOST", "API_KEY")
        guard.typed("PORT", int)
        guard.start()
    """

    def __init__(self):
        self._required: List[str] = []
        self._typed: List[Tuple[str, Type]] = []
        self._errors: List[str] = []

    def require(self, *var_names: str) -> "Guard":
        """
        Mark one or more env vars as required.
        Raises EnvGuardError at .start() if any are missing or empty.

        Example:
            guard.require("DB_HOST", "API_KEY", "SECRET")
        """
        self._required.extend(var_names)
        return self

    def typed(self, var_name: str, expected_type: Type) -> "Guard":
        """
        Require that an env var can be cast to the given type.
        Supported types: int, float, bool

        For bool: "true", "1", "yes", "on" → True
                  "false", "0", "no", "off" → False

        Example:
            guard.typed("PORT", int)
            guard.typed("RATE_LIMIT", float)
            guard.typed("DEBUG", bool)
        """
        self._typed.append((var_name, expected_type))
        return self

    def start(self, exit_on_error: bool = False) -> Dict[str, Any]:
        """
        Run all validations. Call this once at app startup.

        Args:
            exit_on_error: If True, calls sys.exit(1) instead of raising.

        Returns:
            Dict of {var_name: value} for all validated vars.

        Raises:
            EnvGuardError: if any validation fails (and exit_on_error=False)
        """
        self._errors = []
        values = {}

        # ── Check required vars ───────────────────────────────────────────────
        for name in self._required:
            value = os.environ.get(name)
            if value is None:
                self._errors.append(f"  ❌ '{name}' is missing from environment")
            elif value.strip() == "":
                self._errors.append(f"  ❌ '{name}' is set but empty")
            else:
                values[name] = value

        # ── Check typed vars ──────────────────────────────────────────────────
        for name, expected_type in self._typed:
            raw = os.environ.get(name)
            if raw is None:
                self._errors.append(f"  ❌ '{name}' is missing (expected {expected_type.__name__})")
                continue

            try:
                if expected_type == bool:
                    parsed = _parse_bool(raw)
                else:
                    parsed = expected_type(raw)
                values[name] = parsed
            except (ValueError, TypeError):
                self._errors.append(
                    f"  ❌ '{name}' = '{raw}' cannot be converted to {expected_type.__name__}"
                )

        # ── Report ────────────────────────────────────────────────────────────
        if self._errors:
            message = "envguard: environment validation failed:\n" + "\n".join(self._errors)
            if exit_on_error:
                print(message, file=sys.stderr)
                sys.exit(1)
            raise EnvGuardError(message)

        return values

    def check(self) -> bool:
        """
        Run validations and return True if all pass, False otherwise.
        Never raises — useful for non-blocking checks.
        """
        try:
            self.start()
            return True
        except EnvGuardError:
            return False


def _parse_bool(value: str) -> bool:
    """Parse a string into a boolean."""
    v = value.strip().lower()
    if v in ("true", "1", "yes", "on"):
        return True
    if v in ("false", "0", "no", "off"):
        return False
    raise ValueError(f"Cannot parse '{value}' as bool")


# ── Module-level convenience instance ─────────────────────────────────────────
# Allows: from envguard import guard; guard.require("X").start()
guard = Guard()
