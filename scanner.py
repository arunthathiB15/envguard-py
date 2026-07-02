"""
envguard/scanner.py
Scans Python files for os.getenv() / os.environ[] usage using AST.
"""

import ast
import os
from typing import List, Tuple


def scan_file(filepath: str) -> List[Tuple[str, int]]:
    """
    Scan a single Python file and return a list of (var_name, line_number)
    tuples for every environment variable reference found.

    Detects:
        os.getenv("VAR")
        os.getenv("VAR", "default")
        os.environ["VAR"]
        os.environ.get("VAR")
    """
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            source = f.read()
    except (IOError, OSError):
        return []

    try:
        tree = ast.parse(source, filename=filepath)
    except SyntaxError:
        return []

    found = []

    for node in ast.walk(tree):

        # os.getenv("VAR") or os.getenv("VAR", "default")
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "os"
            and node.func.attr == "getenv"
            and node.args
            and isinstance(node.args[0], ast.Constant)
        ):
            found.append((node.args[0].value, node.lineno))

        # os.environ["VAR"]
        elif (
            isinstance(node, ast.Subscript)
            and isinstance(node.value, ast.Attribute)
            and isinstance(node.value.value, ast.Name)
            and node.value.value.id == "os"
            and node.value.attr == "environ"
        ):
            # Python 3.8 uses ast.Index wrapper; 3.9+ uses the value directly
            slice_node = node.slice
            if isinstance(slice_node, ast.Index):
                slice_node = slice_node.value  # Python 3.8
            if isinstance(slice_node, ast.Constant):
                found.append((slice_node.value, node.lineno))

        # os.environ.get("VAR")
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Attribute)
            and isinstance(node.func.value.value, ast.Name)
            and node.func.value.value.id == "os"
            and node.func.value.attr == "environ"
            and node.func.attr == "get"
            and node.args
            and isinstance(node.args[0], ast.Constant)
        ):
            found.append((node.args[0].value, node.lineno))

    return found


def scan_directory(directory: str, extensions: Tuple[str, ...] = (".py",)) -> dict:
    """
    Recursively scan a directory for env var usages.

    Returns:
        {
            "VAR_NAME": [
                {"file": "path/to/file.py", "line": 12},
                ...
            ],
            ...
        }
    """
    results = {}
    skip_dirs = {".git", "__pycache__", ".venv", "venv", "env", "node_modules", "dist", "build"}

    for root, dirs, files in os.walk(directory):
        # Skip unwanted directories
        dirs[:] = [d for d in dirs if d not in skip_dirs]

        for filename in files:
            if not any(filename.endswith(ext) for ext in extensions):
                continue

            filepath = os.path.join(root, filename)
            rel_path = os.path.relpath(filepath, directory)

            for var_name, line_no in scan_file(filepath):
                if var_name not in results:
                    results[var_name] = []
                results[var_name].append({"file": rel_path, "line": line_no})

    return results
