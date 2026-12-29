"""Passive Win32 calibration target. Only the app under test should click."""
import ctypes
import json
import math
import time
from pathlib import Path

user = ctypes.WinDLL("user32")
user.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
if not user.SetProcessDpiAwarenessContext(-4):
    raise RuntimeError("Start in a fresh Windows Python process")

import tkinter as tk

root = tk.Tk()
root.title("RYNDAI calibration - click the numbered target")
root.geometry("760x500")
panel = tk.Canvas(root, bg="white", highlightthickness=0)
panel.pack(fill="both", expand=True)
user.GetDpiForWindow.argtypes = [ctypes.c_void_p]
output = Path(__file__).resolve().parents[1] / "dist" / "calibration"
output.mkdir(exist_ok=True, parents=True)
data = []
geometry = None


def bounds():
    return (panel.winfo_rootx(), panel.winfo_rooty(), panel.winfo_width(),
            panel.winfo_height(), user.GetDpiForWindow(panel.winfo_id()))


def draw(event=None):
    global geometry, target
    current = bounds()
    if current != geometry:
        data.clear()
        geometry = current
    panel.delete("all")
    left, top, width, height, dpi = geometry
    if width < 240 or height < 200 or not dpi:
        return
    if len(data) == 9:
        panel.create_text(width//2, height//2, text="Recorded nine clicks. Close to finish.")
        return
    row, col = divmod(len(data), 3)
    x = (48, width//2, width-48)[col]
    y = (48, height//2, height-48)[row]
    target = left+x, top+y
    panel.create_oval(x-17, y-17, x+17, y+17, width=2)
    panel.create_text(x, y, text=str(len(data)+1))
    panel.create_text(width//2, 18, text=f"Scale {dpi/96:.0%}   Target {len(data)+1} of 9")


def record(event):
    if bounds() != geometry or len(data) >= 9 or min(geometry[2:4]) < 200 or not geometry[4]:
        draw()
        return
    if geometry[2] < 240:
        return
    actual = (event.x_root, event.y_root)
    data.append(dict(index=len(data)+1, target=target, click=actual,
                     error_px=math.dist(actual, target)))
    if len(data) == 9:
        path = output / f"{geometry[4]}dpi-{time.time_ns()}.json"
        with path.open("x") as stream:
            json.dump(dict(geometry=geometry, clicks=data, input_source="unverified",
                           max_error_px=max(d["error_px"] for d in data)), stream, indent=2)
        print(path)
    draw()


root.bind("<Configure>", draw)
panel.bind("<ButtonPress-1>", record)
root.bind("<Escape>", lambda event: root.destroy())
root.mainloop()
