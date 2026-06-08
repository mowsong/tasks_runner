from pathlib import Path
import logging
import sys
import threading
import wx
import wx.aui as aui
from version import __version_tasks_runner__ as __version__

from models import QueueTask, PoolTask
from worker import (
    TaskRunnerThread,
    EVT_TASK_STARTED, EVT_TASK_FINISHED, EVT_TASK_LOG,
)
from ui.panel_input   import InputPanel,   EVT_ADD_TO_QUEUE, EVT_ADD_TO_POOL
from ui.panel_pool    import PoolPanel,    EVT_SEND_TO_QUEUE
from ui.panel_queue   import QueuePanel
from ui.panel_history import HistoryPanel
from ui.panel_console import ConsolePanel

from ui.panel_queue import (
    QueuePanel,
    EVT_QUEUE_PAUSE_RESUME,
    EVT_QUEUE_KILL_CURRENT,
    EVT_QUEUE_STOP_WHEN_IDLE,
    EVT_QUEUE_SEND_SELECTED_POOL,
)

log = logging.getLogger("TaskRunner")

# icons are in the icons directory relative to script entry point (main.py), so we compute the path relative to this file for convenience
ICON_DIR = Path(sys.argv[0]).resolve().parent / "icons"

class MainFrame(wx.Frame):
    def __init__(self):
        super().__init__(None, title=f"Script Runner v{__version__}", size=(1100, 820))
        self.SetMinSize((1080, 620))
        
        # App window icon
        app_ico = ICON_DIR / "tasks_runner.ico"
        if app_ico.exists():
            self.SetIcon(wx.Icon(str(app_ico), wx.BITMAP_TYPE_ICO))

        self._queue: list[QueueTask] = []
        self._lock  = threading.Lock()

        self.worker = TaskRunnerThread(self, self._queue, self._lock)
        self.worker.pause()

        self._mgr = aui.AuiManager(self)
        self._default_perspective = ""

        self._build_ui()
        self._build_menu()          # NEW
        self._bind_events()

        self.worker.start()
        log.info("Application started.")
        self.Centre()

    def _build_ui(self):
        self.input_panel   = InputPanel(self)
        self.pool_panel    = PoolPanel(self)
        self.queue_panel   = QueuePanel(self, self._queue, self._lock)
        self.history_panel = HistoryPanel(self)
        self.console_panel = ConsolePanel(self)

        self._mgr.AddPane(
            self.input_panel,
            aui.AuiPaneInfo()
            .Name("input").Caption("Add Task")
            .Top().Row(0).Position(0)
            .BestSize(-1, 110).MinSize(200, 110)
            .Resizable(False).CloseButton(False).MaximizeButton(False)
            .Gripper(False).CaptionVisible(True)
        )
        self._mgr.AddPane(
            self.pool_panel,
            aui.AuiPaneInfo()
            .Name("pool").Caption("Task Pool")
            .Left().Layer(1).Position(0)
            .BestSize(320, 400).MinSize(260, 200)
            .CloseButton(False)
        )
        self._mgr.AddPane(
            self.queue_panel,
            aui.AuiPaneInfo()
            .Name("queue").Caption("Task Queue")
            .CenterPane().CloseButton(False)
        )
        self._mgr.AddPane(
            self.history_panel,
            aui.AuiPaneInfo()
            .Name("history").Caption("Execution History")
            .Right().Layer(1).Position(0)
            .BestSize(360, 400).MinSize(280, 200)
            .CloseButton(False)
        )
        self._mgr.AddPane(
            self.console_panel,
            aui.AuiPaneInfo()
            .Name("console").Caption("Console")
            .Bottom().Layer(1).Position(0)
            .BestSize(-1, 230).MinSize(-1, 140)
            .CloseButton(False)
        )

        self._mgr.Update()
        self._default_perspective = self._mgr.SavePerspective()

        self.sb = self.CreateStatusBar(2)
        self.sb.SetStatusWidths([-1, 240])
        self._update_status()

    # NEW ----------------------------------------------------------------
    def _build_menu(self):
        mb = wx.MenuBar()

        m_file = wx.Menu()
        self.mi_save_queue = m_file.Append(wx.ID_ANY, "Save Queue...\tCtrl+S")
        self.mi_load_queue = m_file.Append(wx.ID_ANY, "Load Queue...\tCtrl+O")
        m_file.AppendSeparator()
        self.mi_exit = m_file.Append(wx.ID_EXIT, "Exit")
        mb.Append(m_file, "&File")

        m_task = wx.Menu()
        self.mi_pause = m_task.Append(wx.ID_ANY, "Pause / Resume Scheduling\tF5")
        self.mi_stop_idle = m_task.AppendCheckItem(wx.ID_ANY, "Stop When Idle")
        self.mi_kill = m_task.Append(wx.ID_ANY, "Kill Current Task\tCtrl+K")
        self.mi_send_back_pool = m_task.Append(wx.ID_ANY, "Send Selected Queue Task Back to Pool\tCtrl+B")
        mb.Append(m_task, "&Task")

        m_view = wx.Menu()
        self.mi_reset_panels = m_view.Append(wx.ID_ANY, "Reset Panels\tCtrl+R")
        mb.Append(m_view, "&View")

        self.SetMenuBar(mb)

        self.Bind(wx.EVT_MENU, lambda e: self.queue_panel._on_save(None), self.mi_save_queue)
        self.Bind(wx.EVT_MENU, lambda e: self.queue_panel._on_load(None), self.mi_load_queue)
        self.Bind(wx.EVT_MENU, self._on_toggle_scheduling, self.mi_pause)
        self.Bind(wx.EVT_MENU, self._on_menu_stop_idle, self.mi_stop_idle)
        self.Bind(wx.EVT_MENU, self._on_kill, self.mi_kill)
        self.Bind(wx.EVT_MENU, lambda e: self.queue_panel._on_send_to_pool(None), self.mi_send_back_pool)
        self.Bind(wx.EVT_MENU, self._on_reset_panels, self.mi_reset_panels)
        self.Bind(wx.EVT_MENU, lambda e: self.Close(), self.mi_exit)

    def _on_reset_panels(self, _event):
        if self._default_perspective:
            self._mgr.LoadPerspective(self._default_perspective, update=False)
            self._mgr.Update()
            self.Layout()
            log.info("AUI panels reset to default layout.")
    # --------------------------------------------------------------------

    def _on_close(self, event):
        if self._has_running():
            if wx.MessageBox(
                "A task is currently running.\nKill it and exit?",
                "Task Running",
                wx.YES_NO | wx.NO_DEFAULT | wx.ICON_WARNING, self,
            ) != wx.YES:
                return

        if self._has_pending():
            answer = wx.MessageBox(
                "There are pending tasks in the queue.\nSave the task list before closing?",
                "Pending Tasks",
                wx.YES_NO | wx.CANCEL | wx.CANCEL_DEFAULT | wx.ICON_QUESTION, self,
            )
            if answer == wx.CANCEL:
                return
            if answer == wx.YES:
                if not self.queue_panel.save_to_file():
                    return  # user cancelled save dialog

        log.info("Application closing.")
        self.worker.abort()
        self._mgr.UnInit()
        self.Destroy()

    def _bind_events(self):
        self.Bind(EVT_ADD_TO_QUEUE,  self._on_add_to_queue)
        self.Bind(EVT_ADD_TO_POOL,   self._on_add_to_pool)
        self.Bind(EVT_SEND_TO_QUEUE, self._on_send_to_queue)

        self.Bind(EVT_QUEUE_PAUSE_RESUME, self._on_toggle_scheduling)
        self.Bind(EVT_QUEUE_KILL_CURRENT, self._on_kill)
        self.Bind(EVT_QUEUE_STOP_WHEN_IDLE, self._on_queue_stop_when_idle)
        self.Bind(EVT_QUEUE_SEND_SELECTED_POOL, self._on_queue_send_selected_pool)

        self.Bind(EVT_TASK_STARTED,  self._on_task_started)
        self.Bind(EVT_TASK_FINISHED, self._on_task_finished)
        self.Bind(EVT_TASK_LOG,      self._on_task_log)

        self.Bind(wx.EVT_CLOSE, self._on_close)

        self.queue_panel.lb.Bind(wx.EVT_LISTBOX,   self._on_queue_select)
        self.history_panel.lb.Bind(wx.EVT_LISTBOX, self._on_history_select)
        self.pool_panel.lb.Bind(wx.EVT_LISTBOX,    self._on_pool_select)

    def _update_status(self):
        paused = self.worker.is_paused()
        self.sb.SetStatusText("Scheduling: PAUSED" if paused else "Scheduling: RUNNING", 1)

        # keep UI controls in sync if present
        if hasattr(self, "queue_panel") and hasattr(self.queue_panel, "set_scheduler_state"):
            self.queue_panel.set_scheduler_state(paused, getattr(self.worker, "_stop_when_idle", False))
        if hasattr(self, "mi_stop_idle"):
            self.mi_stop_idle.Check(bool(getattr(self.worker, "_stop_when_idle", False)))

    def _on_menu_stop_idle(self, _event):
        val = self.mi_stop_idle.IsChecked()
        self.worker.set_stop_when_idle(val)
        self._update_status()
        log.info(f"Stop-when-idle -> {val}")

    def _on_queue_stop_when_idle(self, event):
        self.worker.set_stop_when_idle(bool(event.enabled))
        self._update_status()
        log.info(f"Stop-when-idle -> {bool(event.enabled)}")

    def _on_queue_send_selected_pool(self, event):
        for task in event.tasks:
            self.pool_panel.add_task(task)
            log.info(f"Sent from queue back to pool: {task.display_text()}")

    def _on_toggle_stop_idle(self, _event):
        # Backward-compatible call path
        val = not self.worker._stop_when_idle
        self.worker.set_stop_when_idle(val)
        self._update_status()
        log.info(f"Stop-when-idle -> {val}")

    def on_auto_paused(self):
        self._update_status()

    def _on_kill(self, _event):
        if not self.worker.kill_current_task():
            wx.MessageBox("No running task to kill.", "Info", wx.OK | wx.ICON_INFORMATION, self)

    def _on_task_started(self, _event):
        self.queue_panel.refresh()
        self._update_status()

    def _on_task_log(self, event):
        task = self.queue_panel.selected_task()
        if task and task.id == event.task_id:
            self.console_panel.append_current(event.line)

    def _on_task_finished(self, event):
        task_id = event.task_id
        selected_before = self._get_selected_task()
        selected_id = selected_before.id if selected_before else None

        finished = None
        with self._lock:
            for t in self._queue:
                if t.id == task_id:
                    finished = t
                    break
            if finished:
                self._queue.remove(finished)

        if finished:
            self.history_panel.add_task(finished)

        self.queue_panel.refresh()
        self._update_status()

        if finished and selected_id == task_id:
            # if selected item just moved to history, show it in history console
            self.console_panel.set_history_text(finished.console_output)
            self.console_panel.clear_current()

    def _has_running(self) -> bool:
        with self._lock:
            return any(t.status == "Running" for t in self._queue)

    def _has_pending(self) -> bool:
        with self._lock:
            return any(t.status == "Pending" for t in self._queue)

    def _get_selected_task(self) -> QueueTask | None:
        q = self.queue_panel.selected_task()
        if q:
            return q
        return self.history_panel.selected_task()

    def _on_add_to_queue(self, event):
        for task in event.tasks:
            self.queue_panel.add_task(task)
            log.info(f"Added to queue: {task.command_text()}")

    def _on_add_to_pool(self, event):
        for task in event.tasks:
            self.pool_panel.add_task(task)
            log.info(f"Added to pool: {task.display_text()}")

    def _on_send_to_queue(self, event):
        for task in event.tasks:
            self.queue_panel.add_task(task)
            log.info(f"Sent from pool to queue: {task.command_text()}")

    def _on_queue_select(self, _event):
        task = self.queue_panel.selected_task()
        if task:
            self.history_panel.lb.SetSelection(wx.NOT_FOUND)
            self.console_panel.set_current_text(task.console_output)

    def _on_history_select(self, _event):
        task = self.history_panel.selected_task()
        if task:
            self.queue_panel.lb.SetSelection(wx.NOT_FOUND)
            self.console_panel.set_history_text(task.console_output)

    def _on_pool_select(self, _event):
        self.console_panel.clear_current()

    def _on_toggle_scheduling(self, _event):
        if self.worker.is_paused():
            self.worker.resume()
            log.info("Scheduling resumed.")
        else:
            self.worker.pause()
            log.info("Scheduling paused.")
        self._update_status()