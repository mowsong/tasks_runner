import sys
import subprocess
import shlex
import threading
import logging
from datetime import datetime
import wx
import wx.lib.newevent as ne
import shutil

from models import QueueTask, TASK_TYPE_BATCH

log = logging.getLogger("TaskRunner")

TaskStartedEvent,  EVT_TASK_STARTED  = ne.NewEvent()
TaskFinishedEvent, EVT_TASK_FINISHED = ne.NewEvent()
TaskLogEvent,      EVT_TASK_LOG      = ne.NewEvent()


class TaskRunnerThread(threading.Thread):
    def __init__(self, notify_window, task_queue: list, lock: threading.Lock):
        super().__init__()
        self.notify_window   = notify_window
        self.task_queue      = task_queue
        self.lock            = lock
        self._want_abort     = False
        self._paused         = threading.Event()
        self._state_lock     = threading.Lock()
        self._stop_when_idle = False
        self.current_process = None
        self.current_task_id = None
        self._killed_task_id = None
        self.daemon          = True

    # ------------------------------------------------------------------ control
    def pause(self):
        self._paused.set()

    def resume(self):
        self._paused.clear()
        self._stop_when_idle = False

    def is_paused(self) -> bool:
        return self._paused.is_set()

    def set_stop_when_idle(self, value: bool):
        self._stop_when_idle = value

    def kill_current_task(self) -> bool:
        with self._state_lock:
            proc    = self.current_process
            task_id = self.current_task_id
        if proc and proc.poll() is None:
            self._killed_task_id = task_id
            try:
                proc.kill()
                log.warning(f"Task {task_id} killed by user.")
                return True
            except Exception as e:
                log.error(f"Failed to kill task {task_id}: {e}")
        return False

    def abort(self):
        self._want_abort = True
        self.kill_current_task()

    # ------------------------------------------------------------------ loop
    def run(self):
        log.info("Runner thread started.")
        while not self._want_abort:
            if self._paused.is_set():
                wx.MilliSleep(100)
                continue

            task = self._next_pending()

            if not task:
                if self._stop_when_idle:
                    log.info("No pending tasks – auto-pausing.")
                    self._paused.set()
                    wx.CallAfter(self.notify_window.on_auto_paused)
                wx.MilliSleep(100)
                continue

            self._run_task(task)

        log.info("Runner thread stopped.")

    def _next_pending(self) -> QueueTask | None:
        with self.lock:
            for t in self.task_queue:
                if t.status == "Pending":
                    return t
        return None

    def _run_task(self, task: QueueTask):
        task.status     = "Running"
        task.started_at = datetime.now()
        log.info(f"Starting: {task.command_text()}")
        wx.PostEvent(self.notify_window, TaskStartedEvent(task_id=task.id))

        try:
            cmd = self._build_cmd(task)
            
            # Suppress console window on Windows
            creation_flags = 0
            if sys.platform == "win32":
                creation_flags = subprocess.CREATE_NO_WINDOW

            with self._state_lock:
                self.current_task_id = task.id
                self.current_process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    shell=(task.task_type == TASK_TYPE_BATCH),
                    creationflags=creation_flags,
                )

            for line in self.current_process.stdout:
                task.console_output += line
                wx.PostEvent(self.notify_window, TaskLogEvent(task_id=task.id, line=line))

            rc               = self.current_process.wait()
            task.return_code = rc

            if self._killed_task_id == task.id:
                task.status = "Killed"
            else:
                task.status = "Completed" if rc == 0 else f"Failed (rc={rc})"

            log.info(f"Finished: {task.command_text()} -> {task.status}")

        except Exception as e:
            task.status          = f"Error: {e}"
            task.return_code     = -1
            task.console_output += f"\n[Runner Error] {e}\n"
            log.error(f"Task error ({task.command_text()}): {e}")

        finally:
            task.ended_at = datetime.now()
            if self._killed_task_id == task.id:
                self._killed_task_id = None
            with self._state_lock:
                self.current_process = None
                self.current_task_id = None

        wx.PostEvent(self.notify_window, TaskFinishedEvent(task_id=task.id))

    @staticmethod
    def _build_cmd(task: QueueTask) -> list[str]:
        if task.task_type == TASK_TYPE_BATCH:
            cmd = [task.script_path]
        else:
            # Find system python to avoid PyInstaller recursion issue
            python_exe = shutil.which('python')
            if not python_exe:
                raise FileNotFoundError("Could not find 'python' in the system's PATH. Please ensure Python is installed and accessible.")
            cmd = [python_exe, task.script_path]
        if task.args:
            cmd.extend(shlex.split(task.args))
        return cmd