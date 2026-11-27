import threading
import tkinter as tk
from tkinter import messagebox

from Files.App_Config import Model_Options, Model_Size_Labels, Theme_Palettes
from Files.Audio_Transcriber import (
    Delete_Cached_Model,
    Ensure_Model_Downloaded,
    Get_Model_Status,
)
from Files.Gui_Widgets import (
    Apply_Window_Style,
    Clean_Progress_Bar,
    Flat_Button,
    Gradient_Button,
    Gradient_Strip,
)
from Files.Settings_Manager import Build_Dynamic_Accent


class Model_Manager_Dialog(tk.Toplevel):
    def __init__(self, Parent, Settings, On_Changed=None):
        super().__init__(Parent)
        self._Parent = Parent
        self._Settings = Settings
        self._On_Changed = On_Changed
        self._Theme = Theme_Palettes.get(Settings.get("Theme_Name"), Theme_Palettes["Light Dark"])
        self._Accent = Build_Dynamic_Accent(Settings, self._Theme)

        self._Busy = False
        self._Cancel_Event = threading.Event()
        self._Closing = False
        self._Row_Widgets = {}

        self.title("Whisper Models")
        self.configure(bg=self._Theme["Bg_Hex"])
        self.transient(Parent)
        self.grab_set()
        self.resizable(False, False)

        Win_W = min(640, max(500, Parent.winfo_width() - 40))
        Win_H = 520
        Pos_X = Parent.winfo_rootx() + max(10, (Parent.winfo_width() - Win_W) // 2)
        Pos_Y = Parent.winfo_rooty() + max(10, (Parent.winfo_height() - Win_H) // 2)
        self.geometry(f"{Win_W}x{Win_H}+{Pos_X}+{Pos_Y}")
        Apply_Window_Style(self, False, 100, self._Theme.get("Is_Light", False))

        self._Status_Var = tk.StringVar(value="Manage Offline Whisper Models")
        self._Build_Ui()
        self._Refresh_Statuses()

        self.protocol("WM_DELETE_WINDOW", self._On_Close)
        self.bind("<Escape>", lambda _: self._On_Close())
        self.lift()
        self.focus_force()

    def _Build_Ui(self):
        Theme = self._Theme
        Accent = self._Accent

        Top_Strip = Gradient_Strip(self, Accent["Primary"], Accent["Grad_End"], Height=3)
        Top_Strip.pack(fill=tk.X)

        Header = tk.Frame(self, bg=Theme["Bg_Hex"])
        Header.pack(fill=tk.X, padx=18, pady=(12, 10))

        tk.Label(
            Header,
            text="Whisper Models",
            bg=Theme["Bg_Hex"],
            fg=Theme["Text_Primary"],
            font=("Segoe UI", 13, "bold"),
        ).pack(side=tk.LEFT)

        Btn_Box = tk.Frame(Header, bg=Theme["Bg_Hex"])
        Btn_Box.pack(side=tk.RIGHT)

        self._Download_All_Btn = Gradient_Button(
            Btn_Box,
            "⬇ Download All",
            self._Download_All,
            Accent["Primary"],
            Accent["Grad_End"],
            Accent["Hover"],
            Accent["Hover_Grad_End"],
            Fg=Accent["Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 9, "bold"),
            Width=124,
            Height=30,
            Tooltip="Download All Whisper Models",
            Theme_Provider=Theme,
        )
        self._Download_All_Btn.pack(side=tk.LEFT, padx=(0, 6))

        self._Delete_All_Btn = Flat_Button(
            Btn_Box,
            "🗑 Delete All",
            self._Delete_All,
            Bg="#DC2626",
            Hover_Bg="#EF4444",
            Fg="#FFFFFF",
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 9, "bold"),
            Pad_X=10,
            Pad_Y=5,
            Tooltip="Delete All Cached Models",
            Theme_Provider=Theme,
        )
        self._Delete_All_Btn.pack(side=tk.LEFT, padx=(0, 6))

        self._Cancel_Btn = Flat_Button(
            Btn_Box,
            "✖",
            self._Cancel_Download,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 9),
            Pad_X=9,
            Pad_Y=5,
            Tooltip="Cancel Active Download",
            Theme_Provider=Theme,
        )
        self._Cancel_Btn.pack(side=tk.LEFT)
        self._Cancel_Btn.Set_Enabled(False)

        List_Wrap = tk.Frame(self, bg=Theme["Bg_Hex"])
        List_Wrap.pack(fill=tk.BOTH, expand=True, padx=18, pady=(0, 10))

        for Key, Label in Model_Options:
            Row = tk.Frame(List_Wrap, bg=Theme["Card_Bg_Hex"], padx=14, pady=9)
            Row.pack(fill=tk.X, pady=(0, 7))

            Info = tk.Frame(Row, bg=Theme["Card_Bg_Hex"])
            Info.pack(side=tk.LEFT, fill=tk.X, expand=True)

            Title_Text = f"{Key.title()}  ({Model_Size_Labels.get(Key, '')})"
            tk.Label(
                Info,
                text=Title_Text,
                bg=Theme["Card_Bg_Hex"],
                fg=Theme["Text_Primary"],
                font=("Segoe UI", 10, "bold"),
                anchor="w",
            ).pack(anchor="w")

            Status_Lbl = tk.Label(
                Info,
                text="Checking...",
                bg=Theme["Card_Bg_Hex"],
                fg=Theme["Text_Muted"],
                font=("Segoe UI", 8, "bold"),
                anchor="w",
            )
            Status_Lbl.pack(anchor="w")

            Act = tk.Frame(Row, bg=Theme["Card_Bg_Hex"])
            Act.pack(side=tk.RIGHT)

            Dl_Btn = Flat_Button(
                Act,
                "⬇",
                lambda M=Key: self._Download_One(M),
                Bg=Accent["Primary"],
                Hover_Bg=Accent["Hover"],
                Fg=Accent["Fg"],
                Disabled_Bg=Theme["Btn_Disabled_Bg"],
                Disabled_Fg=Theme["Btn_Disabled_Fg"],
                Font=("Segoe UI Emoji", 10),
                Pad_X=10,
                Pad_Y=4,
                Tooltip=f"Download {Key.title()}",
                Theme_Provider=Theme,
            )
            Dl_Btn.pack(side=tk.LEFT, padx=(0, 6))

            Del_Btn = Flat_Button(
                Act,
                "🗑",
                lambda M=Key: self._Delete_One(M),
                Bg=Theme["Btn_Secondary_Bg"],
                Hover_Bg="#DC2626",
                Fg=Theme["Btn_Secondary_Fg"],
                Disabled_Bg=Theme["Btn_Disabled_Bg"],
                Disabled_Fg=Theme["Btn_Disabled_Fg"],
                Font=("Segoe UI Emoji", 10),
                Pad_X=10,
                Pad_Y=4,
                Tooltip=f"Delete {Key.title()}",
                Theme_Provider=Theme,
            )
            Del_Btn.pack(side=tk.LEFT)

            self._Row_Widgets[Key] = {
                "Status_Lbl": Status_Lbl,
                "Dl_Btn": Dl_Btn,
                "Del_Btn": Del_Btn,
            }

        Footer = tk.Frame(self, bg=Theme["Bg_Hex"])
        Footer.pack(fill=tk.X, padx=18, pady=(0, 14))

        tk.Label(
            Footer,
            textvariable=self._Status_Var,
            bg=Theme["Bg_Hex"],
            fg=Theme["Text_Secondary"],
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 5))

        self._Pbar = Clean_Progress_Bar(Footer, Theme, Accent, Height=7)
        self._Pbar.pack(fill=tk.X)

    def _Refresh_Statuses(self):
        Any_Cached = False
        Any_Missing = False
        for Key, _ in Model_Options:
            Info = Get_Model_Status(Key)
            W = self._Row_Widgets[Key]
            if Info["Cached"]:
                Any_Cached = True
                W["Status_Lbl"].configure(text=f"Downloaded • {Info['Size_Text']}", fg="#34D399")
                W["Dl_Btn"].Set_Enabled(False)
                W["Del_Btn"].Set_Enabled(not self._Busy)
            else:
                Any_Missing = True
                W["Status_Lbl"].configure(text="Not Downloaded", fg=self._Theme["Text_Muted"])
                W["Dl_Btn"].Set_Enabled(not self._Busy)
                W["Del_Btn"].Set_Enabled(False)

        self._Download_All_Btn.Set_Enabled((not self._Busy) and Any_Missing)
        self._Delete_All_Btn.Set_Enabled((not self._Busy) and Any_Cached)
        self._Cancel_Btn.Set_Enabled(self._Busy)
        if self._On_Changed:
            self._On_Changed()

    def _Set_Busy(self, Busy):
        self._Busy = Busy
        self._Refresh_Statuses()

    def _Download_Models_Task(self, Model_Keys):
        self._Cancel_Event.clear()
        self._Set_Busy(True)

        def _Safe_Ui(Func):
            if self._Closing:
                return
            try:
                self.after(0, Func)
            except (tk.TclError, RuntimeError):
                pass

        def _Worker():
            try:
                Total = len(Model_Keys)
                for Idx, Key in enumerate(Model_Keys):
                    if self._Cancel_Event.is_set():
                        raise KeyboardInterrupt("Cancelled")
                    _Safe_Ui(lambda K=Key, I=Idx: self._Status_Var.set(f"Downloading {K.title()} ({I + 1}/{Total})..."))
                    Ensure_Model_Downloaded(
                        Key,
                        Status_Cb=lambda Msg: _Safe_Ui(lambda M=Msg: self._Status_Var.set(M)),
                        Progress_Cb=lambda Pct: _Safe_Ui(lambda P=Pct: self._Pbar.Set(P)),
                        Cancel_Event=self._Cancel_Event,
                    )
                    _Safe_Ui(self._Refresh_Statuses)
                _Safe_Ui(lambda: (self._Pbar.Set(100.0), self._Status_Var.set("Download Complete!")))
            except KeyboardInterrupt:
                _Safe_Ui(lambda: self._Status_Var.set("Download Cancelled."))
            except Exception as Exc:
                _Safe_Ui(lambda E=str(Exc): (self._Status_Var.set(f"Error: {E}"), messagebox.showerror("Download Error", E, parent=self)))
            finally:
                _Safe_Ui(lambda: self._Set_Busy(False))

        threading.Thread(target=_Worker, daemon=True).start()

    def _Download_One(self, Model_Key):
        if not self._Busy:
            self._Pbar.Set(0.0)
            self._Download_Models_Task([Model_Key])

    def _Download_All(self):
        if self._Busy:
            return
        Missing = [Key for Key, _ in Model_Options if not Get_Model_Status(Key)["Cached"]]
        if Missing:
            self._Pbar.Set(0.0)
            self._Download_Models_Task(Missing)

    def _Delete_One(self, Model_Key):
        if self._Busy:
            return
        if Delete_Cached_Model(Model_Key):
            self._Status_Var.set(f"Deleted {Model_Key.title()} Model.")
            self._Pbar.Set(0.0)
        self._Refresh_Statuses()

    def _Delete_All(self):
        if self._Busy:
            return
        if not messagebox.askyesno("Delete All Models", "Delete All Cached Whisper Models From Disk?", parent=self):
            return
        Count = 0
        for Key, _ in Model_Options:
            if Delete_Cached_Model(Key):
                Count += 1
        self._Status_Var.set(f"Deleted {Count} Model(s).")
        self._Pbar.Set(0.0)
        self._Refresh_Statuses()

    def _Cancel_Download(self):
        if self._Busy:
            self._Cancel_Event.set()
            self._Status_Var.set("Cancelling...")
            self._Cancel_Btn.Set_Enabled(False)

    def _On_Close(self):
        self._Closing = True
        if self._Busy:
            self._Cancel_Event.set()
        self.destroy()
