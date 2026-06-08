import wx
from datetime import datetime
from models import QueueTask


class HistoryPanel(wx.Panel):
    """Shows completed/failed/killed tasks with timestamps."""

    def __init__(self, parent):
        super().__init__(parent)
        self._history: list[QueueTask] = []
        self._build()

    def _build(self):
        sb    = wx.StaticBox(self, label="Execution History")
        sb_sz = wx.StaticBoxSizer(sb, wx.VERTICAL)

        self.lb = wx.ListBox(
            self,
            style=wx.LB_SINGLE | wx.LB_ALWAYS_SB | wx.LB_HSCROLL
        )
        sb_sz.Add(self.lb, 1, wx.EXPAND | wx.ALL, 4)

        btn_row = wx.BoxSizer(wx.HORIZONTAL)
        self.btn_save  = wx.Button(self, label="Save History")
        self.btn_clear = wx.Button(self, label="Clear History")
        self.btn_save.Bind(wx.EVT_BUTTON,  self._on_save)
        self.btn_clear.Bind(wx.EVT_BUTTON, self._on_clear)
        btn_row.Add(self.btn_save,  1, wx.EXPAND | wx.RIGHT, 4)
        btn_row.Add(self.btn_clear, 1, wx.EXPAND)
        sb_sz.Add(btn_row, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

        self.SetSizer(sb_sz)

    # ------------------------------------------------------------------ public
    def add_task(self, task: QueueTask):
        self._history.append(task)
        self.lb.Append(self._item_text(task), task)

    def get_history(self) -> list[QueueTask]:
        return list(self._history)

    def selected_task(self) -> QueueTask | None:
        idx = self.lb.GetSelection()
        if idx == wx.NOT_FOUND:
            return None
        return self.lb.GetClientData(idx)

    def clear(self):
        self._history.clear()
        self.lb.Clear()

    # ------------------------------------------------------------------ private
    @staticmethod
    def _fmt(dt: datetime | None) -> str:
        return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else "-"

    def _item_text(self, task: QueueTask) -> str:
        return (
            f"[{task.status}] {task.command_text()} | "
            f"Start: {self._fmt(task.started_at)} | "
            f"End: {self._fmt(task.ended_at)}"
        )

    def _on_save(self, _event):
        if not self._history:
            wx.MessageBox("History is empty.", "Info", wx.OK | wx.ICON_INFORMATION, self)
            return
        default = f"execution_history_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with wx.FileDialog(
            self, "Save execution history",
            wildcard="Text files (*.txt)|*.txt|All files (*.*)|*.*",
            style=wx.FD_SAVE | wx.FD_OVERWRITE_PROMPT,
            defaultFile=default,
        ) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            path = dlg.GetPath()
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("Execution History\n" + "=" * 80 + "\n")
                for i, task in enumerate(self._history, 1):
                    f.write(f"{i}. {task.command_text()}\n")
                    f.write(f"   Status    : {task.status}\n")
                    f.write(f"   ReturnCode: {task.return_code}\n")
                    f.write(f"   Start     : {self._fmt(task.started_at)}\n")
                    f.write(f"   End       : {self._fmt(task.ended_at)}\n")
                    f.write("   Output:\n")
                    out = task.console_output.rstrip() or "(no output)"
                    for line in out.splitlines():
                        f.write(f"     {line}\n")
                    f.write("-" * 80 + "\n")
            wx.MessageBox("History saved.", "OK", wx.OK | wx.ICON_INFORMATION, self)
        except Exception as e:
            wx.MessageBox(f"Save failed:\n{e}", "Error", wx.OK | wx.ICON_ERROR, self)

    def _on_clear(self, _event):
        if wx.MessageBox(
            "Clear all execution history?", "Confirm",
            wx.YES_NO | wx.NO_DEFAULT | wx.ICON_QUESTION, self
        ) != wx.YES:
            return
        self.clear()