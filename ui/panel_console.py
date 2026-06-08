import wx


class ConsolePanel(wx.Panel):
    """Two read-only monospaced viewers: current task + history task."""

    MAX_LINES = 100_000

    def __init__(self, parent):
        super().__init__(parent)
        self._build()

    def _build(self):
        root = wx.BoxSizer(wx.VERTICAL)

        splitter = wx.SplitterWindow(self, style=wx.SP_LIVE_UPDATE | wx.SP_3D)
        left = wx.Panel(splitter)
        right = wx.Panel(splitter)

        # Current task (left)
        left_sb = wx.StaticBox(left, label="Current Task Output")
        left_sz = wx.StaticBoxSizer(left_sb, wx.VERTICAL)
        self.txt_current = wx.TextCtrl(
            left,
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL,
        )
        left_sz.Add(self.txt_current, 1, wx.EXPAND | wx.ALL, 4)
        left.SetSizer(left_sz)

        # History task (right)
        right_sb = wx.StaticBox(right, label="History Task Output")
        right_sz = wx.StaticBoxSizer(right_sb, wx.VERTICAL)
        self.txt_history = wx.TextCtrl(
            right,
            style=wx.TE_MULTILINE | wx.TE_READONLY | wx.HSCROLL,
        )
        right_sz.Add(self.txt_history, 1, wx.EXPAND | wx.ALL, 4)
        right.SetSizer(right_sz)

        font = wx.Font(9, wx.FONTFAMILY_TELETYPE, wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL)
        self.txt_current.SetFont(font)
        self.txt_history.SetFont(font)

        splitter.SplitVertically(left, right, sashPosition=520)
        splitter.SetMinimumPaneSize(120)

        root.Add(splitter, 1, wx.EXPAND)
        self.SetSizer(root)

    def set_current_text(self, text: str):
        self.txt_current.SetValue(text or "")

    def append_current(self, text: str):
        self.txt_current.AppendText(text or "")
        # Limit the number of lines to avoid performance issues
        num_lines = self.txt_current.GetNumberOfLines()
        if num_lines > self.MAX_LINES:
            lines_to_remove = num_lines - self.MAX_LINES
            # Find the character position of the end of the text to be removed
            end_pos_to_remove = self.txt_current.XYToPosition(0, lines_to_remove)
            self.txt_current.Remove(0, end_pos_to_remove)

    def clear_current(self):
        self.txt_current.Clear()

    def set_history_text(self, text: str):
        self.txt_history.SetValue(text or "")

    def clear_history(self):
        self.txt_history.Clear()

    def set_text(self, text: str):
        self.set_current_text(text)

    def append(self, text: str):
        self.append_current(text)

    def clear(self):
        self.clear_current()
        self.clear_history()