import os
import wx
import wx.lib.newevent as ne
from models import PoolTask, QueueTask


class InputPanel(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent)
        self._selected_paths: list[str] = []
        self._build()

    def _build(self):
        root = wx.BoxSizer(wx.VERTICAL)

        sb = wx.StaticBox(self, label="Add New Task(s)")
        sb_sz = wx.StaticBoxSizer(sb, wx.VERTICAL)

        # Row 1: multi-file selector (dialog-based)
        row1 = wx.BoxSizer(wx.HORIZONTAL)
        row1.Add(wx.StaticText(self, label="Script(s):"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)

        self.paths_txt = wx.TextCtrl(self, style=wx.TE_READONLY)
        self.paths_txt.SetHint("No files selected")
        row1.Add(self.paths_txt, 1, wx.EXPAND | wx.RIGHT, 6)

        self.btn_browse = wx.Button(self, label="Browse...")
        self.btn_browse.Bind(wx.EVT_BUTTON, self._on_browse)
        row1.Add(self.btn_browse, 0)

        # Row 2
        row2 = wx.BoxSizer(wx.HORIZONTAL)
        row2.Add(wx.StaticText(self, label="Args:"), 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 6)

        self.args_txt = wx.TextCtrl(self)
        self.args_txt.SetHint("Command-line arguments (applied to all selected scripts)")
        row2.Add(self.args_txt, 1, wx.EXPAND | wx.RIGHT, 8)

        self.btn_add_queue = wx.Button(self, label="→ Add to Queue")
        self.btn_add_pool = wx.Button(self, label="☆ Add to Pool")
        self.btn_add_queue.Bind(wx.EVT_BUTTON, self._on_add_queue)
        self.btn_add_pool.Bind(wx.EVT_BUTTON, self._on_add_pool)
        row2.Add(self.btn_add_queue, 0, wx.ALIGN_CENTER_VERTICAL | wx.RIGHT, 4)
        row2.Add(self.btn_add_pool, 0, wx.ALIGN_CENTER_VERTICAL)

        sb_sz.Add(row1, 0, wx.EXPAND | wx.ALL, 6)
        sb_sz.Add(row2, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 6)

        root.Add(sb_sz, 1, wx.EXPAND)
        self.SetSizer(root)

    def _on_browse(self, _event):
        with wx.FileDialog(
            self,
            "Select Script(s)",
            wildcard=(
                "All supported (*.py;*.bat;*.cmd)|*.py;*.bat;*.cmd|"
                "Python files (*.py)|*.py|"
                "Batch files (*.bat;*.cmd)|*.bat;*.cmd|"
                "All files (*.*)|*.*"
            ),
            style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST | wx.FD_MULTIPLE,
        ) as dlg:
            if dlg.ShowModal() != wx.ID_OK:
                return
            self._selected_paths = dlg.GetPaths()

        if not self._selected_paths:
            self.paths_txt.SetValue("")
            return

        if len(self._selected_paths) == 1:
            self.paths_txt.SetValue(self._selected_paths[0])
        else:
            self.paths_txt.SetValue(f"{len(self._selected_paths)} files selected")

    def _get_inputs(self):
        return list(self._selected_paths), self.args_txt.GetValue().strip()

    def _validate(self, paths: list[str]) -> bool:
        if not paths:
            wx.MessageBox("Please select one or more script files.", "Error", wx.OK | wx.ICON_ERROR, self)
            return False
        for p in paths:
            if not os.path.exists(p):
                wx.MessageBox(f"File not found:\n{p}", "Error", wx.OK | wx.ICON_ERROR, self)
                return False
        return True

    def _on_add_queue(self, _event):
        paths, args = self._get_inputs()
        if not self._validate(paths):
            return
        wx.PostEvent(self.GetTopLevelParent(), AddToQueueEvent(tasks=[QueueTask(p, args) for p in paths]))

    def _on_add_pool(self, _event):
        paths, args = self._get_inputs()
        if not self._validate(paths):
            return
        wx.PostEvent(self.GetTopLevelParent(), AddToPoolEvent(tasks=[PoolTask(p, args) for p in paths]))


AddToQueueEvent, EVT_ADD_TO_QUEUE = ne.NewEvent()
AddToPoolEvent, EVT_ADD_TO_POOL = ne.NewEvent()