import json
from datetime import datetime
import wx
import wx.lib.newevent as ne

from models import PoolTask, QueueTask

SendToQueueEvent, EVT_SEND_TO_QUEUE = ne.NewEvent()


class EditPoolTaskDialog(wx.Dialog):
    def __init__(self, parent, task: PoolTask):
        style = wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER | wx.MAXIMIZE_BOX
        super().__init__(parent, title="Edit Pool Task", style=style)
        self._task = task

        # use the length of the script path as a heuristic for dialog width
        _width = max(400, min(800, 100 + len(task.script_path) * 7))
        self.SetSize((_width, -1))

        root = wx.BoxSizer(wx.VERTICAL)

        row1 = wx.BoxSizer(wx.HORIZONTAL)
        row1.Add(wx.StaticText(self, label="Script:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        self.file_picker = wx.FilePickerCtrl(
            self,
            path=task.script_path,
            message="Select Script",
            wildcard=(
                "All supported (*.py;*.bat;*.cmd)|*.py;*.bat;*.cmd"
                "|Python files (*.py)|*.py"
                "|Batch files (*.bat;*.cmd)|*.bat;*.cmd"
                "|All files (*.*)|*.*"
            ),
            size=(300, -1),
            style=wx.FLP_USE_TEXTCTRL | wx.FLP_SMALL,
        )
        row1.Add(self.file_picker, 1, wx.EXPAND)

        row2 = wx.BoxSizer(wx.HORIZONTAL)
        row2.Add(wx.StaticText(self, label="Args:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)
        self.args_txt = wx.TextCtrl(self, value=task.args)
        row2.Add(self.args_txt, 1, wx.EXPAND)

        btns = self.CreateStdDialogButtonSizer(wx.OK | wx.CANCEL)

        root.Add(row1, 0, wx.EXPAND | wx.ALL, 8)
        root.Add(row2, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 8)
        root.Add(btns, 0, wx.EXPAND | wx.ALL, 8)

        self.SetSizer(root)
        
        # fit the dialog height to content (but keep the width)
        self.SetSize((self.GetSize().width, self.GetBestSize().height))
        

    def get_values(self) -> tuple[str, str]:
        return self.file_picker.GetPath().strip(), self.args_txt.GetValue().strip()


class PoolPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        self._pool: list[PoolTask] = []
        self._build()

    def _build(self):
        sb = wx.StaticBox(self, label="Task Pool  (reusable)")
        sb_sz = wx.StaticBoxSizer(sb, wx.VERTICAL)

        self.lb = wx.ListBox(
            self,
            style=wx.LB_EXTENDED | wx.LB_ALWAYS_SB | wx.LB_HSCROLL
        )
        self.lb.Bind(wx.EVT_LISTBOX_DCLICK, self._on_edit)

        sb_sz.Add(self.lb, 1, wx.EXPAND | wx.ALL, 4)

        btn_grid = wx.FlexGridSizer(rows=3, cols=2, vgap=4, hgap=4)
        btn_grid.AddGrowableCol(0, 1)
        btn_grid.AddGrowableCol(1, 1)

        self.btn_send = wx.Button(self, label="→ Send to Queue")
        self.btn_remove = wx.Button(self, label="✕ Remove")
        self.btn_edit = wx.Button(self, label="Edit")
        self.btn_save = wx.Button(self, label="Save Pool")
        self.btn_load = wx.Button(self, label="Load Pool")

        self.btn_send.Bind(wx.EVT_BUTTON, self._on_send)
        self.btn_remove.Bind(wx.EVT_BUTTON, self._on_remove)
        self.btn_edit.Bind(wx.EVT_BUTTON, self._on_edit)
        self.btn_save.Bind(wx.EVT_BUTTON, self._on_save)
        self.btn_load.Bind(wx.EVT_BUTTON, self._on_load)

        btn_grid.Add(self.btn_send, 1, wx.EXPAND)
        btn_grid.Add(self.btn_remove, 1, wx.EXPAND)
        btn_grid.Add(self.btn_edit, 1, wx.EXPAND)
        btn_grid.AddSpacer(1)
        btn_grid.Add(self.btn_save, 1, wx.EXPAND)
        btn_grid.Add(self.btn_load, 1, wx.EXPAND)

        sb_sz.Add(btn_grid, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)
        self.SetSizer(sb_sz)

    def add_task(self, task: PoolTask):
        self._pool.append(task)
        self._refresh()

    def get_pool(self) -> list[PoolTask]:
        return list(self._pool)

    def set_pool(self, tasks: list[PoolTask]):
        self._pool = list(tasks)
        self._refresh()

    def _refresh(self):
        selected_ids = {t.id for t in self.selected_tasks()}
        self.lb.Clear()
        for i, task in enumerate(self._pool):
            self.lb.Append(task.display_text(), task)
            if task.id in selected_ids:
                self.lb.SetSelection(i)

    def _selected_task(self) -> PoolTask | None:
        items = self.selected_tasks()
        return items[0] if items else None

    def selected_tasks(self) -> list[PoolTask]:
        return [self.lb.GetClientData(i) for i in self.lb.GetSelections()]

    def _on_send(self, _event):
        tasks = self.selected_tasks()
        if not tasks:
            return
        queue_tasks = [QueueTask(t.script_path, t.args) for t in tasks]
        wx.PostEvent(self.GetTopLevelParent(), SendToQueueEvent(tasks=queue_tasks))

    def _on_remove(self, _event):
        tasks = self.selected_tasks()
        if not tasks:
            return
        remove_ids = {t.id for t in tasks}
        self._pool = [t for t in self._pool if t.id not in remove_ids]
        self._refresh()

    def _on_edit(self, _event):
        task = self._selected_task()
        if task is None:
            return
        if len(self.selected_tasks()) != 1:
            wx.MessageBox("Select a single pool task to edit.", "Edit Task", wx.OK | wx.ICON_INFORMATION, self)
            return

        dlg = EditPoolTaskDialog(self, task)
        try:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path, args = dlg.get_values()
        finally:
            dlg.Destroy()

        if not path:
            wx.MessageBox("Script path cannot be empty.", "Error", wx.OK | wx.ICON_ERROR, self)
            return

        task.script_path = path
        task.args = args
        task.task_type = task.task_type = __import__("models").detect_task_type(path)
        self._refresh()

    def _on_save(self, _event):
        if not self._pool:
            wx.MessageBox("Pool is empty.", "Info", wx.OK | wx.ICON_INFORMATION, self)
            return

        default = f"task_pool_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with wx.FileDialog(
            self,
            "Save task pool",
            wildcard="JSON files (*.json)|*.json",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
            defaultFile=default,
        ) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = dlg.GetPath()

        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump([t.to_dict() for t in self._pool], f, indent=2)
            wx.MessageBox("Pool saved.", "OK", wx.OK | wx.ICON_INFORMATION, self)
        except Exception as e:
            wx.MessageBox(f"Save failed:\n{e}", "Error", wx.OK | wx.ICON_ERROR, self)

    def _on_load(self, _event):
        with wx.FileDialog(
            self,
            "Load task pool",
            wildcard="JSON files (*.json)|*.json",
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST,
        ) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = dlg.GetPath()

        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._pool.extend(PoolTask.from_dict(d) for d in data)
            self._refresh()
        except Exception as e:
            wx.MessageBox(f"Load failed:\n{e}", "Error", wx.OK | wx.ICON_ERROR, self)