# App registry used by bump_version.py:
#   CLI app name -> variable name in this file
APP_KEYS = {
    "tasks_runner": "__version_tasks_runner__",
}

# Optional aliases for CLI convenience
APP_ALIASES = {
    "diff": "diff_tool",
    "merge_tool": "merge",
}

__version_tasks_runner__ = "0.1.0"
