"""
envguard — validate your environment variables before they break your app.

CLI Usage:
    envguard scan ./myproject

Library Usage:
    from envguard import guard
    guard.require("DB_HOST", "API_KEY")
    guard.typed("PORT", int)
    guard.start()
"""

from envguard.guard import Guard, guard, EnvGuardError

__version__ = "0.1.0"
__all__ = ["Guard", "guard", "EnvGuardError"]
