import copy
import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from PIL import ImageTk

from Files.App_Config import (
    Active_Bg_Presets,
    Active_Color_Presets,
    Custom_Size_Presets,
    Model_Options,
    Pill_Bg_Presets,
    Position_Options,
    Preview_Bg_Custom_Presets,
    Style_Options,
    Text_Case_Options,
    Text_Color_Presets,
    Theme_Palettes,
)
from Files.Audio_Transcriber import Is_Model_Cached
from Files.Caption_Renderer import Build_Preview_Data, Render_Preview_Stage_Image
from Files.Font_Manager import Get_Available_Fonts
from Files.Gui_Widgets import (
    Apply_Window_Style,
    Clean_Dropdown,
    Clean_Progress_Bar,
    Color_Swatch_Picker,
    Flat_Button,
    Font_Preview_Picker,
    Gradient_Button,
    Gradient_Strip,
    In_App_Color_Picker,
)
from Files.Model_Manager_Dialog import Model_Manager_Dialog
from Files.Settings_Dialog import Settings_Dialog
from Files.Settings_Manager import (
    Build_Dynamic_Accent,
    Clamp_Int,
    Is_Color_Close_To_Screen,
    Load_Settings,
    Normalize_Hex,
    Reset_Settings,
    Save_Settings,
    Snap_Even_Int,
)
from Files.Video_Processor import (
    Inspect_Video_Metadata,
    Process_Video,
    Resolve_Output_Folder,
)


class Caption_App:
    def __init__(self):
        self.Settings = Load_Settings()
        self.Fonts = Get_Available_Fonts(self.Settings.get("Custom_Font_Path", ""))
        self.Last_Output_Folder = None
        self.Worker_Thread = None
        self.Cancel_Event = threading.Event()

        self.Source_W = 1920
        self.Source_H = 1080
        self.Source_Fps = 30.0
        self.Source_Duration = 0.0
        self.Preview_Active_Word_Idx = 0
        self.Preview_Playing = True
        self.Preview_Photo = None
        self._Sample_After_Id = None
        self._Geom_Save_After_Id = None
        self._Tick_After_Id = None
        self._Preview_Viewport_W = 460
        self._Preview_Viewport_H = 260
        self._Running_Job = False
        self._Closing = False
        self._Layout_Mode = None

        self.Root = tk.Tk()
        self.Root.title("Captions")
        self.Root.minsize(680, 620)

        self.Theme = Theme_Palettes.get(self.Settings["Theme_Name"], Theme_Palettes["Light Dark"])
        self.Accent = Build_Dynamic_Accent(self.Settings, self.Theme)
        self.Root.configure(bg=self.Theme["Bg_Hex"])

        self._Init_Vars()
        self._Build_Ui()
        self._Restore_Last_Window_Geometry()
        Apply_Window_Style(
            self.Root,
            self.Settings.get("Glassy_Look", False),
            self.Settings.get("Window_Opacity", 100),
            self.Theme.get("Is_Light", False),
        )

        self._Refresh_Caption_Preview()
        self.Root.after(40, self._Update_Cache_Badge_Async)
        self._Tick_After_Id = self.Root.after(700, self._Tick_Preview_Animation)
        if self.Settings.get("Auto_Browse_On_Launch", False):
            self.Root.after(200, self.Browse_Video)

        self.Root.protocol("WM_DELETE_WINDOW", self._On_Close)

    def _Init_Vars(self):
        Default_Model_Label = next(
            (Label for Key, Label in Model_Options if Key == self.Settings.get("Model_Name", "small")),
            Model_Options[2][1],
        )
        Available_Font_Labels = [F[0] for F in self.Fonts]
        Saved_Font = self.Settings.get("Font_Label", Available_Font_Labels[0])
        if Saved_Font not in Available_Font_Labels:
            Saved_Font = Available_Font_Labels[0]

        self.Video_Var = tk.StringVar()
        self.Output_Folder_Var = tk.StringVar(value=self.Settings.get("Output_Folder", ""))
        self.Video_Meta_Var = tk.StringVar(value="1920×1080")
        self.Model_Var = tk.StringVar(value=Default_Model_Label)
        self.Font_Var = tk.StringVar(value=Saved_Font)
        self.Font_Scale_Var = tk.StringVar(value=f"{self.Settings.get('Font_Size_Scale', 100)}%")
        self.Text_Case_Short_Var = tk.StringVar(value=self._Case_Short_Label(self.Settings.get("Text_Case", "As Spoken (Original)")))
        self.Style_Var = tk.StringVar(value=self.Settings.get("Style_Name", Style_Options[0]))
        self.Pos_Var = tk.StringVar(value=self.Settings.get("Position_Name", Position_Options[0]))

        self.Text_Color_Var = tk.StringVar(value=self.Settings.get("Text_Color", "#FFFFFF"))
        self.Active_Color_Var = tk.StringVar(value=self.Settings.get("Active_Color", "#FFFFFF"))
        self.Active_Bg_Color_Var = tk.StringVar(value=self.Settings.get("Active_Bg_Color", "#2563EB"))
        self.Pill_Bg_Color_Var = tk.StringVar(value=self.Settings.get("Pill_Bg_Color", "#101218"))

        self.Res_Mode_Var = tk.StringVar(value=self.Settings.get("Resolution_Mode", "Auto (+Padding)"))
        self.Padding_Var = tk.StringVar(value=str(self.Settings.get("Padding_Px", 20)))
        self.Custom_W_Var = tk.StringVar(value=str(self.Settings.get("Custom_Output_W", 1080)))
        self.Custom_H_Var = tk.StringVar(value=str(self.Settings.get("Custom_Output_H", 320)))

        self.Preview_Text_Var = tk.StringVar(value=self.Settings.get("Preview_Sample_Text", "Your Captions Look Like This Right Here"))
        self.Preview_Bg_Var = tk.StringVar(value=self.Settings.get("Preview_Bg_Mode", "Black"))
        self.Preview_Bg_Custom_Var = tk.StringVar(value=self.Settings.get("Preview_Bg_Custom_Color", "#1E293B"))
        self.Preview_Res_Badge_Var = tk.StringVar(value="Auto")
        self.Preview_Summary_Var = tk.StringVar(value="")
        self.Color_Warning_Var = tk.StringVar(value="")

        self.Status_Var = tk.StringVar(value="Ready")
        self.Cache_Badge_Var = tk.StringVar(value="...")

    def _Case_Short_Label(self, Case_Name):
        if Case_Name == "Title Case":
            return "Tt"
        if Case_Name == "Upper Case":
            return "AA"
        if Case_Name == "Lower Case":
            return "aa"
        return "Aa"

    def _Ui_Font(self, Base_Size, Weight=""):
        Scale = max(0.85, min(1.30, float(self.Settings.get("Ui_Scale", 100)) / 100.0))
        Scaled = max(7, int(round(Base_Size * Scale)))
        if Weight:
            return ("Segoe UI", Scaled, Weight)
        return ("Segoe UI", Scaled)

    def _Build_Ui(self):
        Theme = self.Theme
        Accent = self.Accent
        Card_Bg = Theme["Card_Bg_Hex"]

        self.Top_Gradient = Gradient_Strip(self.Root, Accent["Primary"], Accent["Grad_End"], Height=3)
        self.Top_Gradient.pack(fill=tk.X)

        self.Main_Shell = tk.Frame(self.Root, bg=Theme["Bg_Hex"], bd=0)
        self.Main_Shell.pack(fill=tk.BOTH, expand=True, padx=16, pady=10)

        self.Header_Bar = tk.Frame(self.Main_Shell, bg=Theme["Bg_Hex"])

        self.Lbl_Header_Meta = tk.Label(
            self.Header_Bar,
            textvariable=self.Video_Meta_Var,
            bg=Theme["Bg_Hex"],
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(9, "bold"),
        )
        self.Lbl_Header_Meta.pack(side=tk.LEFT, pady=2)

        Header_Btns = tk.Frame(self.Header_Bar, bg=Theme["Bg_Hex"])
        Header_Btns.pack(side=tk.RIGHT)

        self.Settings_Btn = Flat_Button(
            Header_Btns,
            "⚙",
            self.Open_Settings_Dialog,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 12),
            Pad_X=11,
            Pad_Y=4,
            Tooltip="Settings",
            Theme_Provider=lambda: self.Theme,
        )
        self.Settings_Btn.pack(side=tk.RIGHT, padx=(6, 0))

        self.Models_Btn = Flat_Button(
            Header_Btns,
            "📥",
            self.Open_Model_Manager,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 12),
            Pad_X=11,
            Pad_Y=4,
            Tooltip="Whisper Models (Download / Delete)",
            Theme_Provider=lambda: self.Theme,
        )
        self.Models_Btn.pack(side=tk.RIGHT)

        self.Left_Col = tk.Frame(self.Main_Shell, bg=Theme["Bg_Hex"])
        self.Left_Col.columnconfigure(0, weight=1)
        self.Left_Col.rowconfigure(3, weight=1)

        self.Video_Card = tk.Frame(self.Left_Col, bg=Card_Bg, padx=14, pady=10)
        self.Video_Card.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.Video_Card.columnconfigure(1, weight=1)

        self.Lbl_Video_Row = tk.Label(
            self.Video_Card,
            text="Video",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(9, "bold"),
            width=7,
            anchor="w",
        )
        self.Lbl_Video_Row.grid(row=0, column=0, sticky="w", pady=(0, 6))

        self.Path_Entry = tk.Entry(
            self.Video_Card,
            textvariable=self.Video_Var,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=self._Ui_Font(10),
        )
        self.Path_Entry.grid(row=0, column=1, sticky="ew", ipady=5, padx=(4, 6), pady=(0, 6))

        self.Browse_Btn = Flat_Button(
            self.Video_Card,
            "📂",
            self.Browse_Video,
            Bg=Accent["Primary"],
            Hover_Bg=Accent["Hover"],
            Fg=Accent["Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 11),
            Pad_X=11,
            Pad_Y=4,
            Tooltip="Browse Video",
            Theme_Provider=lambda: self.Theme,
        )
        self.Browse_Btn.grid(row=0, column=2, columnspan=2, sticky="e", pady=(0, 6))

        self.Lbl_Output_Row = tk.Label(
            self.Video_Card,
            text="Output",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(9, "bold"),
            width=7,
            anchor="w",
        )
        self.Lbl_Output_Row.grid(row=1, column=0, sticky="w")

        self.Out_Entry = tk.Entry(
            self.Video_Card,
            textvariable=self.Output_Folder_Var,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=self._Ui_Font(9),
        )
        self.Out_Entry.grid(row=1, column=1, sticky="ew", ipady=5, padx=(4, 6))
        self.Out_Entry.bind("<FocusOut>", lambda _: self._On_Output_Folder_Typed())
        self.Out_Entry.bind("<Return>", lambda _: self._On_Output_Folder_Typed())

        self.Out_Browse_Btn = Flat_Button(
            self.Video_Card,
            "📁",
            self.Browse_Output_Folder,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 10),
            Pad_X=9,
            Pad_Y=4,
            Tooltip="Choose Output Folder (Blank = Video Folder)",
            Theme_Provider=lambda: self.Theme,
        )
        self.Out_Browse_Btn.grid(row=1, column=2, padx=(0, 4))

        self.Out_Reset_Btn = Flat_Button(
            self.Video_Card,
            "↺",
            self._Reset_Output_Folder,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 10),
            Pad_X=8,
            Pad_Y=4,
            Tooltip="Reset Output To Video Folder",
            Theme_Provider=lambda: self.Theme,
        )
        self.Out_Reset_Btn.grid(row=1, column=3)

        self.Typo_Card = tk.Frame(self.Left_Col, bg=Card_Bg, padx=14, pady=10)
        self.Typo_Card.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.Typo_Card.columnconfigure(0, weight=1, uniform="Typo")
        self.Typo_Card.columnconfigure(1, weight=1, uniform="Typo")

        Model_Head = tk.Frame(self.Typo_Card, bg=Card_Bg)
        Model_Head.grid(row=0, column=0, sticky="ew", padx=(0, 6), pady=(0, 3))

        self.Lbl_Whisper = tk.Label(
            Model_Head,
            text="Model",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(9, "bold"),
        )
        self.Lbl_Whisper.pack(side=tk.LEFT)

        self.Cache_Lbl = tk.Label(
            Model_Head,
            textvariable=self.Cache_Badge_Var,
            bg=Card_Bg,
            fg="#34D399",
            font=self._Ui_Font(8, "bold"),
        )
        self.Cache_Lbl.pack(side=tk.RIGHT)

        Font_Head = tk.Frame(self.Typo_Card, bg=Card_Bg)
        Font_Head.grid(row=0, column=1, sticky="ew", padx=(6, 0), pady=(0, 3))

        self.Lbl_Font = tk.Label(
            Font_Head,
            text="Font",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(9, "bold"),
        )
        self.Lbl_Font.pack(side=tk.LEFT)

        Font_Size_Bar = tk.Frame(Font_Head, bg=Card_Bg)
        Font_Size_Bar.pack(side=tk.RIGHT)

        self.Font_Plus_Btn = Flat_Button(
            Font_Size_Bar,
            "+",
            lambda: self._Bump_Font_Scale(10),
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=("Segoe UI", 8, "bold"),
            Pad_X=6,
            Pad_Y=1,
            Tooltip="Increase Font Size",
            Theme_Provider=lambda: self.Theme,
        )
        self.Font_Plus_Btn.pack(side=tk.RIGHT)

        self.Lbl_Font_Scale = tk.Label(
            Font_Size_Bar,
            textvariable=self.Font_Scale_Var,
            bg=Card_Bg,
            fg=Theme["Text_Secondary"],
            font=("Consolas", 8, "bold"),
            padx=5,
        )
        self.Lbl_Font_Scale.pack(side=tk.RIGHT)

        self.Font_Minus_Btn = Flat_Button(
            Font_Size_Bar,
            "−",
            lambda: self._Bump_Font_Scale(-10),
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=("Segoe UI", 8, "bold"),
            Pad_X=6,
            Pad_Y=1,
            Tooltip="Decrease Font Size",
            Theme_Provider=lambda: self.Theme,
        )
        self.Font_Minus_Btn.pack(side=tk.RIGHT)

        Dropdown_Font_Size = int(round(10 * self.Settings.get("Ui_Scale", 100) / 100.0))

        Model_Row = tk.Frame(self.Typo_Card, bg=Card_Bg)
        Model_Row.grid(row=1, column=0, sticky="ew", padx=(0, 6), pady=(0, 8))

        self.Model_Box = Clean_Dropdown(
            Model_Row,
            self.Model_Var,
            [Label for _, Label in Model_Options],
            Theme,
            Accent,
            On_Change=lambda _: self._On_Model_Changed(),
            Font_Size=Dropdown_Font_Size,
        )
        self.Model_Box.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))

        self.Quick_Models_Btn = Flat_Button(
            Model_Row,
            "📥",
            self.Open_Model_Manager,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 10),
            Pad_X=8,
            Pad_Y=4,
            Tooltip="Download / Delete Models",
            Theme_Provider=lambda: self.Theme,
        )
        self.Quick_Models_Btn.pack(side=tk.RIGHT)

        self.Font_Picker = Font_Preview_Picker(
            self.Typo_Card,
            self.Font_Var,
            self.Fonts,
            Theme,
            Accent,
            On_Change=lambda _: self._On_Control_Changed(),
            On_Import_Font=self._On_Custom_Font_Imported,
            Font_Size=Dropdown_Font_Size,
        )
        self.Font_Picker.grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=(0, 8))

        self.Lbl_Style = tk.Label(
            self.Typo_Card,
            text="Style",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(9, "bold"),
            anchor="w",
        )
        self.Lbl_Style.grid(row=2, column=0, sticky="ew", padx=(0, 6), pady=(0, 3))

        Pos_Head = tk.Frame(self.Typo_Card, bg=Card_Bg)
        Pos_Head.grid(row=2, column=1, sticky="ew", padx=(6, 0), pady=(0, 3))

        self.Lbl_Pos = tk.Label(
            Pos_Head,
            text="Position",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(9, "bold"),
        )
        self.Lbl_Pos.pack(side=tk.LEFT)

        self.Case_Cycle_Btn = Flat_Button(
            Pos_Head,
            self.Text_Case_Short_Var.get(),
            self._Cycle_Text_Case,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=("Segoe UI", 8, "bold"),
            Pad_X=7,
            Pad_Y=1,
            Tooltip="Cycle Caption Case (Original / Title / Upper)",
            Theme_Provider=lambda: self.Theme,
        )
        self.Case_Cycle_Btn.pack(side=tk.RIGHT)

        self.Style_Box = Clean_Dropdown(
            self.Typo_Card,
            self.Style_Var,
            Style_Options,
            Theme,
            Accent,
            On_Change=lambda _: self._On_Control_Changed(),
            Font_Size=Dropdown_Font_Size,
        )
        self.Style_Box.grid(row=3, column=0, sticky="ew", padx=(0, 6))

        self.Pos_Box = Clean_Dropdown(
            self.Typo_Card,
            self.Pos_Var,
            Position_Options,
            Theme,
            Accent,
            On_Change=lambda _: self._On_Control_Changed(),
            Font_Size=Dropdown_Font_Size,
        )
        self.Pos_Box.grid(row=3, column=1, sticky="ew", padx=(6, 0))

        self.Colors_Card = tk.Frame(self.Left_Col, bg=Card_Bg, padx=14, pady=10)
        self.Colors_Card.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        Colors_Head = tk.Frame(self.Colors_Card, bg=Card_Bg)
        Colors_Head.pack(fill=tk.X, pady=(0, 5))

        self.Lbl_Colors_Header = tk.Label(
            Colors_Head,
            text="Colors",
            bg=Card_Bg,
            fg=Theme["Text_Primary"],
            font=self._Ui_Font(9, "bold"),
        )
        self.Lbl_Colors_Header.pack(side=tk.LEFT)

        self.Lbl_Color_Warn = tk.Label(
            Colors_Head,
            textvariable=self.Color_Warning_Var,
            bg=Card_Bg,
            fg="#FBBF24",
            font=self._Ui_Font(8, "bold"),
        )
        self.Lbl_Color_Warn.pack(side=tk.RIGHT)

        self.Text_Color_Picker = Color_Swatch_Picker(
            self.Colors_Card,
            "Text Color",
            self.Text_Color_Var,
            Text_Color_Presets,
            Theme,
            Accent,
            On_Change=lambda _: self._On_Control_Changed(),
        )
        self.Text_Color_Picker.pack(fill=tk.X, pady=(0, 5))

        self.Active_Color_Picker = Color_Swatch_Picker(
            self.Colors_Card,
            "Spoken Text",
            self.Active_Color_Var,
            Active_Color_Presets,
            Theme,
            Accent,
            On_Change=lambda _: self._On_Control_Changed(),
        )
        self.Active_Color_Picker.pack(fill=tk.X, pady=(0, 5))

        self.Active_Bg_Color_Picker = Color_Swatch_Picker(
            self.Colors_Card,
            "Spoken Bg",
            self.Active_Bg_Color_Var,
            Active_Bg_Presets,
            Theme,
            Accent,
            On_Change=lambda _: self._On_Control_Changed(),
        )
        self.Active_Bg_Color_Picker.pack(fill=tk.X, pady=(0, 5))

        self.Pill_Bg_Color_Picker = Color_Swatch_Picker(
            self.Colors_Card,
            "Pill Bg",
            self.Pill_Bg_Color_Var,
            Pill_Bg_Presets,
            Theme,
            Accent,
            On_Change=lambda _: self._On_Control_Changed(),
        )
        self.Pill_Bg_Color_Picker.pack(fill=tk.X)

        self.Run_Card = tk.Frame(self.Left_Col, bg=Card_Bg, padx=14, pady=10)
        self.Run_Card.grid(row=3, column=0, sticky="nsew")

        Btn_Row = tk.Frame(self.Run_Card, bg=Card_Bg)
        Btn_Row.pack(fill=tk.X, pady=(0, 8))

        self.Start_Btn = Gradient_Button(
            Btn_Row,
            "⚡",
            self.Start_Processing,
            Start_Hex=Accent["Primary"],
            End_Hex=Accent["Grad_End"],
            Hover_Start_Hex=Accent["Hover"],
            Hover_End_Hex=Accent["Hover_Grad_End"],
            Fg=Accent["Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 13),
            Width=58,
            Height=36,
            Tooltip="Generate Captions",
            Theme_Provider=lambda: self.Theme,
        )
        self.Start_Btn.pack(side=tk.LEFT, padx=(0, 8))

        self.Cancel_Btn = Flat_Button(
            Btn_Row,
            "✖",
            self.Cancel_Processing,
            Bg="#DC2626",
            Hover_Bg="#EF4444",
            Fg="#FFFFFF",
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 11),
            Pad_X=12,
            Pad_Y=6,
            Tooltip="Cancel",
            Theme_Provider=lambda: self.Theme,
        )
        self.Cancel_Btn.pack(side=tk.LEFT)
        self.Cancel_Btn.Set_Enabled(False)

        self.Open_Btn = Flat_Button(
            Btn_Row,
            "🗂",
            self.Open_Output_Folder,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
            Font=("Segoe UI Emoji", 11),
            Pad_X=12,
            Pad_Y=6,
            Tooltip="Open Output Folder",
            Theme_Provider=lambda: self.Theme,
        )
        self.Open_Btn.pack(side=tk.RIGHT)
        self.Open_Btn.Set_Enabled(False)

        self.Status_Lbl = tk.Label(
            self.Run_Card,
            textvariable=self.Status_Var,
            bg=Card_Bg,
            fg=Theme["Text_Primary"],
            anchor="w",
            font=self._Ui_Font(9, "bold"),
        )
        self.Status_Lbl.pack(fill=tk.X, pady=(0, 4))

        self.Pbar = Clean_Progress_Bar(self.Run_Card, Theme, Accent, Height=7)
        self.Pbar.pack(fill=tk.X, pady=(0, 8))

        self.Log_Text = tk.Text(
            self.Run_Card,
            bg=Theme["Log_Bg"],
            fg=Theme["Log_Fg"],
            relief=tk.FLAT,
            font=("Consolas", 9),
            wrap=tk.WORD,
            state=tk.DISABLED,
            padx=10,
            pady=8,
            bd=0,
            highlightthickness=0,
            width=1,
            height=4,
        )
        self.Log_Text.pack(fill=tk.BOTH, expand=True)

        self.Preview_Card = tk.Frame(self.Main_Shell, bg=Card_Bg, padx=14, pady=12)

        Preview_Head = tk.Frame(self.Preview_Card, bg=Card_Bg)
        Preview_Head.pack(fill=tk.X, pady=(0, 8))

        self.Lbl_Preview_Title = tk.Label(
            Preview_Head,
            text="Preview",
            bg=Card_Bg,
            fg=Theme["Text_Primary"],
            font=self._Ui_Font(11, "bold"),
        )
        self.Lbl_Preview_Title.pack(side=tk.LEFT)

        self.Size_Modes_Wrap = tk.Frame(Preview_Head, bg=Card_Bg)
        self.Size_Modes_Wrap.pack(side=tk.LEFT, padx=(12, 0))

        self.Mode_Auto_Btn = Flat_Button(
            self.Size_Modes_Wrap,
            "Auto",
            lambda: self._Set_Resolution_Mode("Auto (+Padding)"),
            Bg=Accent["Primary"],
            Hover_Bg=Accent["Hover"],
            Fg=Accent["Fg"],
            Font=self._Ui_Font(8, "bold"),
            Pad_X=9,
            Pad_Y=3,
            Tooltip="Auto Fit Captions (+Padding)",
            Theme_Provider=lambda: self.Theme,
        )
        self.Mode_Auto_Btn.pack(side=tk.LEFT, padx=(0, 3))

        self.Mode_Custom_Btn = Flat_Button(
            self.Size_Modes_Wrap,
            "W × H",
            lambda: self._Set_Resolution_Mode("Custom (W × H)"),
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=self._Ui_Font(8, "bold"),
            Pad_X=9,
            Pad_Y=3,
            Tooltip="Custom Output Width × Height",
            Theme_Provider=lambda: self.Theme,
        )
        self.Mode_Custom_Btn.pack(side=tk.LEFT, padx=(0, 3))

        self.Mode_Full_Btn = Flat_Button(
            self.Size_Modes_Wrap,
            "Full",
            lambda: self._Set_Resolution_Mode("Full Source Video"),
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=self._Ui_Font(8, "bold"),
            Pad_X=9,
            Pad_Y=3,
            Tooltip="Match Source Video Size",
            Theme_Provider=lambda: self.Theme,
        )
        self.Mode_Full_Btn.pack(side=tk.LEFT)

        self.Lbl_Res_Badge = tk.Label(
            Preview_Head,
            textvariable=self.Preview_Res_Badge_Var,
            bg=Theme["Input_Bg"],
            fg=Accent["Text_Accent"],
            font=self._Ui_Font(8, "bold"),
            padx=10,
            pady=3,
        )
        self.Lbl_Res_Badge.pack(side=tk.RIGHT)

        self.Size_Inputs_Row = tk.Frame(self.Preview_Card, bg=Card_Bg)
        self.Size_Inputs_Row.pack(fill=tk.X, pady=(0, 8))

        self.Auto_Pad_Sub = tk.Frame(self.Size_Inputs_Row, bg=Card_Bg)
        self.Lbl_Pad_Txt = tk.Label(
            self.Auto_Pad_Sub,
            text="Pad",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(8, "bold"),
        )
        self.Lbl_Pad_Txt.pack(side=tk.LEFT, padx=(0, 6))
        self.Pad_Entry = tk.Entry(
            self.Auto_Pad_Sub,
            textvariable=self.Padding_Var,
            width=5,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=("Consolas", 9, "bold"),
            justify="center",
        )
        self.Pad_Entry.pack(side=tk.LEFT, ipady=3)
        self.Pad_Entry.bind("<KeyRelease>", lambda _: self._On_Size_Inputs_Changed())
        self.Lbl_Pad_Px = tk.Label(
            self.Auto_Pad_Sub,
            text="px",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(8),
            padx=4,
        )
        self.Lbl_Pad_Px.pack(side=tk.LEFT)

        self.Custom_Wh_Sub = tk.Frame(self.Size_Inputs_Row, bg=Card_Bg)
        self.Lbl_Wh_Txt = tk.Label(
            self.Custom_Wh_Sub,
            text="Size",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(8, "bold"),
        )
        self.Lbl_Wh_Txt.pack(side=tk.LEFT, padx=(0, 6))

        self.Custom_W_Entry = tk.Entry(
            self.Custom_Wh_Sub,
            textvariable=self.Custom_W_Var,
            width=6,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=("Consolas", 9, "bold"),
            justify="center",
        )
        self.Custom_W_Entry.pack(side=tk.LEFT, ipady=3)
        self.Custom_W_Entry.bind("<KeyRelease>", lambda _: self._On_Size_Inputs_Changed())

        self.Lbl_Wh_X = tk.Label(
            self.Custom_Wh_Sub,
            text="×",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(9, "bold"),
            padx=4,
        )
        self.Lbl_Wh_X.pack(side=tk.LEFT)

        self.Custom_H_Entry = tk.Entry(
            self.Custom_Wh_Sub,
            textvariable=self.Custom_H_Var,
            width=6,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=("Consolas", 9, "bold"),
            justify="center",
        )
        self.Custom_H_Entry.pack(side=tk.LEFT, ipady=3, padx=(0, 8))
        self.Custom_H_Entry.bind("<KeyRelease>", lambda _: self._On_Size_Inputs_Changed())

        self.Preset_Wh_Btns = []
        for P_Label, Pw, Ph in Custom_Size_Presets:
            P_Btn = Flat_Button(
                self.Custom_Wh_Sub,
                P_Label,
                lambda W=Pw, H=Ph: self._Apply_Custom_Size_Preset(W, H),
                Bg=Theme["Btn_Secondary_Bg"],
                Hover_Bg=Theme["Btn_Secondary_Hover"],
                Fg=Theme["Btn_Secondary_Fg"],
                Font=("Consolas", 8),
                Pad_X=6,
                Pad_Y=2,
            )
            P_Btn.pack(side=tk.LEFT, padx=(0, 3))
            self.Preset_Wh_Btns.append(P_Btn)

        self.Preview_Controls_Bar = tk.Frame(self.Preview_Card, bg=Card_Bg)
        self.Preview_Controls_Bar.pack(fill=tk.X, pady=(0, 8))
        Preview_Controls = self.Preview_Controls_Bar

        self.Lbl_Pv_Bg = tk.Label(
            Preview_Controls,
            text="Bg",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(8, "bold"),
        )
        self.Lbl_Pv_Bg.pack(side=tk.LEFT, padx=(0, 6))

        self.Bg_Black_Btn = Flat_Button(
            Preview_Controls,
            "Black",
            lambda: self._Set_Preview_Bg("Black"),
            Bg=Accent["Primary"],
            Hover_Bg=Accent["Hover"],
            Fg=Accent["Fg"],
            Font=self._Ui_Font(8, "bold"),
            Pad_X=10,
            Pad_Y=4,
        )
        self.Bg_Black_Btn.pack(side=tk.LEFT, padx=(0, 4))

        self.Bg_Custom_Btn = Flat_Button(
            Preview_Controls,
            "Custom",
            lambda: self._Set_Preview_Bg("Custom Color"),
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=self._Ui_Font(8, "bold"),
            Pad_X=10,
            Pad_Y=4,
        )
        self.Bg_Custom_Btn.pack(side=tk.LEFT, padx=(0, 6))

        self.Pv_Custom_Swatch = tk.Frame(
            Preview_Controls,
            width=18,
            height=18,
            bg=Normalize_Hex(self.Preview_Bg_Custom_Var.get()),
            cursor="hand2",
        )
        self.Pv_Custom_Swatch.pack(side=tk.LEFT, padx=(0, 4))
        self.Pv_Custom_Swatch.pack_propagate(False)
        self.Pv_Custom_Swatch.bind("<Button-1>", self._Open_Preview_Custom_Color_Picker)

        self.Pv_Custom_Hex_Entry = tk.Entry(
            Preview_Controls,
            textvariable=self.Preview_Bg_Custom_Var,
            width=8,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=("Consolas", 8, "bold"),
            justify="center",
        )
        self.Pv_Custom_Hex_Entry.pack(side=tk.LEFT, ipady=2, padx=(0, 5))
        self.Pv_Custom_Hex_Entry.bind("<KeyRelease>", self._On_Pv_Custom_Hex_Typed)
        self.Pv_Custom_Hex_Entry.bind("<Return>", self._On_Pv_Custom_Hex_Commit)

        for _, Preset_Hex in Preview_Bg_Custom_Presets:
            Chip = tk.Frame(Preview_Controls, width=14, height=14, bg=Preset_Hex, cursor="hand2")
            Chip.pack(side=tk.LEFT, padx=2)
            Chip.pack_propagate(False)
            Chip.bind("<Button-1>", lambda _, H=Preset_Hex: self._Set_Preview_Custom_Color(H))

        self.Play_Preview_Btn = Flat_Button(
            Preview_Controls,
            "⏸",
            self._Toggle_Preview_Animation,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=("Segoe UI Emoji", 10),
            Pad_X=9,
            Pad_Y=3,
            Tooltip="Pause / Play Word Highlight",
            Theme_Provider=lambda: self.Theme,
        )
        self.Play_Preview_Btn.pack(side=tk.RIGHT)

        self.Next_Word_Btn = Flat_Button(
            Preview_Controls,
            "›",
            lambda: self._Step_Preview_Word(1),
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=("Segoe UI", 11, "bold"),
            Pad_X=8,
            Pad_Y=2,
            Tooltip="Next Word",
            Theme_Provider=lambda: self.Theme,
        )
        self.Next_Word_Btn.pack(side=tk.RIGHT, padx=(2, 4))

        self.Prev_Word_Btn = Flat_Button(
            Preview_Controls,
            "‹",
            lambda: self._Step_Preview_Word(-1),
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=("Segoe UI", 11, "bold"),
            Pad_X=8,
            Pad_Y=2,
            Tooltip="Previous Word",
            Theme_Provider=lambda: self.Theme,
        )
        self.Prev_Word_Btn.pack(side=tk.RIGHT)

        Sample_Row = tk.Frame(self.Preview_Card, bg=Card_Bg)
        Sample_Row.pack(fill=tk.X, pady=(0, 8))

        self.Lbl_Sample_Txt = tk.Label(
            Sample_Row,
            text="Sample",
            bg=Card_Bg,
            fg=Theme["Text_Muted"],
            font=self._Ui_Font(9, "bold"),
        )
        self.Lbl_Sample_Txt.pack(side=tk.LEFT, padx=(0, 8))

        self.Sample_Entry = tk.Entry(
            Sample_Row,
            textvariable=self.Preview_Text_Var,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=self._Ui_Font(9),
        )
        self.Sample_Entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=5)
        self.Preview_Text_Var.trace_add("write", lambda *_: self._Schedule_Sample_Preview_Refresh())

        self.Preview_Stage_Frame = tk.Frame(
            self.Preview_Card,
            bg="#000000",
            bd=0,
            highlightthickness=0,
        )
        self.Preview_Stage_Frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        self.Preview_Stage_Frame.pack_propagate(False)

        self.Preview_Stage_Lbl = tk.Label(
            self.Preview_Stage_Frame,
            bg="#000000",
            bd=0,
            highlightthickness=0,
        )
        self.Preview_Stage_Lbl.pack(fill=tk.BOTH, expand=True)
        self.Preview_Stage_Frame.bind("<Configure>", self._On_Preview_Stage_Configure)

        self.Summary_Box = tk.Frame(
            self.Preview_Card,
            bg=Theme["Input_Bg"],
            padx=12,
            pady=7,
            bd=0,
            highlightthickness=0,
        )
        self.Summary_Box.pack(fill=tk.X)

        self.Summary_Lbl = tk.Label(
            self.Summary_Box,
            textvariable=self.Preview_Summary_Var,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Secondary"],
            font=self._Ui_Font(8),
            justify=tk.LEFT,
            anchor="w",
        )
        self.Summary_Lbl.pack(fill=tk.X)

        self._Update_Resolution_Mode_Ui()
        self._Update_Preview_Mode_Buttons()
        self._Apply_Card_Glass_State()
        self.Root.update_idletasks()
        self._Apply_Responsive_Layout(self.Root.winfo_width() or self.Root.winfo_screenwidth())
        self.Root.bind("<Configure>", self._On_Window_Configure)

    def _Restore_Last_Window_Geometry(self):
        Sw = self.Root.winfo_screenwidth()
        Sh = self.Root.winfo_screenheight()

        if self.Settings.get("Last_Window_Zoomed", False):
            try:
                self.Root.state("zoomed")
                return
            except Exception:
                pass

        Saved_Geom = self.Settings.get("Last_Window_Geometry", "")
        if Saved_Geom and "x" in Saved_Geom:
            try:
                Size_Part = Saved_Geom.split("+", 1)[0]
                Gw, Gh = [int(X) for X in Size_Part.split("x")]
                if 640 <= Gw <= Sw + 40 and 560 <= Gh <= Sh + 40:
                    self.Root.geometry(Saved_Geom)
                    return
            except Exception:
                pass

        if Sw < 1020:
            Win_W = max(680, Sw - 24)
            Win_H = min(1080, max(720, int(Sh * 0.84)))
        else:
            Win_W = min(1320, max(1040, int(Sw * 0.84)))
            Win_H = min(840, max(690, int(Sh * 0.84)))
        Pos_X = max(8, (Sw - Win_W) // 2)
        Pos_Y = max(8, (Sh - Win_H) // 2)
        self.Root.geometry(f"{Win_W}x{Win_H}+{Pos_X}+{Pos_Y}")

    def _On_Window_Configure(self, Event):
        if Event.widget is not self.Root:
            return
        self._Apply_Responsive_Layout(Event.width)
        if self._Geom_Save_After_Id:
            self.Root.after_cancel(self._Geom_Save_After_Id)
        self._Geom_Save_After_Id = self.Root.after(350, self._Save_Window_Geometry_State)

    def _Save_Window_Geometry_State(self):
        self._Geom_Save_After_Id = None
        if self._Closing:
            return
        try:
            Is_Zoomed = self.Root.state() == "zoomed"
            self.Settings["Last_Window_Zoomed"] = Is_Zoomed
            if not Is_Zoomed and self.Root.winfo_width() >= 640:
                self.Settings["Last_Window_Geometry"] = self.Root.geometry()
            Save_Settings(self.Settings)
        except Exception:
            pass

    def _Apply_Responsive_Layout(self, Width):
        Target_Mode = "Two_Col" if int(Width) >= 1020 else "One_Col"
        if self._Layout_Mode == Target_Mode:
            return
        self._Layout_Mode = Target_Mode

        if Target_Mode == "Two_Col":
            self.Main_Shell.columnconfigure(0, weight=54, uniform="MainCols")
            self.Main_Shell.columnconfigure(1, weight=46, uniform="MainCols")
            self.Main_Shell.rowconfigure(1, weight=1)
            self.Main_Shell.rowconfigure(2, weight=0)
            self.Header_Bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
            self.Left_Col.grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=0)
            self.Preview_Card.grid(row=1, column=1, sticky="nsew", padx=(8, 0), pady=0)
            self.Preview_Stage_Frame.configure(height=240)
        else:
            self.Main_Shell.columnconfigure(0, weight=1, uniform="")
            self.Main_Shell.columnconfigure(1, weight=0, uniform="")
            self.Main_Shell.rowconfigure(1, weight=3)
            self.Main_Shell.rowconfigure(2, weight=5)
            self.Header_Bar.grid(row=0, column=0, columnspan=1, sticky="ew", pady=(0, 6))
            self.Preview_Card.grid(row=1, column=0, sticky="nsew", padx=0, pady=(0, 8))
            self.Left_Col.grid(row=2, column=0, sticky="nsew", padx=0, pady=0)
            self.Preview_Stage_Frame.configure(height=220)

    def _Apply_Card_Glass_State(self):
        Is_Glass = bool(self.Settings.get("Glassy_Look", False))
        Thick = 1 if Is_Glass else 0
        Border_Hex = self.Theme["Input_Border"]
        for Card in (self.Video_Card, self.Typo_Card, self.Colors_Card, self.Run_Card, self.Preview_Card):
            Card.configure(highlightthickness=Thick, highlightbackground=Border_Hex)

    def _On_Preview_Stage_Configure(self, Event):
        if Event.width >= 160 and Event.height >= 100:
            if abs(Event.width - self._Preview_Viewport_W) > 4 or abs(Event.height - self._Preview_Viewport_H) > 4:
                self._Preview_Viewport_W = Event.width
                self._Preview_Viewport_H = Event.height
                self._Refresh_Caption_Preview()

    def _Selected_Model_Key(self):
        Selected_Label = self.Model_Var.get()
        return next((Key for Key, Label in Model_Options if Label == Selected_Label), "small")

    def _Selected_Font_Record(self):
        Selected_Label = self.Font_Var.get()
        return next(
            ((F[1], F[2], F[0]) for F in self.Fonts if F[0] == Selected_Label),
            (self.Fonts[0][1], self.Fonts[0][2], self.Fonts[0][0]),
        )

    def _Sync_Settings_From_Ui(self):
        self.Settings["Model_Name"] = self._Selected_Model_Key()
        self.Settings["Font_Label"] = self.Font_Var.get()
        self.Settings["Style_Name"] = self.Style_Var.get()
        self.Settings["Position_Name"] = self.Pos_Var.get()
        self.Settings["Output_Folder"] = self.Output_Folder_Var.get().strip()
        self.Settings["Resolution_Mode"] = self.Res_Mode_Var.get()
        self.Settings["Padding_Px"] = Clamp_Int(self.Padding_Var.get(), 0, 100, self.Settings.get("Padding_Px", 20))
        self.Settings["Custom_Output_W"] = Snap_Even_Int(self.Custom_W_Var.get(), 128, 3840, self.Settings.get("Custom_Output_W", 1080))
        self.Settings["Custom_Output_H"] = Snap_Even_Int(self.Custom_H_Var.get(), 64, 2160, self.Settings.get("Custom_Output_H", 320))
        self.Settings["Text_Color"] = Normalize_Hex(self.Text_Color_Var.get(), "#FFFFFF")
        self.Settings["Active_Color"] = Normalize_Hex(self.Active_Color_Var.get(), "#FFFFFF")
        self.Settings["Active_Bg_Color"] = Normalize_Hex(self.Active_Bg_Color_Var.get(), "#2563EB")
        self.Settings["Pill_Bg_Color"] = Normalize_Hex(self.Pill_Bg_Color_Var.get(), "#101218")
        self.Settings["Preview_Sample_Text"] = self.Preview_Text_Var.get()
        self.Settings["Preview_Bg_Mode"] = self.Preview_Bg_Var.get()
        self.Settings["Preview_Bg_Custom_Color"] = Normalize_Hex(self.Preview_Bg_Custom_Var.get(), "#1E293B")

    def _On_Model_Changed(self):
        self._Update_Cache_Badge_Async()
        self._On_Control_Changed()

    def _On_Control_Changed(self):
        self._Sync_Settings_From_Ui()
        Save_Settings(self.Settings)
        self._Refresh_Caption_Preview()

    def _On_Output_Folder_Typed(self):
        self.Settings["Output_Folder"] = self.Output_Folder_Var.get().strip()
        Save_Settings(self.Settings)

    def _Bump_Font_Scale(self, Delta):
        Cur = Clamp_Int(self.Settings.get("Font_Size_Scale", 100) + Delta, 60, 160, 100)
        self.Settings["Font_Size_Scale"] = Cur
        self.Font_Scale_Var.set(f"{Cur}%")
        Save_Settings(self.Settings)
        self._Refresh_Caption_Preview()

    def _Cycle_Text_Case(self):
        Cur = self.Settings.get("Text_Case", "As Spoken (Original)")
        Idx = Text_Case_Options.index(Cur) if Cur in Text_Case_Options else 0
        Next_Case = Text_Case_Options[(Idx + 1) % len(Text_Case_Options)]
        self.Settings["Text_Case"] = Next_Case
        Short = self._Case_Short_Label(Next_Case)
        self.Text_Case_Short_Var.set(Short)
        self.Case_Cycle_Btn.Update_Appearance(Text=Short, Tooltip=f"Text Case: {Next_Case}")
        Save_Settings(self.Settings)
        self._Refresh_Caption_Preview()

    def _Set_Resolution_Mode(self, Mode_Name):
        self.Res_Mode_Var.set(Mode_Name)
        self._Update_Resolution_Mode_Ui()
        self._On_Control_Changed()

    def _Update_Resolution_Mode_Ui(self):
        Theme = self.Theme
        Accent = self.Accent
        Mode = self.Res_Mode_Var.get()

        Buttons = [
            ("Auto (+Padding)", self.Mode_Auto_Btn),
            ("Custom (W × H)", self.Mode_Custom_Btn),
            ("Full Source Video", self.Mode_Full_Btn),
        ]
        for Name, Btn in Buttons:
            if Mode == Name:
                Btn.Update_Appearance(Bg=Accent["Primary"], Hover_Bg=Accent["Hover"], Fg=Accent["Fg"])
            else:
                Btn.Update_Appearance(Bg=Theme["Btn_Secondary_Bg"], Hover_Bg=Theme["Btn_Secondary_Hover"], Fg=Theme["Btn_Secondary_Fg"])

        self.Auto_Pad_Sub.pack_forget()
        self.Custom_Wh_Sub.pack_forget()
        if Mode == "Auto (+Padding)":
            self.Size_Inputs_Row.pack(fill=tk.X, pady=(0, 8), before=self.Preview_Controls_Bar)
            self.Auto_Pad_Sub.pack(side=tk.LEFT)
        elif Mode == "Custom (W × H)":
            self.Size_Inputs_Row.pack(fill=tk.X, pady=(0, 8), before=self.Preview_Controls_Bar)
            self.Custom_Wh_Sub.pack(side=tk.LEFT)
        else:
            self.Size_Inputs_Row.pack_forget()

    def _Apply_Custom_Size_Preset(self, W, H):
        self.Custom_W_Var.set(str(W))
        self.Custom_H_Var.set(str(H))
        self.Res_Mode_Var.set("Custom (W × H)")
        self._Update_Resolution_Mode_Ui()
        self._On_Control_Changed()

    def _On_Size_Inputs_Changed(self):
        self._Sync_Settings_From_Ui()
        Save_Settings(self.Settings)
        self._Refresh_Caption_Preview()

    def _Schedule_Sample_Preview_Refresh(self):
        if self._Sample_After_Id:
            self.Root.after_cancel(self._Sample_After_Id)
        self._Sample_After_Id = self.Root.after(40, self._Do_Sample_Refresh)

    def _Do_Sample_Refresh(self):
        self._Sample_After_Id = None
        self.Settings["Preview_Sample_Text"] = self.Preview_Text_Var.get()
        self._Refresh_Caption_Preview()

    def _On_Custom_Font_Imported(self, Font_Path):
        self.Settings["Custom_Font_Path"] = Font_Path
        self.Fonts = Get_Available_Fonts(Font_Path)
        self.Font_Picker.Update_Fonts_List(self.Fonts)
        Target_Stem = Path(Font_Path).stem.replace("_", " ").replace("-", " ").title()
        Match = next((F[0] for F in self.Fonts if Target_Stem in F[0]), self.Fonts[0][0])
        self.Font_Var.set(Match)
        self.Font_Picker.Refresh_Inline_Preview()
        self._On_Control_Changed()

    def _Set_Preview_Bg(self, Mode_Name):
        self.Preview_Bg_Var.set(Mode_Name)
        self._Update_Preview_Mode_Buttons()
        self._On_Control_Changed()

    def _Set_Preview_Custom_Color(self, Hex_Code):
        Clean = Normalize_Hex(Hex_Code, "#1E293B")
        self.Preview_Bg_Custom_Var.set(Clean)
        self.Pv_Custom_Swatch.configure(bg=Clean)
        self.Preview_Bg_Var.set("Custom Color")
        self._Update_Preview_Mode_Buttons()
        self._On_Control_Changed()

    def _On_Pv_Custom_Hex_Typed(self, _):
        Raw = self.Preview_Bg_Custom_Var.get().strip().lstrip("#")
        if len(Raw) == 6 and all(C in "0123456789abcdefABCDEF" for C in Raw):
            Clean = "#" + Raw.upper()
            self.Pv_Custom_Swatch.configure(bg=Clean)
            self.Preview_Bg_Var.set("Custom Color")
            self._Update_Preview_Mode_Buttons()
            self._On_Control_Changed()

    def _On_Pv_Custom_Hex_Commit(self, _):
        self._Set_Preview_Custom_Color(self.Preview_Bg_Custom_Var.get())

    def _Open_Preview_Custom_Color_Picker(self, _=None):
        In_App_Color_Picker(
            self.Root,
            "Preview Background",
            self.Preview_Bg_Custom_Var.get(),
            self.Theme,
            self.Accent,
            self._Set_Preview_Custom_Color,
        )

    def _Update_Preview_Mode_Buttons(self):
        Theme = self.Theme
        Accent = self.Accent
        Is_Black = self.Preview_Bg_Var.get() == "Black"

        if Is_Black:
            self.Bg_Black_Btn.Update_Appearance(Bg=Accent["Primary"], Hover_Bg=Accent["Hover"], Fg=Accent["Fg"])
            self.Bg_Custom_Btn.Update_Appearance(Bg=Theme["Btn_Secondary_Bg"], Hover_Bg=Theme["Btn_Secondary_Hover"], Fg=Theme["Btn_Secondary_Fg"])
        else:
            self.Bg_Black_Btn.Update_Appearance(Bg=Theme["Btn_Secondary_Bg"], Hover_Bg=Theme["Btn_Secondary_Hover"], Fg=Theme["Btn_Secondary_Fg"])
            self.Bg_Custom_Btn.Update_Appearance(Bg=Accent["Primary"], Hover_Bg=Accent["Hover"], Fg=Accent["Fg"])

    def _Step_Preview_Word(self, Delta):
        self.Preview_Active_Word_Idx = max(0, self.Preview_Active_Word_Idx + Delta)
        self._Refresh_Caption_Preview()

    def _Toggle_Preview_Animation(self):
        self.Preview_Playing = not self.Preview_Playing
        self.Play_Preview_Btn.Update_Appearance(
            Text="⏸" if self.Preview_Playing else "▶",
            Tooltip="Pause Word Highlight" if self.Preview_Playing else "Play Word Highlight",
        )

    def _Tick_Preview_Animation(self):
        if self._Closing:
            return
        if self.Preview_Playing and self.Style_Var.get() not in ("Clean Pill (No Word Highlight)", "Bold Outline (No Box)"):
            self.Preview_Active_Word_Idx += 1
            self._Refresh_Caption_Preview()
        self._Tick_After_Id = self.Root.after(680, self._Tick_Preview_Animation)

    def _Check_Chroma_Key_Safety(self):
        Screen_Hex = self.Settings.get("Screen_Bg_Color", "#00FF00")
        Warnings = []
        if Is_Color_Close_To_Screen(self.Text_Color_Var.get(), Screen_Hex):
            Warnings.append("Text")
        if Is_Color_Close_To_Screen(self.Active_Color_Var.get(), Screen_Hex):
            Warnings.append("Spoken")
        if "Spoken Word" in self.Style_Var.get() or "Dual Pill" in self.Style_Var.get():
            if Is_Color_Close_To_Screen(self.Active_Bg_Color_Var.get(), Screen_Hex):
                Warnings.append("Spoken Bg")
        if self.Style_Var.get() in ("Dual Pill (Outer + Spoken Word BG)", "Modern Pill (Word Highlight)", "Clean Pill (No Word Highlight)"):
            if Is_Color_Close_To_Screen(self.Pill_Bg_Color_Var.get(), Screen_Hex):
                Warnings.append("Pill Bg")

        if Warnings:
            self.Color_Warning_Var.set(f"Near Green Screen: {', '.join(Warnings)}")
        else:
            self.Color_Warning_Var.set("")

    def _Refresh_Caption_Preview(self):
        self._Sync_Settings_From_Ui()
        self._Check_Chroma_Key_Safety()
        Font_Path, Font_Var, Font_Label = self._Selected_Font_Record()

        Preview_Data = Build_Preview_Data(
            self.Preview_Text_Var.get(),
            self.Source_W,
            self.Source_H,
            Font_Path,
            Font_Var,
            self.Settings,
            Active_Word_Index=self.Preview_Active_Word_Idx,
        )
        Stage_Pil = Render_Preview_Stage_Image(
            Preview_Data,
            self._Preview_Viewport_W,
            self._Preview_Viewport_H,
            self.Settings,
        )
        Stage_Hex = "#000000" if self.Preview_Bg_Var.get() == "Black" else Normalize_Hex(self.Preview_Bg_Custom_Var.get(), "#1E293B")
        self.Preview_Stage_Frame.configure(bg=Stage_Hex)
        self.Preview_Stage_Lbl.configure(bg=Stage_Hex)

        New_Photo = ImageTk.PhotoImage(Stage_Pil)
        Old_Photo = self.Preview_Photo
        self.Preview_Photo = New_Photo
        self.Preview_Stage_Lbl.configure(image=New_Photo)
        del Old_Photo

        if Preview_Data:
            Est_W = Preview_Data["Est_Out_W"]
            Est_H = Preview_Data["Est_Out_H"]
            Patch_W = Preview_Data["Patch_W"]
            Patch_H = Preview_Data["Patch_H"]
            Padding_Px = self.Settings.get("Padding_Px", 20)
            Res_Mode = self.Settings.get("Resolution_Mode", "Auto (+Padding)")

            Source_Px = max(1, self.Source_W * self.Source_H)
            Saved_Pct = max(0.0, (1.0 - ((Est_W * Est_H) / Source_Px)) * 100.0)

            if Res_Mode == "Auto (+Padding)":
                self.Preview_Res_Badge_Var.set(f"{Est_W}×{Est_H} Px (+{Padding_Px}px • {Saved_Pct:.0f}% Smaller)")
            elif Res_Mode == "Custom (W × H)":
                self.Preview_Res_Badge_Var.set(f"{Est_W}×{Est_H} Px (Custom)")
            else:
                self.Preview_Res_Badge_Var.set(f"{Est_W}×{Est_H} Px (Full)")

            Summary_Lines = [
                f"{Font_Label} ({Preview_Data['Font_Size']}px)  •  {self.Style_Var.get()}",
                f"Caption: {Patch_W}×{Patch_H}  •  Export: {Est_W}×{Est_H}  •  {self.Pos_Var.get()}",
            ]
            self.Preview_Summary_Var.set("\n".join(Summary_Lines))

    def _Update_Cache_Badge_Async(self):
        Model_Key = self._Selected_Model_Key()

        def _Check():
            Cached = Is_Model_Cached(Model_Key)
            if self._Closing:
                return

            def _Apply():
                if self._Closing or self._Selected_Model_Key() != Model_Key:
                    return
                if Cached:
                    self.Cache_Badge_Var.set("Cached")
                    self.Cache_Lbl.configure(fg="#34D399")
                else:
                    self.Cache_Badge_Var.set("Not Downloaded")
                    self.Cache_Lbl.configure(fg="#FBBF24")

            try:
                self.Root.after(0, _Apply)
            except (tk.TclError, RuntimeError):
                pass

        threading.Thread(target=_Check, daemon=True).start()

    def Open_Model_Manager(self):
        if self._Running_Job:
            messagebox.showinfo("Busy", "Please Wait Until Video Processing Finishes.", parent=self.Root)
            return
        Model_Manager_Dialog(self.Root, self.Settings, On_Changed=self._Update_Cache_Badge_Async)

    def Open_Settings_Dialog(self):
        if self._Running_Job:
            messagebox.showinfo("Busy", "Please Wait Until Video Processing Finishes.", parent=self.Root)
            return
        self._Sync_Settings_From_Ui()
        Settings_Dialog(
            self.Root,
            self.Settings,
            self._Apply_New_Settings,
            On_Reset_All=self._Reset_All_To_Default,
        )

    def _Reset_All_To_Default(self):
        Clean = Reset_Settings()
        self._Apply_New_Settings(Clean, Sync_All_Main_Vars=True, Reset_Window_Geometry=True)

    def _Apply_New_Settings(self, New_Settings, Sync_All_Main_Vars=False, Reset_Window_Geometry=False):
        self.Settings = Save_Settings(New_Settings)

        if Sync_All_Main_Vars:
            Default_Model_Label = next(
                (Label for Key, Label in Model_Options if Key == self.Settings.get("Model_Name", "small")),
                Model_Options[2][1],
            )
            self.Model_Var.set(Default_Model_Label)
            self.Font_Var.set(self.Settings.get("Font_Label", self.Fonts[0][0]))
            self.Font_Picker.Refresh_Inline_Preview()
            self.Style_Var.set(self.Settings.get("Style_Name", Style_Options[0]))
            self.Pos_Var.set(self.Settings.get("Position_Name", Position_Options[0]))
            self.Output_Folder_Var.set(self.Settings.get("Output_Folder", ""))
            self.Text_Color_Var.set(self.Settings.get("Text_Color", "#FFFFFF"))
            self.Active_Color_Var.set(self.Settings.get("Active_Color", "#FFFFFF"))
            self.Active_Bg_Color_Var.set(self.Settings.get("Active_Bg_Color", "#2563EB"))
            self.Pill_Bg_Color_Var.set(self.Settings.get("Pill_Bg_Color", "#101218"))
            self.Preview_Text_Var.set(self.Settings.get("Preview_Sample_Text", "Your Captions Look Like This Right Here"))
            self.Preview_Bg_Var.set(self.Settings.get("Preview_Bg_Mode", "Black"))
            self.Preview_Bg_Custom_Var.set(self.Settings.get("Preview_Bg_Custom_Color", "#1E293B"))
            self.Pv_Custom_Swatch.configure(bg=self.Preview_Bg_Custom_Var.get())

        self.Res_Mode_Var.set(self.Settings.get("Resolution_Mode", "Auto (+Padding)"))
        self.Padding_Var.set(str(self.Settings.get("Padding_Px", 20)))
        self.Custom_W_Var.set(str(self.Settings.get("Custom_Output_W", 1080)))
        self.Custom_H_Var.set(str(self.Settings.get("Custom_Output_H", 320)))
        self.Font_Scale_Var.set(f"{self.Settings.get('Font_Size_Scale', 100)}%")
        Short_Case = self._Case_Short_Label(self.Settings.get("Text_Case", "As Spoken (Original)"))
        self.Text_Case_Short_Var.set(Short_Case)

        if Reset_Window_Geometry:
            try:
                self.Root.state("normal")
            except Exception:
                pass
            self._Restore_Last_Window_Geometry()

        self.Theme = Theme_Palettes.get(self.Settings["Theme_Name"], Theme_Palettes["Light Dark"])
        self.Accent = Build_Dynamic_Accent(self.Settings, self.Theme)

        Apply_Window_Style(
            self.Root,
            self.Settings.get("Glassy_Look", False),
            self.Settings.get("Window_Opacity", 100),
            self.Theme.get("Is_Light", False),
        )
        self._Retheme_All_Widgets()
        self._Apply_Card_Glass_State()
        self._Update_Resolution_Mode_Ui()
        self._Update_Cache_Badge_Async()
        self._Refresh_Caption_Preview()

    def _Retheme_All_Widgets(self):
        Theme = self.Theme
        Accent = self.Accent
        Card_Bg = Theme["Card_Bg_Hex"]
        Dropdown_Font_Size = int(round(10 * self.Settings.get("Ui_Scale", 100) / 100.0))

        self.Root.configure(bg=Theme["Bg_Hex"])
        self.Top_Gradient.Update_Colors(Accent["Primary"], Accent["Grad_End"])
        self.Main_Shell.configure(bg=Theme["Bg_Hex"])
        self.Header_Bar.configure(bg=Theme["Bg_Hex"])
        self.Left_Col.configure(bg=Theme["Bg_Hex"])

        for Child in self.Header_Bar.winfo_children():
            Child.configure(bg=Theme["Bg_Hex"])
        self.Lbl_Header_Meta.configure(bg=Theme["Bg_Hex"], fg=Theme["Text_Muted"], font=self._Ui_Font(9, "bold"))

        for Btn in (self.Settings_Btn, self.Models_Btn):
            Btn.Update_Appearance(
                Bg=Theme["Btn_Secondary_Bg"],
                Hover_Bg=Theme["Btn_Secondary_Hover"],
                Fg=Theme["Btn_Secondary_Fg"],
                Disabled_Bg=Theme["Btn_Disabled_Bg"],
                Disabled_Fg=Theme["Btn_Disabled_Fg"],
            )

        for Card in (self.Video_Card, self.Typo_Card, self.Colors_Card, self.Run_Card, self.Preview_Card):
            Card.configure(bg=Card_Bg)
            for Child in Card.winfo_children():
                if isinstance(Child, tk.Frame) and Child not in (self.Preview_Stage_Frame, self.Summary_Box):
                    Child.configure(bg=Card_Bg)

        for Sub_Frame in (self.Auto_Pad_Sub, self.Custom_Wh_Sub, self.Size_Modes_Wrap, self.Size_Inputs_Row, self.Preview_Controls_Bar):
            Sub_Frame.configure(bg=Card_Bg)

        for Lbl in (
            self.Lbl_Video_Row,
            self.Lbl_Output_Row,
            self.Lbl_Whisper,
            self.Lbl_Font,
            self.Lbl_Style,
            self.Lbl_Pos,
            self.Lbl_Sample_Txt,
            self.Lbl_Pv_Bg,
            self.Lbl_Pad_Txt,
            self.Lbl_Pad_Px,
            self.Lbl_Wh_Txt,
            self.Lbl_Wh_X,
        ):
            Lbl.configure(bg=Card_Bg, fg=Theme["Text_Muted"], font=self._Ui_Font(9, "bold"))

        self.Lbl_Pv_Bg.configure(font=self._Ui_Font(8, "bold"))
        self.Lbl_Font_Scale.configure(bg=Card_Bg, fg=Theme["Text_Secondary"])
        self.Cache_Lbl.configure(bg=Card_Bg, font=self._Ui_Font(8, "bold"))
        self.Lbl_Colors_Header.configure(bg=Card_Bg, fg=Theme["Text_Primary"], font=self._Ui_Font(9, "bold"))
        self.Lbl_Color_Warn.configure(bg=Card_Bg, font=self._Ui_Font(8, "bold"))
        self.Status_Lbl.configure(bg=Card_Bg, fg=Theme["Text_Primary"], font=self._Ui_Font(9, "bold"))
        self.Lbl_Preview_Title.configure(bg=Card_Bg, fg=Theme["Text_Primary"], font=self._Ui_Font(11, "bold"))
        self.Lbl_Res_Badge.configure(
            bg=Theme["Input_Bg"],
            fg=Accent["Text_Accent"],
            font=self._Ui_Font(8, "bold"),
        )

        for Entry_W in (
            self.Path_Entry,
            self.Out_Entry,
            self.Sample_Entry,
            self.Pv_Custom_Hex_Entry,
            self.Pad_Entry,
            self.Custom_W_Entry,
            self.Custom_H_Entry,
        ):
            Entry_W.configure(
                bg=Theme["Input_Bg"],
                fg=Theme["Text_Primary"],
                insertbackground=Accent["Primary"],
            )

        self.Browse_Btn.Update_Appearance(
            Bg=Accent["Primary"],
            Hover_Bg=Accent["Hover"],
            Fg=Accent["Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
        )
        self.Start_Btn.Update_Appearance(
            Start_Hex=Accent["Primary"],
            End_Hex=Accent["Grad_End"],
            Hover_Start_Hex=Accent["Hover"],
            Hover_End_Hex=Accent["Hover_Grad_End"],
            Fg=Accent["Fg"],
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
        )
        self.Cancel_Btn.Update_Appearance(
            Disabled_Bg=Theme["Btn_Disabled_Bg"],
            Disabled_Fg=Theme["Btn_Disabled_Fg"],
        )
        for Sec_Btn in (
            self.Out_Browse_Btn,
            self.Out_Reset_Btn,
            self.Quick_Models_Btn,
            self.Font_Minus_Btn,
            self.Font_Plus_Btn,
            self.Case_Cycle_Btn,
            self.Open_Btn,
            self.Play_Preview_Btn,
            self.Prev_Word_Btn,
            self.Next_Word_Btn,
            *self.Preset_Wh_Btns,
        ):
            Sec_Btn.Update_Appearance(
                Bg=Theme["Btn_Secondary_Bg"],
                Hover_Bg=Theme["Btn_Secondary_Hover"],
                Fg=Theme["Btn_Secondary_Fg"],
                Disabled_Bg=Theme["Btn_Disabled_Bg"],
                Disabled_Fg=Theme["Btn_Disabled_Fg"],
            )
        self.Case_Cycle_Btn.Update_Appearance(Text=self.Text_Case_Short_Var.get())

        self.Model_Box.Update_Theme(Theme, Accent, Dropdown_Font_Size)
        self.Font_Picker.Update_Theme(Theme, Accent, Dropdown_Font_Size)
        self.Style_Box.Update_Theme(Theme, Accent, Dropdown_Font_Size)
        self.Pos_Box.Update_Theme(Theme, Accent, Dropdown_Font_Size)

        self.Text_Color_Picker.Update_Theme(Theme, Accent)
        self.Active_Color_Picker.Update_Theme(Theme, Accent)
        self.Active_Bg_Color_Picker.Update_Theme(Theme, Accent)
        self.Pill_Bg_Color_Picker.Update_Theme(Theme, Accent)

        self.Pbar.Update_Theme(Theme, Accent)
        self.Log_Text.configure(bg=Theme["Log_Bg"], fg=Theme["Log_Fg"])
        self.Summary_Box.configure(bg=Theme["Input_Bg"])
        self.Summary_Lbl.configure(bg=Theme["Input_Bg"], fg=Theme["Text_Secondary"], font=self._Ui_Font(8))
        self._Update_Preview_Mode_Buttons()

    def Browse_Video(self):
        Current = self.Video_Var.get().strip()
        Initial_Dir = (
            str(Path(Current).parent)
            if Current and Path(Current).parent.exists()
            else str(Path(__file__).resolve().parent.parent)
        )
        Selected = filedialog.askopenfilename(
            parent=self.Root,
            title="Select Video",
            initialdir=Initial_Dir,
            filetypes=[
                ("Video Files", "*.mp4 *.mov *.mkv *.avi *.webm *.m4v"),
                ("All Files", "*.*"),
            ],
        )
        if Selected:
            Resolved = str(Path(Selected).resolve())
            self.Video_Var.set(Resolved)
            if not self.Output_Folder_Var.get().strip():
                self.Status_Var.set("Ready")
            self._Inspect_Selected_Video_Async(Resolved)

    def Browse_Output_Folder(self):
        Current = self.Output_Folder_Var.get().strip() or (
            str(Path(self.Video_Var.get().strip()).parent) if self.Video_Var.get().strip() else str(Path(__file__).resolve().parent.parent)
        )
        Selected = filedialog.askdirectory(
            parent=self.Root,
            title="Select Output Folder",
            initialdir=Current if os.path.isdir(Current) else str(Path(__file__).resolve().parent.parent),
        )
        if Selected:
            self.Output_Folder_Var.set(str(Path(Selected).resolve()))
            self._On_Control_Changed()

    def _Reset_Output_Folder(self):
        self.Output_Folder_Var.set("")
        self._On_Control_Changed()

    def _Inspect_Selected_Video_Async(self, Video_Path):
        self.Video_Meta_Var.set("Reading Video...")

        def _Read():
            try:
                Info = Inspect_Video_Metadata(Video_Path)
                if self._Closing:
                    return

                def _Apply():
                    if self._Closing:
                        return
                    self.Source_W = Info["Width"]
                    self.Source_H = Info["Height"]
                    self.Source_Fps = Info["Fps"]
                    self.Source_Duration = Info["Duration"]
                    Audio_Txt = "Audio" if Info["Has_Audio"] else "No Audio"
                    self.Video_Meta_Var.set(
                        f"{Info['Width']}×{Info['Height']} • {Info['Fps']:.2f} Fps • {Info['Duration']:.1f}s • {Audio_Txt}"
                    )
                    self._Refresh_Caption_Preview()

                self.Root.after(0, _Apply)
            except Exception:
                if not self._Closing:
                    try:
                        self.Root.after(0, lambda: self.Video_Meta_Var.set("Invalid Video"))
                    except Exception:
                        pass

        threading.Thread(target=_Read, daemon=True).start()

    def Append_Log(self, Msg):
        def _Do():
            if self._Closing:
                return
            self.Log_Text.configure(state=tk.NORMAL)
            self.Log_Text.insert(tk.END, Msg + "\n")
            self.Log_Text.see(tk.END)
            self.Log_Text.configure(state=tk.DISABLED)

        try:
            self.Root.after(0, _Do)
        except (tk.TclError, RuntimeError):
            pass

    def Set_Status(self, Msg):
        if self._Closing:
            return
        try:
            self.Root.after(0, lambda M=Msg: self.Status_Var.set(M))
        except (tk.TclError, RuntimeError):
            pass

    def Set_Progress(self, Pct):
        if self._Closing:
            return
        try:
            self.Root.after(0, lambda P=Pct: self.Pbar.Set(P))
        except (tk.TclError, RuntimeError):
            pass

    def _Set_Running(self, Running):
        self._Running_Job = Running

        def _Do():
            if self._Closing:
                return
            self.Start_Btn.Set_Enabled(not Running)
            self.Browse_Btn.Set_Enabled(not Running)
            self.Out_Browse_Btn.Set_Enabled(not Running)
            self.Out_Reset_Btn.Set_Enabled(not Running)
            self.Settings_Btn.Set_Enabled(not Running)
            self.Models_Btn.Set_Enabled(not Running)
            self.Quick_Models_Btn.Set_Enabled(not Running)
            self.Cancel_Btn.Set_Enabled(Running)
            self.Model_Box.Set_Enabled(not Running)
            self.Font_Picker.Set_Enabled(not Running)
            self.Style_Box.Set_Enabled(not Running)
            self.Pos_Box.Set_Enabled(not Running)
            self.Text_Color_Picker.Set_Enabled(not Running)
            self.Active_Color_Picker.Set_Enabled(not Running)
            self.Active_Bg_Color_Picker.Set_Enabled(not Running)
            self.Pill_Bg_Color_Picker.Set_Enabled(not Running)
            self.Path_Entry.configure(state=tk.DISABLED if Running else tk.NORMAL)
            self.Out_Entry.configure(state=tk.DISABLED if Running else tk.NORMAL)

        try:
            self.Root.after(0, _Do)
        except (tk.TclError, RuntimeError):
            pass

    def Cancel_Processing(self):
        if self.Worker_Thread and self.Worker_Thread.is_alive():
            self.Cancel_Event.set()
            self.Set_Status("Cancelling ...")
            self.Cancel_Btn.Set_Enabled(False)

    def Start_Processing(self):
        if self.Worker_Thread and self.Worker_Thread.is_alive():
            return

        Video_Path = self.Video_Var.get().strip().strip('"').strip("'")
        if not Video_Path or not os.path.isfile(Video_Path):
            messagebox.showwarning("Missing Video", "Please Select A Valid Video File First.", parent=self.Root)
            self.Browse_Video()
            return

        self._Sync_Settings_From_Ui()
        Save_Settings(self.Settings)

        Model_Name = self._Selected_Model_Key()
        Font_Path, Font_Var, _ = self._Selected_Font_Record()
        Style_Name = self.Style_Var.get()
        Position_Name = self.Pos_Var.get()
        Job_Settings = copy.deepcopy(self.Settings)

        self.Log_Text.configure(state=tk.NORMAL)
        self.Log_Text.delete("1.0", tk.END)
        self.Log_Text.configure(state=tk.DISABLED)
        self.Pbar.Set(0.0)
        self.Open_Btn.Set_Enabled(False)
        self.Cancel_Event.clear()
        self._Set_Running(True)

        def _Worker():
            try:
                Folder, _, _, Out_Dims = Process_Video(
                    Video_Path=Video_Path,
                    Model_Name=Model_Name,
                    Font_Path=Font_Path,
                    Font_Variation=Font_Var,
                    Style_Name=Style_Name,
                    Position_Name=Position_Name,
                    Settings=Job_Settings,
                    Log_Cb=self.Append_Log,
                    Status_Cb=self.Set_Status,
                    Progress_Cb=self.Set_Progress,
                    Cancel_Event=self.Cancel_Event,
                )
                self.Last_Output_Folder = Folder
                if not self._Closing:
                    self.Root.after(0, self._Update_Cache_Badge_Async)
                    self.Root.after(0, lambda: self.Open_Btn.Set_Enabled(True))
                    self.Root.after(
                        0,
                        lambda D=Out_Dims: messagebox.showinfo(
                            "Complete",
                            f"Saved ({D[0]}×{D[1]}) In:\n{Folder}",
                            parent=self.Root,
                        ),
                    )
            except KeyboardInterrupt:
                self.Set_Status("Cancelled.")
                self.Append_Log("Cancelled.")
            except Exception as Exc:
                import traceback

                self.Set_Status(f"Error: {Exc}")
                self.Append_Log(traceback.format_exc())
                if not self._Closing:
                    self.Root.after(0, lambda E=str(Exc): messagebox.showerror("Error", E, parent=self.Root))
            finally:
                self._Set_Running(False)

        self.Worker_Thread = threading.Thread(target=_Worker, daemon=True)
        self.Worker_Thread.start()

    def Open_Output_Folder(self):
        if self.Last_Output_Folder and os.path.isdir(self.Last_Output_Folder):
            os.startfile(self.Last_Output_Folder)
            return
        Video_Path = self.Video_Var.get().strip().strip('"').strip("'")
        if Video_Path and os.path.isfile(Video_Path):
            Folder, _ = Resolve_Output_Folder(Video_Path, self.Settings)
            os.startfile(str(Folder))

    def _On_Close(self):
        self._Closing = True
        try:
            self.Root.unbind("<Configure>")
        except Exception:
            pass
        for After_Id in (self._Tick_After_Id, self._Geom_Save_After_Id, self._Sample_After_Id):
            if After_Id:
                try:
                    self.Root.after_cancel(After_Id)
                except Exception:
                    pass
        if not self.Settings.get("Last_Window_Geometry") and not self.Settings.get("Last_Window_Zoomed"):
            pass
        self._Closing = False
        self._Save_Window_Geometry_State()
        self._Closing = True
        if self.Worker_Thread and self.Worker_Thread.is_alive():
            self.Cancel_Event.set()
        self.Root.destroy()

    def Run(self):
        self.Root.mainloop()
