"""
tests/test_envguard.py
Full test suite for envguard.
Run with: pytest tests/ -v
"""

import os
import pytest
import tempfile
from envguard.scanner import scan_file, scan_directory
from envguard.loader import load_env_file, find_env_file
from envguard.validator import validate
from envguard.guard import Guard, EnvGuardError


# ── Scanner tests ──────────────────────────────────────────────────────────────

class TestScanner:

    def _write_py(self, code):
        """Write code to a temp .py file and return the path."""
        f = tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False)
        f.write(code)
        f.close()
        return f.name

    def test_detects_os_getenv(self):
        path = self._write_py('import os\nval = os.getenv("DB_HOST")\n')
        result = scan_file(path)
        assert ("DB_HOST", 2) in result

    def test_detects_os_getenv_with_default(self):
        path = self._write_py('import os\nval = os.getenv("PORT", "8080")\n')
        result = scan_file(path)
        assert ("PORT", 2) in result

    def test_detects_os_environ_subscript(self):
        path = self._write_py('import os\nval = os.environ["API_KEY"]\n')
        result = scan_file(path)
        assert ("API_KEY", 2) in result

    def test_detects_os_environ_get(self):
        path = self._write_py('import os\nval = os.environ.get("SECRET")\n')
        result = scan_file(path)
        assert ("SECRET", 2) in result

    def test_detects_multiple_vars(self):
        code = (
            'import os\n'
            'host = os.getenv("DB_HOST")\n'
            'port = os.environ["PORT"]\n'
            'key  = os.environ.get("API_KEY")\n'
        )
        path = self._write_py(code)
        result = scan_file(path)
        names = [r[0] for r in result]
        assert "DB_HOST" in names
        assert "PORT" in names
        assert "API_KEY" in names

    def test_empty_file(self):
        path = self._write_py("")
        assert scan_file(path) == []

    def test_no_env_vars(self):
        path = self._write_py("x = 1 + 2\nprint(x)\n")
        assert scan_file(path) == []

    def test_scan_directory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            # Write two files
            with open(os.path.join(tmpdir, "a.py"), "w") as f:
                f.write('import os\nos.getenv("VAR_A")\n')
            with open(os.path.join(tmpdir, "b.py"), "w") as f:
                f.write('import os\nos.getenv("VAR_B")\nos.getenv("VAR_A")\n')

            result = scan_directory(tmpdir)
            assert "VAR_A" in result
            assert "VAR_B" in result
            assert len(result["VAR_A"]) == 2   # found in both files


# ── Loader tests ───────────────────────────────────────────────────────────────

class TestLoader:

    def _write_env(self, content):
        f = tempfile.NamedTemporaryFile(mode="w", suffix=".env", delete=False)
        f.write(content)
        f.close()
        return f.name

    def test_basic_key_value(self):
        path = self._write_env("DB_HOST=localhost\nPORT=5432\n")
        result = load_env_file(path)
        assert result["DB_HOST"] == "localhost"
        assert result["PORT"] == "5432"

    def test_ignores_comments(self):
        path = self._write_env("# This is a comment\nDB_HOST=localhost\n")
        result = load_env_file(path)
        assert "# This is a comment" not in result
        assert result["DB_HOST"] == "localhost"

    def test_strips_quotes(self):
        path = self._write_env('API_KEY="my-secret-key"\nTOKEN=\'abc123\'\n')
        result = load_env_file(path)
        assert result["API_KEY"] == "my-secret-key"
        assert result["TOKEN"] == "abc123"

    def test_handles_export_prefix(self):
        path = self._write_env("export DB_HOST=localhost\n")
        result = load_env_file(path)
        assert result["DB_HOST"] == "localhost"

    def test_ignores_blank_lines(self):
        path = self._write_env("\n\nDB_HOST=localhost\n\n")
        result = load_env_file(path)
        assert result == {"DB_HOST": "localhost"}

    def test_missing_file_returns_empty(self):
        result = load_env_file("/nonexistent/.env")
        assert result == {}

    def test_find_env_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env_path = os.path.join(tmpdir, ".env")
            with open(env_path, "w") as f:
                f.write("KEY=value\n")
            # Create a subdirectory and search from there
            subdir = os.path.join(tmpdir, "subdir")
            os.makedirs(subdir)
            found = find_env_file(subdir)
            assert found == env_path


# ── Validator tests ────────────────────────────────────────────────────────────

class TestValidator:

    def test_all_present(self):
        code_vars = {"DB_HOST": [{"file": "a.py", "line": 1}]}
        env_vars  = {"DB_HOST": "localhost"}
        report = validate(code_vars, env_vars)
        assert len(report.ok) == 1
        assert len(report.missing) == 0
        assert report.has_errors is False

    def test_missing_var(self):
        code_vars = {"API_KEY": [{"file": "a.py", "line": 1}]}
        env_vars  = {}
        report = validate(code_vars, env_vars)
        assert len(report.missing) == 1
        assert report.missing[0].name == "API_KEY"
        assert report.has_errors is True

    def test_unused_var(self):
        code_vars = {}
        env_vars  = {"UNUSED_VAR": "something"}
        report = validate(code_vars, env_vars, check_unused=True)
        assert len(report.unused) == 1
        assert report.unused[0].name == "UNUSED_VAR"

    def test_no_unused_when_disabled(self):
        code_vars = {}
        env_vars  = {"UNUSED_VAR": "something"}
        report = validate(code_vars, env_vars, check_unused=False)
        assert len(report.unused) == 0

    def test_sensitive_values_masked(self):
        code_vars = {"API_KEY": [{"file": "a.py", "line": 1}]}
        env_vars  = {"API_KEY": "supersecretkey"}
        report = validate(code_vars, env_vars)
        assert report.ok[0].value_preview.startswith("sup")
        assert "***" in report.ok[0].value_preview


# ── Guard tests ───────────────────────────────────────────────────────────────

class TestGuard:

    def setup_method(self):
        """Clean any test env vars before each test."""
        for key in ["TEST_HOST", "TEST_PORT", "TEST_DEBUG", "TEST_RATE"]:
            os.environ.pop(key, None)

    def test_require_passes_when_present(self):
        os.environ["TEST_HOST"] = "localhost"
        g = Guard()
        g.require("TEST_HOST")
        result = g.start()
        assert result["TEST_HOST"] == "localhost"

    def test_require_fails_when_missing(self):
        g = Guard()
        g.require("TEST_HOST")
        with pytest.raises(EnvGuardError, match="missing"):
            g.start()

    def test_require_fails_when_empty(self):
        os.environ["TEST_HOST"] = ""
        g = Guard()
        g.require("TEST_HOST")
        with pytest.raises(EnvGuardError, match="empty"):
            g.start()

    def test_typed_int(self):
        os.environ["TEST_PORT"] = "5432"
        g = Guard()
        g.typed("TEST_PORT", int)
        result = g.start()
        assert result["TEST_PORT"] == 5432
        assert isinstance(result["TEST_PORT"], int)

    def test_typed_int_fails_on_invalid(self):
        os.environ["TEST_PORT"] = "not-a-number"
        g = Guard()
        g.typed("TEST_PORT", int)
        with pytest.raises(EnvGuardError, match="cannot be converted"):
            g.start()

    def test_typed_bool_true_values(self):
        for val in ["true", "True", "1", "yes", "on"]:
            os.environ["TEST_DEBUG"] = val
            g = Guard()
            g.typed("TEST_DEBUG", bool)
            result = g.start()
            assert result["TEST_DEBUG"] is True

    def test_typed_bool_false_values(self):
        for val in ["false", "False", "0", "no", "off"]:
            os.environ["TEST_DEBUG"] = val
            g = Guard()
            g.typed("TEST_DEBUG", bool)
            result = g.start()
            assert result["TEST_DEBUG"] is False

    def test_typed_float(self):
        os.environ["TEST_RATE"] = "3.14"
        g = Guard()
        g.typed("TEST_RATE", float)
        result = g.start()
        assert result["TEST_RATE"] == pytest.approx(3.14)

    def test_check_returns_true_on_success(self):
        os.environ["TEST_HOST"] = "localhost"
        g = Guard()
        g.require("TEST_HOST")
        assert g.check() is True

    def test_check_returns_false_on_failure(self):
        g = Guard()
        g.require("TEST_HOST")   # not set
        assert g.check() is False

    def test_multiple_required(self):
        os.environ["TEST_HOST"] = "localhost"
        os.environ["TEST_PORT"] = "5432"
        g = Guard()
        g.require("TEST_HOST", "TEST_PORT")
        result = g.start()
        assert "TEST_HOST" in result
        assert "TEST_PORT" in result

    def test_error_message_lists_all_failures(self):
        g = Guard()
        g.require("TEST_HOST", "TEST_PORT")
        with pytest.raises(EnvGuardError) as exc_info:
            g.start()
        msg = str(exc_info.value)
        assert "TEST_HOST" in msg
        assert "TEST_PORT" in msg
