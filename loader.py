"""
envguard/loader.py
Loads .env files and returns the set of defined variable names.
"""

import os
from typing import Dict, Optional


def load_env_file(filepath: str) -> Dict[str, str]:
    """
    Parse a .env file and return a dict of {VAR_NAME: value}.

    Handles:
        KEY=value
        KEY="value with spaces"
        KEY='value'
        # comments
        export KEY=value
        blank lines
    """
    env_vars = {}

    if not os.path.exists(filepath):
        return env_vars

    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        for line_no, line in enumerate(f, 1):
            line = line.strip()

            # Skip blank lines and comments
            if not line or line.startswith("#"):
                continue

            # Remove 'export ' prefix (common in bash-style .env files)
            if line.startswith("export "):
                line = line[7:].strip()

            # Split on first = only
            if "=" not in line:
                continue

            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()

            # Strip surrounding quotes
            if len(value) >= 2:
                if (value[0] == '"' and value[-1] == '"') or \
                   (value[0] == "'" and value[-1] == "'"):
                    value = value[1:-1]

            if key:
                env_vars[key] = value

    return env_vars


def find_env_file(directory: str, filename: str = ".env") -> Optional[str]:
    """Search for a .env file starting from directory, walking up to root."""
    current = os.path.abspath(directory)

    while True:
        candidate = os.path.join(current, filename)
        if os.path.exists(candidate):
            return candidate

        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent

    return None
