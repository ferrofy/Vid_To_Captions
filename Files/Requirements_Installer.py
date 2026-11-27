import importlib.util
import os
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path


Package_Import_Map = {
    "faster-whisper": "faster_whisper",
    "ctranslate2": "ctranslate2",
    "huggingface-hub": "huggingface_hub",
    "tqdm": "tqdm",
    "moviepy": "moviepy",
    "pillow": "PIL",
    "imageio-ffmpeg": "imageio_ffmpeg",
    "proglog": "proglog",
}


def Parse_Requirements_File(Req_Path):
    Entries = []
    if not Req_Path.is_file():
        return Entries
    with open(Req_Path, "r", encoding="utf-8") as File_Handle:
        for Raw_Line in File_Handle:
            Line = Raw_Line.split("#", 1)[0].strip()
            if not Line:
                continue
            Base_Name = re.split(r"[=<>!~;\[]", Line, maxsplit=1)[0].strip().lower()
            Import_Name = Package_Import_Map.get(Base_Name, Base_Name.replace("-", "_"))
            Entries.append((Line, Base_Name, Import_Name))
    return Entries


def Find_Missing_Packages(Req_Path):
    Missing = []
    for Spec_Line, Base_Name, Import_Name in Parse_Requirements_File(Req_Path):
        if importlib.util.find_spec(Import_Name) is None:
            Missing.append((Spec_Line, Base_Name))
    return Missing


def _Show_Installer_Gui(Missing_List):
    Result = {"Success": False, "Error": ""}

    Root = tk.Tk()
    Root.title("Setup")
    Root.geometry("540x340")
    Root.resizable(False, False)
    Root.configure(bg="#1C2028")

    Sw = Root.winfo_screenwidth()
    Sh = Root.winfo_screenheight()
    Root.geometry(f"540x340+{(Sw - 540) // 2}+{(Sh - 340) // 2}")

    Header = tk.Label(
        Root,
        text="Installing Required Modules",
        bg="#1C2028",
        fg="#F3F4F6",
        font=("Segoe UI", 13, "bold"),
        anchor="w",
    )
    Header.pack(fill=tk.X, padx=20, pady=(18, 4))

    Status_Var = tk.StringVar(value=f"Downloading {len(Missing_List)} Package(s) From Requirements...")
    Status_Lbl = tk.Label(
        Root,
        textvariable=Status_Var,
        bg="#1C2028",
        fg="#9CA3AF",
        font=("Segoe UI", 9),
        anchor="w",
    )
    Status_Lbl.pack(fill=tk.X, padx=20, pady=(0, 10))

    Bar_Canvas = tk.Canvas(Root, height=8, bg="#161920", highlightthickness=0, bd=0)
    Bar_Canvas.pack(fill=tk.X, padx=20, pady=(0, 12))

    def _Set_Progress(Pct):
        Bar_Canvas.delete("all")
        W = max(10, Bar_Canvas.winfo_width() or 500)
        Fill_W = int(W * min(1.0, max(0.0, Pct / 100.0)))
        if Fill_W > 0:
            Bar_Canvas.create_rectangle(0, 0, Fill_W, 8, fill="#3B82F6", outline="")

    Log_Box = tk.Text(
        Root,
        bg="#161920",
        fg="#D1D5DB",
        font=("Consolas", 9),
        relief=tk.FLAT,
        bd=0,
        highlightthickness=0,
        padx=10,
        pady=8,
        state=tk.DISABLED,
    )
    Log_Box.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 18))

    def _Append(Text):
        def _Do():
            Log_Box.configure(state=tk.NORMAL)
            Log_Box.insert(tk.END, Text + "\n")
            Log_Box.see(tk.END)
            Log_Box.configure(state=tk.DISABLED)
        try:
            Root.after(0, _Do)
        except tk.TclError:
            pass

    def _Worker():
        try:
            Total = len(Missing_List)
            for Idx, (Spec_Line, Base_Name) in enumerate(Missing_List):
                Root.after(0, lambda S=Spec_Line, I=Idx: (Status_Var.set(f"Installing {S} ({I + 1}/{Total})..."), _Set_Progress((I / Total) * 100.0)))
                _Append(f"▶ Installing {Spec_Line} ...")
                Proc = subprocess.Popen(
                    [sys.executable, "-m", "pip", "install", Spec_Line],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                )
                if Proc.stdout:
                    for Out_Line in Proc.stdout:
                        Clean = Out_Line.strip()
                        if Clean:
                            _Append(f"  {Clean}")
                Ret = Proc.wait()
                if Ret != 0:
                    raise RuntimeError(f"Failed To Install {Spec_Line} (Exit Code {Ret})")
                Root.after(0, lambda I=Idx: _Set_Progress(((I + 1) / Total) * 100.0))

            Result["Success"] = True
            Root.after(0, lambda: Status_Var.set("All Modules Ready!"))
            Root.after(300, Root.destroy)
        except Exception as Exc:
            Result["Error"] = str(Exc)
            _Append(f"Error: {Exc}")
            Root.after(0, lambda: Status_Var.set(f"Install Error: {Exc}"))

    threading.Thread(target=_Worker, daemon=True).start()
    Root.mainloop()

    if not Result["Success"]:
        raise RuntimeError(Result["Error"] or "Module Installation Cancelled.")


def Ensure_Requirements_With_Gui(Use_Gui=True):
    Project_Root = Path(__file__).resolve().parent.parent
    Req_Path = Project_Root / "requirements.txt"
    Missing = Find_Missing_Packages(Req_Path)
    if not Missing:
        return
    if Use_Gui:
        _Show_Installer_Gui(Missing)
    else:
        for Spec_Line, _ in Missing:
            subprocess.check_call([sys.executable, "-m", "pip", "install", Spec_Line])


def Ensure_Ffmpeg_In_Path():
    if shutil.which("ffmpeg") is None:
        import imageio_ffmpeg

        Ffmpeg_Dir = str(Path(imageio_ffmpeg.get_ffmpeg_exe()).parent)
        os.environ["PATH"] = Ffmpeg_Dir + os.pathsep + os.environ.get("PATH", "")
