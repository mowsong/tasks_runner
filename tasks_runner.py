import sys
import os
import logging
from logging.handlers import RotatingFileHandler
import wx
from datetime import datetime

# ---- Logger Setup ----
# Determine the base path for the executable/script
if getattr(sys, 'frozen', False):
    # If the application is run as a bundle, the PyInstaller bootloader
    # extends the sys module by a flag frozen=True and sets the app 
    # path into variable _MEIPASS'. The executable is in sys.executable.
    application_path = os.path.dirname(sys.executable)
else:
    application_path = os.path.dirname(os.path.abspath(__file__))

# Generate a timestamped log filename for each run
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
LOG_FILE = os.path.join(application_path, f"runner_{timestamp}.log")

log_formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

file_handler = RotatingFileHandler(
    LOG_FILE,
    maxBytes=100 * 1024 * 1024,  # 100 MB
    backupCount=10,
    encoding="utf-8",
)
file_handler.setFormatter(log_formatter)

console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(log_formatter)

logging.basicConfig(
    level=logging.DEBUG,
    handlers=[
        file_handler,
        console_handler,
    ],
)

from ui.main_frame import MainFrame

if __name__ == "__main__":
    # enable high DPI scaling on Windows
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    app = wx.App(False)
    frame = MainFrame()
    frame.Show()
    app.MainLoop()