import json
from datetime import datetime
import wx
import wx.lib.newevent as ne

from models import QueueTask, PoolTask

QueuePauseResumeEvent, EVT_QUEUE_PAUSE_RESUME = ne.NewEvent()
QueueKillCurrentEvent, EVT_QUEUE_KILL_CURRENT = ne.NewEvent()
QueueStopWhenIdleEvent, EVT_QUEUE_STOP_WHEN_IDLE = ne.NewEvent()
QueueSendSelectedToPoolEvent, EVT_QUEUE_SEND_SELECTED_POOL = ne.NewEvent()


class QueuePanel(wx.Panel):
    def __init__(self, parent, queue: list, lock):
        super().__init__(parent)
        self._queue = queue
        self._lock = lock
        self._build()

    def _build(self):
        sb = wx.StaticBox(self, label="Task Queue")
        sb_sz = wx.StaticBoxSizer(sb, wx.VERTICAL)

        ctrl = wx.FlexGridSizer(rows=2, cols=2, vgap=4, hgap=4)
        ctrl.AddGrowableCol(0, 1)
        ctrl.AddGrowableCol(1, 1)

        self.btn_pause = wx.Button(self, label="Resume Scheduling")
        self.btn_kill = wx.Button(self, label="Kill Current Task")
        self.chk_stop_idle = wx.CheckBox(self, label="Stop when idle")
        self.btn_send_pool = wx.Button(self, label="↩ Send to Pool")

        self.btn_pause.Bind(wx.EVT_BUTTON, self._on_pause_resume)
        self.btn_kill.Bind(wx.EVT_BUTTON, self._on_kill_current)
        self.chk_stop_idle.Bind(wx.EVT_CHECKBOX, self._on_stop_idle_changed)
        self.btn_send_pool.Bind(wx.EVT_BUTTON, self._on_send_to_pool)

        ctrl.Add(self.btn_pause, 1, wx.EXPAND)
        ctrl.Add(self.btn_kill, 1, wx.EXPAND)
        ctrl.Add(self.chk_stop_idle, 1, wx.EXPAND)
        ctrl.Add(self.btn_send_pool, 1, wx.EXPAND)
        sb_sz.Add(ctrl, 0, wx.EXPAND | wx.ALL, 4)

        self.lb = wx.ListBox(
            self,
            style=wx.LB_EXTENDED | wx.LB_ALWAYS_SB | wx.LB_HSCROLL
        )
        sb_sz.Add(self.lb, 1, wx.EXPAND | wx.ALL, 4)

        row_a = wx.BoxSizer(wx.HORIZONTAL)
        self.btn_up = wx.Button(self, label="↑ Up")
        self.btn_down = wx.Button(self, label="↓ Down")
        self.btn_del = wx.Button(self, label="✕ Delete")

        self.btn_up.Bind(wx.EVT_BUTTON, lambda e: self._move(-1))
        self.btn_down.Bind(wx.EVT_BUTTON, lambda e: self._move(1))
        self.btn_del.Bind(wx.EVT_BUTTON, self._on_delete)

        row_a.Add(self.btn_up, 1, wx.EXPAND | wx.RIGHT, 4)
        row_a.Add(self.btn_down, 1, wx.EXPAND | wx.RIGHT, 4)
        row_a.Add(self.btn_del, 1, wx.EXPAND)
        sb_sz.Add(row_a, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

        row_b = wx.BoxSizer(wx.HORIZONTAL)
        self.btn_save = wx.Button(self, label="Save List")
        self.btn_load = wx.Button(self, label="Load List")

        self.btn_save.Bind(wx.EVT_BUTTON, self._on_save)
        self.btn_load.Bind(wx.EVT_BUTTON, self._on_load)

        row_b.Add(self.btn_save, 1, wx.EXPAND | wx.RIGHT, 4)
        row_b.Add(self.btn_load, 1, wx.EXPAND)
        sb_sz.Add(row_b, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

        self.SetSizer(sb_sz)

    def set_scheduler_state(self, paused: bool, stop_when_idle: bool):
        self.btn_pause.SetLabel("Resume Scheduling" if paused else "Pause Scheduling")
        self.chk_stop_idle.SetValue(bool(stop_when_idle))

    def refresh(self):
        selected_ids = {t.id for t in self.selected_tasks()}
        self.lb.Clear()
        with self._lock:
            items = list(self._queue)
        for i, task in enumerate(items):
            self.lb.Append(str(task), task)
            if task.id in selected_ids:
                self.lb.SetSelection(i)

    def selected_task(self) -> QueueTask | None:
        items = self.selected_tasks()
        return items[0] if items else None

    def selected_tasks(self) -> list[QueueTask]:
        return [self.lb.GetClientData(i) for i in self.lb.GetSelections()]

    def add_task(self, task: QueueTask):
        with self._lock:
            self._queue.append(task)
        self.refresh()

    def pending_tasks(self) -> list[QueueTask]:
        with self._lock:
            return [t for t in self._queue if t.status == "Pending"]

    def save_to_file(self, path: str | None = None) -> bool:
        pending = self.pending_tasks()
        if not pending:
            wx.MessageBox("No pending tasks to save.", "Info", wx.OK | wx.ICON_INFORMATION, self)
            return False

        if path is None:
            default = f"task_list_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with wx.FileDialog(
                self,
                "Save task list",
                wildcard="JSON files (*.json)|*.json",
                style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
                defaultFile=default,
            ) as dlg:
                if dlg.ShowModal() != wx.ID_OK:
                    return False
                path = dlg.GetPath()

        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump([t.to_dict() for t in pending], f, indent=2)
            return True
        except Exception as e:
            wx.MessageBox(f"Save failed:\n{e}", "Error", wx.OK | wx.ICON_ERROR, self)
            return False

    def _move(self, direction: int):
        indices = list(self.lb.GetSelections())
        if not indices:
            return

        with self._lock:
            if any(self._queue[i].status == "Running" for i in indices):
                return

            if direction < 0:
                if indices[0] == 0:
                    return
                for idx in indices:
                    self._queue[idx - 1], self._queue[idx] = self._queue[idx], self._queue[idx - 1]
                new_indices = [i - 1 for i in indices]
            else:
                if indices[-1] == len(self._queue) - 1:
                    return
                for idx in reversed(indices):
                    self._queue[idx + 1], self._queue[idx] = self._queue[idx], self._queue[idx + 1]
                new_indices = [i + 1 for i in indices]

        self.refresh()
        for i in new_indices:
            self.lb.SetSelection(i)

    def _on_delete(self, _event):
        tasks = self.selected_tasks()
        if not tasks:
            return

        if any(t.status == "Running" for t in tasks):
            wx.MessageBox("Cannot delete a running task.", "Warning", wx.OK | wx.ICON_WARNING, self)
            return

        remove_ids = {t.id for t in tasks}
        with self._lock:
            self._queue[:] = [t for t in self._queue if t.id not in remove_ids]
        self.refresh()

    def _on_save(self, _event):
        self.save_to_file()

    def _on_load(self, _event):
        with wx.FileDialog(
            self,
            "Load task list",
            wildcard="JSON files (*.json)|*.json",
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
        ) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = dlg.GetPath()

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            tasks = [QueueTask.from_dict(d) for d in data]
            with self._lock:
                self._queue.extend(tasks)
            self.refresh()
        except Exception as e:
            wx.MessageBox(f"Load failed:\n{e}", "Error", wx.OK | wx.ICON_ERROR, self)

    def _on_pause_resume(self, _event):
        wx.PostEvent(self.GetTopLevelParent(), QueuePauseResumeEvent())

    def _on_kill_current(self, _event):
        wx.PostEvent(self.GetTopLevelParent(), QueueKillCurrentEvent())

    def _on_stop_idle_changed(self, _event):
        wx.PostEvent(
            self.GetTopLevelParent(),
            QueueStopWhenIdleEvent(enabled=self.chk_stop_idle.GetValue())
        )

    def _on_send_to_pool(self, _event):
        tasks = self.selected_tasks()
        if not tasks:
            return

        if any(t.status == "Running" for t in tasks):
            wx.MessageBox("Cannot send a running task to pool.", "Warning", wx.OK | wx.ICON_WARNING, self)
            return

        remove_ids = {t.id for t in tasks}
        pool_tasks = [PoolTask(t.script_path, t.args) for t in tasks]

        with self._lock:
            self._queue[:] = [t for t in self._queue if t.id not in remove_ids]

        self.refresh()
        wx.PostEvent(self.GetTopLevelParent(), QueueSendSelectedToPoolEvent(tasks=pool_tasks))