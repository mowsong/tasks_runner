import os
import uuid
from datetime import datetime

TASK_TYPE_PYTHON = "python"
TASK_TYPE_BATCH  = "batch"

def detect_task_type(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext in (".bat", ".cmd"):
        return TASK_TYPE_BATCH
    return TASK_TYPE_PYTHON


class PoolTask:
    """A reusable task definition stored in the pool."""
    def __init__(self, script_path: str, args: str = ""):
        self.id          = uuid.uuid4()
        self.script_path = script_path
        self.args        = args
        self.task_type   = detect_task_type(script_path)

    def display_text(self) -> str:
        prefix = "py" if self.task_type == TASK_TYPE_PYTHON else "bat"
        base   = os.path.basename(self.script_path)
        txt    = f"[{prefix}] {base}"
        if self.args:
            txt += f"  {self.args}"
        return txt

    def to_dict(self) -> dict:
        return {"script_path": self.script_path, "args": self.args}

    @staticmethod
    def from_dict(d: dict) -> "PoolTask":
        return PoolTask(d["script_path"], d.get("args", ""))


class QueueTask:
    """A single execution instance created from a PoolTask or directly."""
    def __init__(self, script_path: str, args: str = ""):
        self.id             = uuid.uuid4()
        self.script_path    = script_path
        self.args           = args
        self.task_type      = detect_task_type(script_path)
        self.status         = "Pending"
        self.return_code    = None
        self.console_output = ""
        self.started_at: datetime | None = None
        self.ended_at:   datetime | None = None

    def command_text(self) -> str:
        prefix = "py" if self.task_type == TASK_TYPE_PYTHON else "bat"
        base   = os.path.basename(self.script_path)
        txt    = f"[{prefix}] {base}"
        if self.args:
            txt += f"  {self.args}"
        return txt

    def __str__(self) -> str:
        if self.status == "Pending":
            return self.command_text()
        return f"[{self.status}] {self.command_text()}"

    def to_dict(self) -> dict:
        return {"script_path": self.script_path, "args": self.args}

    @staticmethod
    def from_dict(d: dict) -> "QueueTask":
        return QueueTask(d["script_path"], d.get("args", ""))