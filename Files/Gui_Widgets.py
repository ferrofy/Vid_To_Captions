import colorsys
import ctypes
import shutil
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

import numpy as np
from PIL import Image, ImageTk

from Files.App_Config import Font_Categories
from Files.Font_Manager import Get_Custom_Fonts_Dir, Render_Font_Preview_Pil
from Files.Settings_Manager import Hex_To_Rgb, Normalize_Hex, Rgb_To_Hex


def Apply_Window_Style(Root, Glassy_Look=False, Opacity_Pct=100, Is_Light=False):
    try:
        Root.update_idletasks()
        Hwnd = ctypes.windll.user32.GetParent(Root.winfo_id())
        if not Hwnd:
            Hwnd = Root.winfo_id()
        Dwm = ctypes.windll.dwmapi
        Dark_Val = ctypes.c_int(0 if Is_Light else 1)
        Dwm.DwmSetWindowAttribute(Hwnd, 20, ctypes.byref(Dark_Val), ctypes.sizeof(Dark_Val))
        Corner = ctypes.c_int(2)
        Dwm.DwmSetWindowAttribute(Hwnd, 33, ctypes.byref(Corner), ctypes.sizeof(Corner))
        Backdrop = ctypes.c_int(3 if Glassy_Look else 1)
        Dwm.DwmSetWindowAttribute(Hwnd, 38, ctypes.byref(Backdrop), ctypes.sizeof(Backdrop))
    except Exception:
        pass
    try:
        if Glassy_Look:
            Alpha = max(0.80, min(0.96, float(Opacity_Pct) / 100.0))
        else:
            Alpha = 1.0
        Root.attributes("-alpha", Alpha)
    except Exception:
        pass


class Clean_Tooltip:
    def __init__(self, Widget, Text, Theme_Provider):
        self._Widget = Widget
        self._Text = Text
        self._Theme_Provider = Theme_Provider
        self._After_Id = None
        self._Tip_Win = None

        Widget.bind("<Enter>", self._Schedule, add="+")
        Widget.bind("<Leave>", self._Hide, add="+")
        Widget.bind("<ButtonPress>", self._Hide, add="+")
        Widget.bind("<Destroy>", self._Hide, add="+")

    def Set_Text(self, Text):
        self._Text = Text

    def _Schedule(self, _=None):
        self._Cancel()
        self._After_Id = self._Widget.after(320, self._Show)

    def _Cancel(self):
        if self._After_Id:
            try:
                self._Widget.after_cancel(self._After_Id)
            except Exception:
                pass
            self._After_Id = None

    def _Show(self):
        if not self._Text or not self._Widget.winfo_exists():
            return
        Theme = self._Theme_Provider() if callable(self._Theme_Provider) else self._Theme_Provider
        Win = tk.Toplevel(self._Widget)
        Win.wm_overrideredirect(True)
        Win.attributes("-topmost", True)
        X = self._Widget.winfo_rootx() + self._Widget.winfo_width() // 2 - 20
        Y = self._Widget.winfo_rooty() + self._Widget.winfo_height() + 6
        Win.geometry(f"+{max(4, X)}+{max(4, Y)}")
        Lbl = tk.Label(
            Win,
            text=self._Text,
            bg=Theme["Menu_Bg"],
            fg=Theme["Menu_Fg"],
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=4,
            bd=0,
            highlightthickness=1,
            highlightbackground=Theme["Input_Border"],
        )
        Lbl.pack()
        self._Tip_Win = Win

    def _Hide(self, _=None):
        self._Cancel()
        if self._Tip_Win:
            try:
                self._Tip_Win.destroy()
            except Exception:
                pass
            self._Tip_Win = None


def Make_Horizontal_Gradient_Photo(Width, Height, Start_Hex, End_Hex):
    W = max(8, int(Width))
    H = max(2, int(Height))
    R1, G1, B1 = Hex_To_Rgb(Start_Hex, (59, 130, 246))
    R2, G2, B2 = Hex_To_Rgb(End_Hex, (37, 99, 235))

    T = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :, None]
    Start_Arr = np.array([[[R1, G1, B1]]], dtype=np.float32)
    End_Arr = np.array([[[R2, G2, B2]]], dtype=np.float32)
    Row = (Start_Arr * (1.0 - T) + End_Arr * T).astype(np.uint8)
    Img_Arr = np.repeat(Row, H, axis=0)
    return ImageTk.PhotoImage(Image.fromarray(Img_Arr, "RGB"))


class Flat_Button(tk.Label):
    def __init__(
        self,
        Parent,
        Text,
        Command,
        Bg,
        Hover_Bg,
        Fg="#FFFFFF",
        Disabled_Bg="#2A2F3A",
        Disabled_Fg="#6B7280",
        Font=("Segoe UI Emoji", 10),
        Pad_X=12,
        Pad_Y=6,
        Width=None,
        Tooltip=None,
        Theme_Provider=None,
    ):
        self._Cmd = Command
        self._Enabled = True
        self._Bg = Bg
        self._Hover_Bg = Hover_Bg
        self._Fg = Fg
        self._Disabled_Bg = Disabled_Bg
        self._Disabled_Fg = Disabled_Fg
        self._Text = Text
        self._Font = Font
        self._Hovered = False

        Kw = {
            "text": Text,
            "bg": Bg,
            "fg": Fg,
            "font": Font,
            "padx": Pad_X,
            "pady": Pad_Y,
            "bd": 0,
            "relief": tk.FLAT,
            "highlightthickness": 0,
            "cursor": "hand2",
        }
        if Width is not None:
            Kw["width"] = Width

        super().__init__(Parent, **Kw)
        self.bind("<Enter>", self._On_Enter)
        self.bind("<Leave>", self._On_Leave)
        self.bind("<Button-1>", self._On_Click)
        self._Tooltip = Clean_Tooltip(self, Tooltip, Theme_Provider) if (Tooltip and Theme_Provider) else None

    def Update_Appearance(
        self,
        Bg=None,
        Hover_Bg=None,
        Fg=None,
        Disabled_Bg=None,
        Disabled_Fg=None,
        Font=None,
        Text=None,
        Tooltip=None,
    ):
        if Bg is not None:
            self._Bg = Bg
        if Hover_Bg is not None:
            self._Hover_Bg = Hover_Bg
        if Fg is not None:
            self._Fg = Fg
        if Disabled_Bg is not None:
            self._Disabled_Bg = Disabled_Bg
        if Disabled_Fg is not None:
            self._Disabled_Fg = Disabled_Fg
        if Font is not None:
            self._Font = Font
        if Text is not None:
            self._Text = Text
        if Tooltip is not None and self._Tooltip is not None:
            self._Tooltip.Set_Text(Tooltip)
        self.configure(text=self._Text, font=self._Font)
        self._Sync_Visual()

    def _Sync_Visual(self):
        if not self._Enabled:
            self.configure(bg=self._Disabled_Bg, fg=self._Disabled_Fg, cursor="arrow")
        elif self._Hovered:
            self.configure(bg=self._Hover_Bg, fg=self._Fg, cursor="hand2")
        else:
            self.configure(bg=self._Bg, fg=self._Fg, cursor="hand2")

    def _On_Enter(self, _):
        self._Hovered = True
        self._Sync_Visual()

    def _On_Leave(self, _):
        self._Hovered = False
        self._Sync_Visual()

    def _On_Click(self, _):
        if self._Enabled and self._Cmd:
            self._Cmd()

    def Set_Enabled(self, Enabled):
        self._Enabled = bool(Enabled)
        if not self._Enabled:
            self._Hovered = False
        self._Sync_Visual()


class Gradient_Button(tk.Canvas):
    def __init__(
        self,
        Parent,
        Text,
        Command,
        Start_Hex,
        End_Hex,
        Hover_Start_Hex,
        Hover_End_Hex,
        Fg="#FFFFFF",
        Disabled_Bg="#2A2F3A",
        Disabled_Fg="#6B7280",
        Font=("Segoe UI Emoji", 11, "bold"),
        Width=54,
        Height=36,
        Tooltip=None,
        Theme_Provider=None,
    ):
        super().__init__(
            Parent,
            width=Width,
            height=Height,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self._Cmd = Command
        self._Text = Text
        self._Start_Hex = Start_Hex
        self._End_Hex = End_Hex
        self._Hover_Start = Hover_Start_Hex
        self._Hover_End = Hover_End_Hex
        self._Fg = Fg
        self._Disabled_Bg = Disabled_Bg
        self._Disabled_Fg = Disabled_Fg
        self._Font = Font
        self._Width = Width
        self._Height = Height
        self._Enabled = True
        self._Hovered = False
        self._Photo_Ref = None

        self._Bg_Id = self.create_image(0, 0, anchor="nw")
        self._Text_Id = self.create_text(Width // 2, Height // 2, text=Text, fill=Fg, font=Font)

        self.bind("<Enter>", self._On_Enter)
        self.bind("<Leave>", self._On_Leave)
        self.bind("<Button-1>", self._On_Click)
        self.bind("<Configure>", self._On_Configure)
        self._Tooltip = Clean_Tooltip(self, Tooltip, Theme_Provider) if (Tooltip and Theme_Provider) else None
        self._Redraw()

    def Update_Appearance(
        self,
        Start_Hex=None,
        End_Hex=None,
        Hover_Start_Hex=None,
        Hover_End_Hex=None,
        Fg=None,
        Disabled_Bg=None,
        Disabled_Fg=None,
        Font=None,
        Text=None,
    ):
        if Start_Hex is not None:
            self._Start_Hex = Start_Hex
        if End_Hex is not None:
            self._End_Hex = End_Hex
        if Hover_Start_Hex is not None:
            self._Hover_Start = Hover_Start_Hex
        if Hover_End_Hex is not None:
            self._Hover_End = Hover_End_Hex
        if Fg is not None:
            self._Fg = Fg
        if Disabled_Bg is not None:
            self._Disabled_Bg = Disabled_Bg
        if Disabled_Fg is not None:
            self._Disabled_Fg = Disabled_Fg
        if Font is not None:
            self._Font = Font
        if Text is not None:
            self._Text = Text
        self._Redraw()

    def _On_Configure(self, Event):
        if Event.width > 4 and Event.height > 4:
            self._Width = Event.width
            self._Height = Event.height
            self._Redraw()

    def _Redraw(self):
        W = max(12, int(self._Width))
        H = max(12, int(self._Height))
        if not self._Enabled:
            New_Img = Make_Horizontal_Gradient_Photo(W, H, self._Disabled_Bg, self._Disabled_Bg)
            Text_Col = self._Disabled_Fg
        elif self._Hovered:
            New_Img = Make_Horizontal_Gradient_Photo(W, H, self._Hover_Start, self._Hover_End)
            Text_Col = self._Fg
        else:
            New_Img = Make_Horizontal_Gradient_Photo(W, H, self._Start_Hex, self._End_Hex)
            Text_Col = self._Fg

        Old_Img = self._Photo_Ref
        self._Photo_Ref = New_Img
        self.itemconfigure(self._Bg_Id, image=New_Img)
        self.coords(self._Text_Id, W // 2, H // 2)
        self.itemconfigure(self._Text_Id, text=self._Text, fill=Text_Col, font=self._Font)
        del Old_Img

    def _On_Enter(self, _):
        if self._Enabled:
            self._Hovered = True
            self._Redraw()

    def _On_Leave(self, _):
        self._Hovered = False
        self._Redraw()

    def _On_Click(self, _):
        if self._Enabled and self._Cmd:
            self._Cmd()

    def Set_Enabled(self, Enabled):
        self._Enabled = bool(Enabled)
        if not self._Enabled:
            self._Hovered = False
        self.configure(cursor="hand2" if self._Enabled else "arrow")
        self._Redraw()


class Gradient_Strip(tk.Canvas):
    def __init__(self, Parent, Start_Hex, End_Hex, Height=3):
        super().__init__(Parent, height=Height, bd=0, highlightthickness=0)
        self._Start_Hex = Start_Hex
        self._End_Hex = End_Hex
        self._Height = Height
        self._Photo_Ref = None
        self._Img_Id = self.create_image(0, 0, anchor="nw")
        self.bind("<Configure>", lambda _: self._Redraw())

    def Update_Colors(self, Start_Hex, End_Hex):
        self._Start_Hex = Start_Hex
        self._End_Hex = End_Hex
        self._Redraw()

    def _Redraw(self):
        W = max(16, self.winfo_width())
        New_Img = Make_Horizontal_Gradient_Photo(W, self._Height, self._Start_Hex, self._End_Hex)
        Old_Img = self._Photo_Ref
        self._Photo_Ref = New_Img
        self.itemconfigure(self._Img_Id, image=New_Img)
        del Old_Img


class Clean_Dropdown(tk.Frame):
    def __init__(self, Parent, Variable, Values, Theme, Accent, On_Change=None, Font_Size=10):
        super().__init__(
            Parent,
            bg=Theme["Input_Bg"],
            highlightthickness=0,
            bd=0,
        )
        self._Var = Variable
        self._Values = list(Values)
        self._On_Change = On_Change
        self._Enabled = True
        self._Theme = Theme
        self._Accent = Accent
        self._Font_Size = Font_Size

        self._Btn = tk.Menubutton(
            self,
            textvariable=self._Var,
            anchor="w",
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            activebackground=Theme["Input_Hover"],
            activeforeground=Theme["Text_Primary"],
            font=("Segoe UI", Font_Size),
            relief=tk.FLAT,
            bd=0,
            highlightthickness=0,
            padx=10,
            pady=6,
            indicatoron=False,
            cursor="hand2",
        )
        self._Btn.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._Arrow = tk.Label(
            self,
            text="▾",
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Muted"],
            font=("Segoe UI", Font_Size),
            padx=10,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self._Arrow.pack(side=tk.RIGHT, fill=tk.Y)

        self._Menu = tk.Menu(
            self._Btn,
            tearoff=0,
            bg=Theme["Menu_Bg"],
            fg=Theme["Menu_Fg"],
            activebackground=Accent["Primary"],
            activeforeground=Accent["Fg"],
            font=("Segoe UI", Font_Size),
            bd=0,
            activeborderwidth=0,
        )
        self._Rebuild_Menu()
        self._Btn.configure(menu=self._Menu)
        self._Arrow.bind("<Button-1>", self._Popup)

    def _Rebuild_Menu(self):
        self._Menu.delete(0, tk.END)
        for Val in self._Values:
            self._Menu.add_command(label=Val, command=lambda V=Val: self._Select(V))

    def Update_Theme(self, Theme, Accent, Font_Size=None):
        self._Theme = Theme
        self._Accent = Accent
        if Font_Size is not None:
            self._Font_Size = Font_Size
        self.configure(bg=Theme["Input_Bg"])
        self._Btn.configure(
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"] if self._Enabled else Theme["Btn_Disabled_Fg"],
            activebackground=Theme["Input_Hover"],
            activeforeground=Theme["Text_Primary"],
            font=("Segoe UI", self._Font_Size),
        )
        self._Arrow.configure(
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Muted"] if self._Enabled else Theme["Btn_Disabled_Fg"],
            font=("Segoe UI", self._Font_Size),
        )
        self._Menu.configure(
            bg=Theme["Menu_Bg"],
            fg=Theme["Menu_Fg"],
            activebackground=Accent["Primary"],
            activeforeground=Accent["Fg"],
            font=("Segoe UI", self._Font_Size),
        )

    def _Popup(self, _):
        if not self._Enabled:
            return
        X = self.winfo_rootx()
        Y = self.winfo_rooty() + self.winfo_height() + 2
        self._Menu.tk_popup(X, Y)

    def _Select(self, Val):
        self._Var.set(Val)
        if self._On_Change:
            self._On_Change(Val)

    def Set_Enabled(self, Enabled):
        self._Enabled = Enabled
        State = tk.NORMAL if Enabled else tk.DISABLED
        Cur = "hand2" if Enabled else "arrow"
        Fg = self._Theme["Text_Primary"] if Enabled else self._Theme["Btn_Disabled_Fg"]
        Arrow_Fg = self._Theme["Text_Muted"] if Enabled else self._Theme["Btn_Disabled_Fg"]
        self._Btn.configure(state=State, cursor=Cur, fg=Fg)
        self._Arrow.configure(cursor=Cur, fg=Arrow_Fg)


class In_App_Color_Picker(tk.Toplevel):
    def __init__(self, Parent, Title, Initial_Hex, Theme, Accent, On_Apply):
        super().__init__(Parent)
        self._Theme = Theme
        self._Accent = Accent
        self._On_Apply = On_Apply
        self._Initial_Hex = Normalize_Hex(Initial_Hex, "#FFFFFF")

        R, G, B = Hex_To_Rgb(self._Initial_Hex)
        H, S, V = colorsys.rgb_to_hsv(R / 255.0, G / 255.0, B / 255.0)
        self._Hue = H
        self._Sat = S
        self._Val = V

        self.title(Title)
        self.configure(bg=Theme["Bg_Hex"])
        self.transient(Parent)
        self.grab_set()
        self.resizable(False, False)

        Win_W, Win_H = 440, 326
        Pos_X = Parent.winfo_rootx() + max(20, (Parent.winfo_width() - Win_W) // 2)
        Pos_Y = Parent.winfo_rooty() + max(20, (Parent.winfo_height() - Win_H) // 2)
        self.geometry(f"{Win_W}x{Win_H}+{Pos_X}+{Pos_Y}")
        Apply_Window_Style(self, False, 100, Theme.get("Is_Light", False))

        self._Sv_Size = 200
        self._Hue_W = 24
        self._Hex_Var = tk.StringVar(value=self._Initial_Hex)
        self._Rgb_Var = tk.StringVar(value=f"RGB: {R}, {G}, {B}")
        self._Sv_Photo = None
        self._Hue_Photo = None

        self._Build_Ui(Title)
        self._Render_Hue_Bar()
        self._Render_Sv_Square()
        self._Sync_Markers()

        self.bind("<Escape>", lambda _: self.destroy())
        self.lift()
        self.focus_force()

    def _Build_Ui(self, Title):
        Theme = self._Theme
        Accent = self._Accent

        Top = tk.Frame(self, bg=Theme["Bg_Hex"])
        Top.pack(fill=tk.X, padx=16, pady=(12, 8))

        tk.Label(
            Top,
            text=Title,
            bg=Theme["Bg_Hex"],
            fg=Theme["Text_Primary"],
            font=("Segoe UI", 12, "bold"),
        ).pack(side=tk.LEFT)

        Main = tk.Frame(self, bg=Theme["Bg_Hex"])
        Main.pack(fill=tk.BOTH, expand=True, padx=16, pady=4)

        self._Sv_Canvas = tk.Canvas(
            Main,
            width=self._Sv_Size,
            height=self._Sv_Size,
            bd=0,
            highlightthickness=0,
            cursor="crosshair",
        )
        self._Sv_Canvas.pack(side=tk.LEFT)
        self._Sv_Img_Id = self._Sv_Canvas.create_image(0, 0, anchor="nw")
        self._Sv_Dot_Outer = self._Sv_Canvas.create_oval(0, 0, 10, 10, outline="#FFFFFF", width=2)
        self._Sv_Dot_Inner = self._Sv_Canvas.create_oval(1, 1, 9, 9, outline="#000000", width=1)
        self._Sv_Canvas.bind("<Button-1>", self._On_Sv_Drag)
        self._Sv_Canvas.bind("<B1-Motion>", self._On_Sv_Drag)

        self._Hue_Canvas = tk.Canvas(
            Main,
            width=self._Hue_W,
            height=self._Sv_Size,
            bd=0,
            highlightthickness=0,
            cursor="sb_v_double_arrow",
        )
        self._Hue_Canvas.pack(side=tk.LEFT, padx=(10, 14))
        self._Hue_Img_Id = self._Hue_Canvas.create_image(0, 0, anchor="nw")
        self._Hue_Bar_Line = self._Hue_Canvas.create_rectangle(0, 0, self._Hue_W, 4, outline="#FFFFFF", width=2)
        self._Hue_Canvas.bind("<Button-1>", self._On_Hue_Drag)
        self._Hue_Canvas.bind("<B1-Motion>", self._On_Hue_Drag)

        Side = tk.Frame(Main, bg=Theme["Bg_Hex"])
        Side.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        Swatch_Row = tk.Frame(Side, bg=Theme["Bg_Hex"])
        Swatch_Row.pack(fill=tk.X, pady=(0, 10))

        Old_Col = tk.Frame(Swatch_Row, bg=self._Initial_Hex, width=64, height=34)
        Old_Col.pack(side=tk.LEFT, padx=(0, 6))
        Old_Col.pack_propagate(False)

        self._New_Swatch = tk.Frame(Swatch_Row, bg=self._Initial_Hex, width=64, height=34)
        self._New_Swatch.pack(side=tk.LEFT)
        self._New_Swatch.pack_propagate(False)

        tk.Label(
            Side,
            text="Hex",
            bg=Theme["Bg_Hex"],
            fg=Theme["Text_Muted"],
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill=tk.X)

        Hex_Entry = tk.Entry(
            Side,
            textvariable=self._Hex_Var,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=("Consolas", 11, "bold"),
        )
        Hex_Entry.pack(fill=tk.X, ipady=6, pady=(3, 6))
        Hex_Entry.bind("<Return>", self._On_Hex_Commit)
        Hex_Entry.bind("<KeyRelease>", self._On_Hex_Typed)

        tk.Label(
            Side,
            textvariable=self._Rgb_Var,
            bg=Theme["Bg_Hex"],
            fg=Theme["Text_Secondary"],
            font=("Consolas", 9),
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 10))

        Quick_Colors = [
            "#FFFFFF", "#000000", "#FFD60A", "#22D3EE",
            "#2563EB", "#10B981", "#E11D48", "#8B5CF6",
        ]
        Grid = tk.Frame(Side, bg=Theme["Bg_Hex"])
        Grid.pack(fill=tk.X)
        for Idx, Hex_Val in enumerate(Quick_Colors):
            Btn = tk.Frame(Grid, bg=Hex_Val, width=28, height=22, cursor="hand2")
            Btn.grid(row=Idx // 4, column=Idx % 4, padx=3, pady=3)
            Btn.pack_propagate(False)
            Btn.bind("<Button-1>", lambda _, Hx=Hex_Val: self._Set_From_Hex(Hx))

        Footer = tk.Frame(self, bg=Theme["Bg_Hex"])
        Footer.pack(fill=tk.X, padx=16, pady=(10, 14))

        Flat_Button(
            Footer,
            "✖",
            self.destroy,
            Theme["Btn_Secondary_Bg"],
            Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=("Segoe UI Emoji", 10),
            Pad_X=14,
            Pad_Y=6,
            Tooltip="Cancel",
            Theme_Provider=Theme,
        ).pack(side=tk.RIGHT, padx=(8, 0))

        Gradient_Button(
            Footer,
            "✓ Apply",
            self._Commit_And_Close,
            Accent["Primary"],
            Accent["Grad_End"],
            Accent["Hover"],
            Accent["Hover_Grad_End"],
            Fg=Accent["Fg"],
            Font=("Segoe UI", 9, "bold"),
            Width=94,
            Height=32,
        ).pack(side=tk.RIGHT)

    def _Render_Hue_Bar(self):
        H = self._Sv_Size
        W = self._Hue_W
        Ys = np.linspace(0.0, 1.0, H, endpoint=False)[:, None]
        Arr = np.zeros((H, W, 3), dtype=np.uint8)
        for Row_Idx in range(H):
            R, G, B = colorsys.hsv_to_rgb(float(Ys[Row_Idx, 0]), 1.0, 1.0)
            Arr[Row_Idx, :, 0] = int(R * 255)
            Arr[Row_Idx, :, 1] = int(G * 255)
            Arr[Row_Idx, :, 2] = int(B * 255)
        self._Hue_Photo = ImageTk.PhotoImage(Image.fromarray(Arr, "RGB"))
        self._Hue_Canvas.itemconfigure(self._Hue_Img_Id, image=self._Hue_Photo)

    def _Render_Sv_Square(self):
        N = self._Sv_Size
        Hr, Hg, Hb = colorsys.hsv_to_rgb(self._Hue, 1.0, 1.0)
        S = np.linspace(0.0, 1.0, N)[None, :, None]
        V = np.linspace(1.0, 0.0, N)[:, None, None]
        Base = np.array([[[Hr, Hg, Hb]]], dtype=np.float32)
        Rgb = ((1.0 - S) + S * Base) * V * 255.0
        New_Img = ImageTk.PhotoImage(Image.fromarray(Rgb.astype(np.uint8), "RGB"))
        Old_Img = self._Sv_Photo
        self._Sv_Photo = New_Img
        self._Sv_Canvas.itemconfigure(self._Sv_Img_Id, image=New_Img)
        del Old_Img

    def _Current_Hex(self):
        R, G, B = colorsys.hsv_to_rgb(self._Hue, self._Sat, self._Val)
        return Rgb_To_Hex(round(R * 255), round(G * 255), round(B * 255))

    def _Sync_Markers(self):
        X = int(round(self._Sat * (self._Sv_Size - 1)))
        Y = int(round((1.0 - self._Val) * (self._Sv_Size - 1)))
        self._Sv_Canvas.coords(self._Sv_Dot_Outer, X - 6, Y - 6, X + 6, Y + 6)
        self._Sv_Canvas.coords(self._Sv_Dot_Inner, X - 5, Y - 5, X + 5, Y + 5)

        Hy = int(round(self._Hue * (self._Sv_Size - 1)))
        self._Hue_Canvas.coords(self._Hue_Bar_Line, 0, max(0, Hy - 2), self._Hue_W - 1, min(self._Sv_Size - 1, Hy + 2))

        Hex_Code = self._Current_Hex()
        R, G, B = Hex_To_Rgb(Hex_Code)
        self._Hex_Var.set(Hex_Code)
        self._Rgb_Var.set(f"RGB: {R}, {G}, {B}")
        self._New_Swatch.configure(bg=Hex_Code)

    def _On_Sv_Drag(self, Event):
        self._Sat = max(0.0, min(1.0, Event.x / max(1, self._Sv_Size - 1)))
        self._Val = 1.0 - max(0.0, min(1.0, Event.y / max(1, self._Sv_Size - 1)))
        self._Sync_Markers()

    def _On_Hue_Drag(self, Event):
        self._Hue = max(0.0, min(0.9999, Event.y / max(1, self._Sv_Size - 1)))
        self._Render_Sv_Square()
        self._Sync_Markers()

    def _Set_From_Hex(self, Hex_Code):
        Clean = Normalize_Hex(Hex_Code, "")
        if not Clean:
            return
        R, G, B = Hex_To_Rgb(Clean)
        H, S, V = colorsys.rgb_to_hsv(R / 255.0, G / 255.0, B / 255.0)
        self._Hue = H
        self._Sat = S
        self._Val = V
        self._Render_Sv_Square()
        self._Sync_Markers()

    def _On_Hex_Typed(self, _):
        Raw = self._Hex_Var.get().strip().lstrip("#")
        if len(Raw) == 6 and all(C in "0123456789abcdefABCDEF" for C in Raw):
            self._Set_From_Hex("#" + Raw)

    def _On_Hex_Commit(self, _):
        self._Set_From_Hex(self._Hex_Var.get())

    def _Commit_And_Close(self):
        Chosen = Normalize_Hex(self._Hex_Var.get(), self._Current_Hex())
        if self._On_Apply:
            self._On_Apply(Chosen)
        self.destroy()


class Font_Preview_Picker(tk.Frame):
    def __init__(self, Parent, Font_Var, Fonts_List, Theme, Accent, On_Change=None, On_Import_Font=None, Font_Size=10):
        super().__init__(
            Parent,
            bg=Theme["Input_Bg"],
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        self._Var = Font_Var
        self._Fonts = list(Fonts_List)
        self._Theme = Theme
        self._Accent = Accent
        self._On_Change = On_Change
        self._On_Import_Font = On_Import_Font
        self._Font_Size = Font_Size
        self._Enabled = True
        self._Popup_Win = None
        self._Thumb_Cache = {}
        self._Current_Preview_Img = None

        self._Name_Lbl = tk.Label(
            self,
            textvariable=self._Var,
            anchor="w",
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            font=("Segoe UI", Font_Size, "bold"),
            padx=10,
            cursor="hand2",
        )
        self._Name_Lbl.pack(side=tk.LEFT, fill=tk.Y)

        self._Arrow = tk.Label(
            self,
            text="▾",
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Muted"],
            font=("Segoe UI", Font_Size),
            padx=10,
            cursor="hand2",
        )
        self._Arrow.pack(side=tk.RIGHT, fill=tk.Y)

        self._Preview_Lbl = tk.Label(
            self,
            bg=Theme["Input_Bg"],
            bd=0,
            cursor="hand2",
        )
        self._Preview_Lbl.pack(side=tk.RIGHT, padx=(4, 0), pady=2)

        for Widget in (self, self._Name_Lbl, self._Preview_Lbl, self._Arrow):
            Widget.bind("<Button-1>", self._Open_Gallery)

        self.Refresh_Inline_Preview()

    def Update_Fonts_List(self, Fonts_List):
        self._Fonts = list(Fonts_List)
        self._Thumb_Cache.clear()
        self.Refresh_Inline_Preview()

    def Update_Theme(self, Theme, Accent, Font_Size=None):
        self._Theme = Theme
        self._Accent = Accent
        if Font_Size is not None:
            self._Font_Size = Font_Size
        self._Thumb_Cache.clear()
        self.configure(bg=Theme["Input_Bg"])
        self._Name_Lbl.configure(
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"] if self._Enabled else Theme["Btn_Disabled_Fg"],
            font=("Segoe UI", self._Font_Size, "bold"),
        )
        self._Preview_Lbl.configure(bg=Theme["Input_Bg"])
        self._Arrow.configure(
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Muted"] if self._Enabled else Theme["Btn_Disabled_Fg"],
            font=("Segoe UI", self._Font_Size),
        )
        self.Refresh_Inline_Preview()

    def _Find_Font_Record(self, Label):
        for Item in self._Fonts:
            if Item[0] == Label:
                return Item
        return self._Fonts[0] if self._Fonts else ("Default Font", "", None, "Clean Sans")

    def Refresh_Inline_Preview(self):
        Record = self._Find_Font_Record(self._Var.get())
        Bg_Rgb = Hex_To_Rgb(self._Theme["Input_Bg"], (24, 27, 34))
        Fg_Rgb = Hex_To_Rgb(self._Theme["Text_Secondary"], (209, 213, 219))
        Pil_Img = Render_Font_Preview_Pil(
            Record[1],
            Record[2],
            Sample_Text="Sample AaBb",
            Width=94,
            Height=26,
            Text_Color=(*Fg_Rgb, 255),
            Bg_Color=(*Bg_Rgb, 255),
        )
        New_Preview_Img = ImageTk.PhotoImage(Pil_Img)
        Old_Preview_Img = self._Current_Preview_Img
        self._Current_Preview_Img = New_Preview_Img
        self._Preview_Lbl.configure(image=New_Preview_Img)
        del Old_Preview_Img

    def Set_Enabled(self, Enabled):
        self._Enabled = Enabled
        Cur = "hand2" if Enabled else "arrow"
        Fg = self._Theme["Text_Primary"] if Enabled else self._Theme["Btn_Disabled_Fg"]
        Arrow_Fg = self._Theme["Text_Muted"] if Enabled else self._Theme["Btn_Disabled_Fg"]
        for W in (self, self._Name_Lbl, self._Preview_Lbl, self._Arrow):
            W.configure(cursor=Cur)
        self._Name_Lbl.configure(fg=Fg)
        self._Arrow.configure(fg=Arrow_Fg)

    def _Open_Gallery(self, _=None):
        if not self._Enabled:
            return
        if self._Popup_Win and self._Popup_Win.winfo_exists():
            self._Popup_Win.lift()
            self._Popup_Win.focus_force()
            return

        Theme = self._Theme
        Accent = self._Accent
        Root = self.winfo_toplevel()

        Win = tk.Toplevel(Root)
        Win.title("Font Gallery")
        Win.configure(bg=Theme["Bg_Hex"])
        Win.transient(Root)
        Win.grab_set()
        Win.resizable(True, True)
        self._Popup_Win = Win

        Pop_W = min(680, max(500, Root.winfo_width() - 40))
        Pop_H = min(640, max(440, Root.winfo_height() - 80))
        Pos_X = Root.winfo_rootx() + max(10, (Root.winfo_width() - Pop_W) // 2)
        Pos_Y = Root.winfo_rooty() + max(10, (Root.winfo_height() - Pop_H) // 2)
        Win.geometry(f"{Pop_W}x{Pop_H}+{Pos_X}+{Pos_Y}")
        Apply_Window_Style(Win, False, 100, Theme.get("Is_Light", False))

        Header = tk.Frame(Win, bg=Theme["Bg_Hex"])
        Header.pack(fill=tk.X, padx=18, pady=(14, 8))

        tk.Label(
            Header,
            text=f"Fonts ({len(self._Fonts)})",
            bg=Theme["Bg_Hex"],
            fg=Theme["Text_Primary"],
            font=("Segoe UI", 13, "bold"),
        ).pack(side=tk.LEFT)

        if self._On_Import_Font:
            Gradient_Button(
                Header,
                "+ Custom Font",
                lambda: self._Import_Font_Action(Win),
                Accent["Primary"],
                Accent["Grad_End"],
                Accent["Hover"],
                Accent["Hover_Grad_End"],
                Fg=Accent["Fg"],
                Font=("Segoe UI", 9, "bold"),
                Width=116,
                Height=30,
            ).pack(side=tk.RIGHT)

        Filter_Bar = tk.Frame(Win, bg=Theme["Bg_Hex"])
        Filter_Bar.pack(fill=tk.X, padx=18, pady=(0, 8))

        Search_Var = tk.StringVar()
        Category_Var = tk.StringVar(value="All")

        Search_Entry = tk.Entry(
            Filter_Bar,
            textvariable=Search_Var,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=("Segoe UI", 10),
        )
        Search_Entry.pack(fill=tk.X, ipady=6, pady=(0, 8))
        Search_Entry.focus_set()

        Cat_Row = tk.Frame(Filter_Bar, bg=Theme["Bg_Hex"])
        Cat_Row.pack(fill=tk.X)
        Cat_Buttons = {}

        Body = tk.Frame(Win, bg=Theme["Bg_Hex"])
        Body.pack(fill=tk.BOTH, expand=True, padx=18, pady=(0, 14))

        List_Canvas = tk.Canvas(Body, bg=Theme["Input_Bg"], highlightthickness=0, bd=0)
        List_Canvas.pack(fill=tk.BOTH, expand=True)

        Inner = tk.Frame(List_Canvas, bg=Theme["Input_Bg"])
        Inner_Id = List_Canvas.create_window((0, 0), window=Inner, anchor="nw")

        Row_Photo_Refs = []

        Inner.bind("<Configure>", lambda _: List_Canvas.configure(scrollregion=List_Canvas.bbox("all")))
        List_Canvas.bind("<Configure>", lambda Ev: List_Canvas.itemconfigure(Inner_Id, width=Ev.width))
        Win.bind("<MouseWheel>", lambda Ev: List_Canvas.yview_scroll(int(-1 * (Ev.delta / 120)), "units") if List_Canvas.winfo_exists() else None)
        Win.bind("<Escape>", lambda _: Win.destroy())

        def _Update_Cat_Buttons():
            Cur_Cat = Category_Var.get()
            for Cat_Name, Btn in Cat_Buttons.items():
                if Cat_Name == Cur_Cat:
                    Btn.Update_Appearance(Bg=Accent["Primary"], Hover_Bg=Accent["Hover"], Fg=Accent["Fg"])
                else:
                    Btn.Update_Appearance(Bg=Theme["Card_Bg_Hex"], Hover_Bg=Theme["Card_Hover_Hex"], Fg=Theme["Text_Secondary"])

        def _Render_Rows(*_):
            for Child in Inner.winfo_children():
                Child.destroy()
            Row_Photo_Refs.clear()

            Query = Search_Var.get().strip().lower()
            Cat_Filter = Category_Var.get()
            Selected_Label = self._Var.get()

            Filtered = [
                (L, P, V, C)
                for (L, P, V, C) in self._Fonts
                if (Cat_Filter == "All" or C == Cat_Filter)
                and (not Query or Query in L.lower() or Query in C.lower())
            ]

            if not Filtered:
                tk.Label(
                    Inner,
                    text="No Matching Fonts Found.",
                    bg=Theme["Input_Bg"],
                    fg=Theme["Text_Muted"],
                    font=("Segoe UI", 10),
                    pady=24,
                ).pack(fill=tk.X)
                return

            Fg_Text = Hex_To_Rgb(Theme["Text_Primary"], (248, 250, 252))

            for Label, Path_Str, Var_Name, Cat in Filtered:
                Is_Selected = Label == Selected_Label
                Bg_Hex = Theme["Card_Bg_Hex"] if Is_Selected else Theme["Input_Bg"]
                Bg_Rgb = Hex_To_Rgb(Bg_Hex, (24, 27, 34))

                Row = tk.Frame(Inner, bg=Bg_Hex, cursor="hand2")
                Row.pack(fill=tk.X, padx=6, pady=3)

                if Is_Selected:
                    Accent_Bar = tk.Frame(Row, bg=Accent["Primary"], width=4)
                    Accent_Bar.pack(side=tk.LEFT, fill=tk.Y)

                Left_Info = tk.Frame(Row, bg=Bg_Hex, cursor="hand2")
                Left_Info.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=6)

                Name_Lbl = tk.Label(
                    Left_Info,
                    text=Label,
                    anchor="w",
                    bg=Bg_Hex,
                    fg=Accent["Text_Accent"] if Is_Selected else Theme["Text_Primary"],
                    font=("Segoe UI", 10, "bold"),
                    cursor="hand2",
                )
                Name_Lbl.pack(anchor="w")

                Cat_Lbl = tk.Label(
                    Left_Info,
                    text=Cat,
                    anchor="w",
                    bg=Bg_Hex,
                    fg=Theme["Text_Muted"],
                    font=("Segoe UI", 8),
                    cursor="hand2",
                )
                Cat_Lbl.pack(anchor="w")

                Cache_Key = (Label, Bg_Hex)
                if Cache_Key not in self._Thumb_Cache:
                    Pil_Thumb = Render_Font_Preview_Pil(
                        Path_Str,
                        Var_Name,
                        Sample_Text="Quick Captions AaBbCc",
                        Width=250,
                        Height=36,
                        Text_Color=(*Fg_Text, 255),
                        Bg_Color=(*Bg_Rgb, 255),
                    )
                    self._Thumb_Cache[Cache_Key] = ImageTk.PhotoImage(Pil_Thumb)
                Photo = self._Thumb_Cache[Cache_Key]
                Row_Photo_Refs.append(Photo)

                Img_Lbl = tk.Label(Row, image=Photo, bg=Bg_Hex, bd=0, cursor="hand2")
                Img_Lbl.pack(side=tk.RIGHT, padx=10, pady=4)

                def _Choose(_, Chosen=Label):
                    self._Var.set(Chosen)
                    self.Refresh_Inline_Preview()
                    Win.destroy()
                    if self._On_Change:
                        self._On_Change(Chosen)

                for Click_Widget in (Row, Left_Info, Name_Lbl, Cat_Lbl, Img_Lbl):
                    Click_Widget.bind("<Button-1>", _Choose)

            List_Canvas.yview_moveto(0.0)

        for Cat_Name in Font_Categories:
            Btn = Flat_Button(
                Cat_Row,
                Cat_Name,
                lambda C=Cat_Name: (Category_Var.set(C), _Update_Cat_Buttons(), _Render_Rows()),
                Bg=Theme["Card_Bg_Hex"],
                Hover_Bg=Theme["Card_Hover_Hex"],
                Fg=Theme["Text_Secondary"],
                Font=("Segoe UI", 8, "bold"),
                Pad_X=9,
                Pad_Y=3,
            )
            Btn.pack(side=tk.LEFT, padx=(0, 4))
            Cat_Buttons[Cat_Name] = Btn

        Search_Var.trace_add("write", _Render_Rows)
        _Update_Cat_Buttons()
        _Render_Rows()

    def _Import_Font_Action(self, Parent_Win):
        Selected = filedialog.askopenfilename(
            parent=Parent_Win,
            title="Select Font File",
            filetypes=[("Font Files", "*.ttf *.otf *.ttc"), ("All Files", "*.*")],
        )
        if not Selected:
            return
        Src = Path(Selected)
        Dest_Dir = Get_Custom_Fonts_Dir()
        Dest = Dest_Dir / Src.name
        try:
            if Src.resolve() != Dest.resolve():
                shutil.copy2(Src, Dest)
        except Exception:
            Dest = Src

        if self._On_Import_Font:
            self._On_Import_Font(str(Dest))
        Parent_Win.destroy()
        self._Open_Gallery()


class Color_Swatch_Picker(tk.Frame):
    def __init__(self, Parent, Title, Color_Var, Presets, Theme, Accent, On_Change=None, Font_Size=9):
        super().__init__(Parent, bg=Theme["Card_Bg_Hex"], bd=0, highlightthickness=0)
        self._Title = Title
        self._Var = Color_Var
        self._Hex_Entry_Var = tk.StringVar(value=Normalize_Hex(Color_Var.get()))
        self._Presets = list(Presets)
        self._Theme = Theme
        self._Accent = Accent
        self._On_Change = On_Change
        self._Font_Size = Font_Size
        self._Enabled = True
        self._Swatch_Items = []
        self._Internal_Update = False

        self._Row = tk.Frame(self, bg=Theme["Card_Bg_Hex"])
        self._Row.pack(fill=tk.X)

        self._Title_Lbl = tk.Label(
            self._Row,
            text=Title,
            bg=Theme["Card_Bg_Hex"],
            fg=Theme["Text_Secondary"],
            font=("Segoe UI", Font_Size, "bold"),
            width=12,
            anchor="w",
        )
        self._Title_Lbl.pack(side=tk.LEFT)

        self._Preview_Box = tk.Frame(
            self._Row,
            width=22,
            height=22,
            bg=Normalize_Hex(self._Var.get()),
            cursor="hand2",
        )
        self._Preview_Box.pack(side=tk.LEFT, padx=(4, 6))
        self._Preview_Box.pack_propagate(False)
        self._Preview_Box.bind("<Button-1>", self._Open_Color_Dialog)

        self._Hex_Entry = tk.Entry(
            self._Row,
            textvariable=self._Hex_Entry_Var,
            width=8,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=("Consolas", Font_Size, "bold"),
            justify="center",
        )
        self._Hex_Entry.pack(side=tk.LEFT, ipady=3, padx=(0, 8))
        self._Hex_Entry.bind("<KeyRelease>", self._On_Hex_Key)
        self._Hex_Entry.bind("<Return>", self._On_Hex_Enter)
        self._Hex_Entry.bind("<FocusOut>", self._On_Hex_Enter)

        self._Swatches_Wrap = tk.Frame(self._Row, bg=Theme["Card_Bg_Hex"])
        self._Swatches_Wrap.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self._Pick_Btn = Flat_Button(
            self._Row,
            "🎨",
            self._Open_Color_Dialog,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 9),
            Pad_X=8,
            Pad_Y=2,
            Tooltip=f"Pick {Title}",
            Theme_Provider=lambda: self._Theme,
        )
        self._Pick_Btn.pack(side=tk.RIGHT)

        self._Var.trace_add("write", self._On_Var_External_Change)
        self._Build_Swatches()

    def _Build_Swatches(self):
        for Child in self._Swatches_Wrap.winfo_children():
            Child.destroy()
        self._Swatch_Items.clear()

        Current_Hex = Normalize_Hex(self._Var.get())
        for _, Hex_Code in self._Presets:
            Is_Sel = Normalize_Hex(Hex_Code) == Current_Hex
            Slot = tk.Frame(self._Swatches_Wrap, bg=self._Theme["Card_Bg_Hex"], cursor="hand2")
            Slot.pack(side=tk.LEFT, padx=(0, 5))

            Chip = tk.Frame(Slot, width=20, height=16, bg=Hex_Code, cursor="hand2")
            Chip.pack()
            Chip.pack_propagate(False)

            Bar = tk.Frame(
                Slot,
                width=20,
                height=3,
                bg=self._Accent["Primary"] if Is_Sel else self._Theme["Card_Bg_Hex"],
            )
            Bar.pack(pady=(2, 0))
            Bar.pack_propagate(False)

            Slot.bind("<Button-1>", lambda _, H=Hex_Code: self._Pick_Color(H))
            Chip.bind("<Button-1>", lambda _, H=Hex_Code: self._Pick_Color(H))
            Bar.bind("<Button-1>", lambda _, H=Hex_Code: self._Pick_Color(H))
            self._Swatch_Items.append((Slot, Chip, Bar, Hex_Code))

    def _Refresh_Selection(self):
        Current_Hex = Normalize_Hex(self._Var.get())
        self._Preview_Box.configure(bg=Current_Hex)
        if not self._Internal_Update:
            self._Hex_Entry_Var.set(Current_Hex)
        for _, _, Bar, Hex_Code in self._Swatch_Items:
            Is_Sel = Normalize_Hex(Hex_Code) == Current_Hex
            Bar.configure(bg=self._Accent["Primary"] if Is_Sel else self._Theme["Card_Bg_Hex"])

    def _On_Var_External_Change(self, *_):
        self._Refresh_Selection()

    def _On_Hex_Key(self, _):
        if not self._Enabled:
            return
        Raw = self._Hex_Entry_Var.get().strip().lstrip("#")
        if len(Raw) == 6 and all(C in "0123456789abcdefABCDEF" for C in Raw):
            Clean = "#" + Raw.upper()
            self._Internal_Update = True
            self._Var.set(Clean)
            self._Internal_Update = False
            self._Refresh_Selection()
            if self._On_Change:
                self._On_Change(Clean)

    def _On_Hex_Enter(self, _):
        if not self._Enabled:
            return
        Clean = Normalize_Hex(self._Hex_Entry_Var.get(), Normalize_Hex(self._Var.get()))
        self._Pick_Color(Clean)

    def _Pick_Color(self, Hex_Code):
        if not self._Enabled:
            return
        Clean = Normalize_Hex(Hex_Code)
        self._Hex_Entry_Var.set(Clean)
        self._Var.set(Clean)
        self._Refresh_Selection()
        if self._On_Change:
            self._On_Change(Clean)

    def _Open_Color_Dialog(self, _=None):
        if not self._Enabled:
            return
        In_App_Color_Picker(
            self.winfo_toplevel(),
            self._Title,
            self._Var.get(),
            self._Theme,
            self._Accent,
            self._Pick_Color,
        )

    def Update_Theme(self, Theme, Accent, Font_Size=None):
        self._Theme = Theme
        self._Accent = Accent
        if Font_Size is not None:
            self._Font_Size = Font_Size
        self.configure(bg=Theme["Card_Bg_Hex"])
        self._Row.configure(bg=Theme["Card_Bg_Hex"])
        self._Swatches_Wrap.configure(bg=Theme["Card_Bg_Hex"])
        self._Title_Lbl.configure(
            bg=Theme["Card_Bg_Hex"],
            fg=Theme["Text_Secondary"],
            font=("Segoe UI", self._Font_Size, "bold"),
        )
        self._Hex_Entry.configure(
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=Accent["Primary"],
            font=("Consolas", self._Font_Size, "bold"),
        )
        self._Pick_Btn.Update_Appearance(
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
        )
        self._Build_Swatches()
        self._Refresh_Selection()

    def Set_Enabled(self, Enabled):
        self._Enabled = Enabled
        Cur = "hand2" if Enabled else "arrow"
        self._Preview_Box.configure(cursor=Cur)
        self._Hex_Entry.configure(state=tk.NORMAL if Enabled else tk.DISABLED)
        self._Pick_Btn.Set_Enabled(Enabled)
        for Slot, Chip, Bar, _ in self._Swatch_Items:
            Slot.configure(cursor=Cur)
            Chip.configure(cursor=Cur)
            Bar.configure(cursor=Cur)


class Clean_Progress_Bar(tk.Canvas):
    def __init__(self, Parent, Theme, Accent, Height=8):
        super().__init__(
            Parent,
            height=Height,
            bg=Theme["Track_Bg"],
            highlightthickness=0,
            bd=0,
        )
        self._Theme = Theme
        self._Accent = Accent
        self._Bar_H = Height
        self._Pct = 0.0
        self._Fill_Img = None
        self._Img_Id = self.create_image(0, 0, anchor="nw")
        self.bind("<Configure>", lambda _: self._Draw())
        self._Draw()

    def Update_Theme(self, Theme, Accent):
        self._Theme = Theme
        self._Accent = Accent
        self.configure(bg=Theme["Track_Bg"])
        self._Draw()

    def Set(self, Pct):
        self._Pct = min(100.0, max(0.0, float(Pct)))
        self._Draw()

    def _Draw(self):
        W = max(10, self.winfo_width())
        H = max(4, self.winfo_height())
        Fill_W = int(W * (self._Pct / 100.0))
        if Fill_W <= 0:
            self.itemconfigure(self._Img_Id, image="")
            return
        New_Img = Make_Horizontal_Gradient_Photo(
            max(8, Fill_W),
            H,
            self._Accent["Primary"],
            self._Accent["Grad_End"],
        )
        Old_Img = self._Fill_Img
        self._Fill_Img = New_Img
        self.itemconfigure(self._Img_Id, image=New_Img)
        del Old_Img
