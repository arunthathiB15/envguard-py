"""
envguard/cli.py
CLI entry point — 'envguard scan' command.
"""

import sys
import os
from envguard.scanner import scan_directory
from envguard.loader import load_env_file, find_env_file
from envguard.validator import validate

HELP = """
🛡️  envguard — validate your environment variables

Usage:
  envguard scan [path] [options]

Arguments:
  path              Directory to scan (default: current directory)

Options:
  --env FILE        Path to .env file (default: auto-detect)
  --no-unused       Don't report .env vars unused in code
  --strict          Exit with code 1 if any vars are missing
  -h, --help        Show this help message

Examples:
  envguard scan .
  envguard scan ./myproject --env .env.production
  envguard scan . --strict
"""


def main():
    args = sys.argv[1:]

    if not args or args[0] in ("-h", "--help"):
        print(HELP)
        return

    if args[0] != "scan":
        print(f"❌ Unknown command: '{args[0]}'")
        print("Run 'envguard --help' for usage.")
        sys.exit(1)

    # ── Parse args ────────────────────────────────────────────────────────────
    scan_path = "."
    env_file = None
    check_unused = True
    strict = False

    i = 1
    while i < len(args):
        arg = args[i]
        if arg == "--env" and i + 1 < len(args):
            env_file = args[i + 1]
            i += 2
        elif arg == "--no-unused":
            check_unused = False
            i += 1
        elif arg == "--strict":
            strict = True
            i += 1
        elif not arg.startswith("--"):
            scan_path = arg
            i += 1
        else:
            print(f"⚠️  Unknown option: {arg}")
            i += 1

    scan_path = os.path.abspath(scan_path)

    # ── Find .env ─────────────────────────────────────────────────────────────
    if env_file:
        if not os.path.exists(env_file):
            print(f"❌ .env file not found: {env_file}")
            sys.exit(1)
        env_path = env_file
    else:
        env_path = find_env_file(scan_path)

    print(f"\n🛡️  envguard scan\n")
    print(f"  📁 Scanning : {scan_path}")
    if env_path:
        print(f"  📄 .env file: {env_path}")
    else:
        print(f"  ⚠️  No .env file found — all vars will show as missing")
    print()

    # ── Scan + validate ───────────────────────────────────────────────────────
    code_vars = scan_directory(scan_path)
    env_vars = load_env_file(env_path) if env_path else {}
    report = validate(code_vars, env_vars, check_unused=check_unused)

    # ── Print report ──────────────────────────────────────────────────────────
    if not code_vars:
        print("  No environment variable usage found in Python files.")
        return

    # OK vars
    for var in report.ok:
        usages = var.usages
        locations = ", ".join(f"{u['file']}:{u['line']}" for u in usages[:2])
        extra = f" (+{len(usages)-2} more)" if len(usages) > 2 else ""
        print(f"  ✅ {var.name:<30} → {var.value_preview}  ({locations}{extra})")

    # Missing vars
    for var in report.missing:
        usages = var.usages
        locations = ", ".join(f"{u['file']}:{u['line']}" for u in usages[:2])
        extra = f" (+{len(usages)-2} more)" if len(usages) > 2 else ""
        print(f"  ❌ {var.name:<30} → MISSING  ({locations}{extra})")

    # Unused vars
    if check_unused:
        for var in report.unused:
            print(f"  ⚠️  {var.name:<30} → in .env but not used in code")

    # ── Summary ───────────────────────────────────────────────────────────────
    print()
    print(f"  Results: {len(report.ok)} ok  |  {len(report.missing)} missing  |  {len(report.unused)} unused")
    print()

    if report.missing:
        print("  💡 Add the missing variables to your .env file.\n")
        if strict:
            sys.exit(1)
    else:
        print("  🎉 All environment variables are accounted for!\n")


if __name__ == "__main__":
    main()
