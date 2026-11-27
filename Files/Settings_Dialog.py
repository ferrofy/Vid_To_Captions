import copy
import tkinter as tk

from Files.App_Config import (
    Accent_Presets,
    Default_Settings,
    Pill_Border_Mode_Options,
    Pill_Corner_Options,
    Resolution_Mode_Options,
    Screen_Bg_Presets,
    Text_Case_Options,
    Theme_Palettes,
)
from Files.Gui_Widgets import (
    Apply_Window_Style,
    Clean_Dropdown,
    Flat_Button,
    Gradient_Button,
    Gradient_Strip,
    In_App_Color_Picker,
)
from Files.Settings_Manager import (
    Build_Dynamic_Accent,
    Normalize_Hex,
    Validate_Settings,
)


class Settings_Dialog(tk.Toplevel):
    def __init__(self, Parent, Current_Settings, On_Apply, On_Reset_All=None):
        super().__init__(Parent)
        self._Parent = Parent
        self._Initial_Settings = copy.deepcopy(Current_Settings)
        self._On_Apply = On_Apply
        self._On_Reset_All = On_Reset_All

        Theme = Theme_Palettes.get(Current_Settings.get("Theme_Name"), Theme_Palettes["Light Dark"])
        Accent = Build_Dynamic_Accent(Current_Settings, Theme)
        self._Theme = Theme
        self._Accent = Accent

        self.title("Settings")
        self.configure(bg=Theme["Bg_Hex"])
        self.transient(Parent)
        self.grab_set()
        self.resizable(True, True)

        Dlg_W = min(880, max(620, Parent.winfo_width() - 40))
        Dlg_H = min(780, max(540, Parent.winfo_height() - 60))
        Pos_X = Parent.winfo_rootx() + max(10, (Parent.winfo_width() - Dlg_W) // 2)
        Pos_Y = Parent.winfo_rooty() + max(10, (Parent.winfo_height() - Dlg_H) // 2)
        self._Dlg_W = Dlg_W
        self.geometry(f"{Dlg_W}x{Dlg_H}+{Pos_X}+{Pos_Y}")
        Apply_Window_Style(
            self,
            Current_Settings.get("Glassy_Look", False),
            Current_Settings.get("Window_Opacity", 100),
            Theme.get("Is_Light", False),
        )

        self._Vars = {
            "Theme_Name": tk.StringVar(value=Current_Settings["Theme_Name"]),
            "Accent_Name": tk.StringVar(value=Current_Settings["Accent_Name"]),
            "Accent_Color": tk.StringVar(value=Current_Settings["Accent_Color"]),
            "Glassy_Look": tk.BooleanVar(value=bool(Current_Settings.get("Glassy_Look", False))),
            "Window_Opacity": tk.IntVar(value=int(Current_Settings["Window_Opacity"])),
            "Ui_Scale": tk.IntVar(value=int(Current_Settings["Ui_Scale"])),
            "Auto_Browse_On_Launch": tk.BooleanVar(value=bool(Current_Settings["Auto_Browse_On_Launch"])),
            "Export_Srt_File": tk.BooleanVar(value=bool(Current_Settings.get("Export_Srt_File", True))),
            "Resolution_Mode": tk.StringVar(value=Current_Settings["Resolution_Mode"]),
            "Padding_Px": tk.IntVar(value=int(Current_Settings["Padding_Px"])),
            "Custom_Output_W": tk.IntVar(value=int(Current_Settings.get("Custom_Output_W", 1080))),
            "Custom_Output_H": tk.IntVar(value=int(Current_Settings.get("Custom_Output_H", 320))),
            "Screen_Bg_Color": tk.StringVar(value=Current_Settings["Screen_Bg_Color"]),
            "Font_Size_Scale": tk.IntVar(value=int(Current_Settings["Font_Size_Scale"])),
            "Max_Words": tk.IntVar(value=int(Current_Settings["Max_Words"])),
            "Max_Lines": tk.IntVar(value=int(Current_Settings["Max_Lines"])),
            "Text_Case": tk.StringVar(value=Current_Settings["Text_Case"]),
            "Pill_Corner_Style": tk.StringVar(value=Current_Settings.get("Pill_Corner_Style", "Rounded")),
            "Pill_Border_Mode": tk.StringVar(value=Current_Settings["Pill_Border_Mode"]),
            "Pill_Border_Color": tk.StringVar(value=Current_Settings["Pill_Border_Color"]),
            "Stroke_Color": tk.StringVar(value=Current_Settings["Stroke_Color"]),
        }

        self._Build_Ui()
        self.bind("<Escape>", lambda _: self.destroy())
        self.lift()
        self.focus_force()

    def _Build_Ui(self):
        Theme = self._Theme
        Accent = self._Accent

        Gradient_Strip(self, Accent["Primary"], Accent["Grad_End"], Height=3).pack(fill=tk.X)

        Header = tk.Frame(self, bg=Theme["Bg_Hex"])
        Header.pack(fill=tk.X, padx=20, pady=(12, 8))

        tk.Label(
            Header,
            text="Settings",
            bg=Theme["Bg_Hex"],
            fg=Theme["Text_Primary"],
            font=("Segoe UI", 15, "bold"),
        ).pack(side=tk.LEFT)

        Footer = tk.Frame(self, bg=Theme["Bg_Hex"])
        Footer.pack(side=tk.BOTTOM, fill=tk.X, padx=20, pady=(8, 14))

        Flat_Button(
            Footer,
            "↺ Reset To Default",
            self._Handle_Reset_All,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=("Segoe UI Emoji", 9, "bold"),
            Pad_X=14,
            Pad_Y=8,
            Tooltip="Reset All Settings & Display Size To Default",
            Theme_Provider=Theme,
        ).pack(side=tk.LEFT)

        Gradient_Button(
            Footer,
            "✓ Save",
            self._Handle_Save,
            Accent["Primary"],
            Accent["Grad_End"],
            Accent["Hover"],
            Accent["Hover_Grad_End"],
            Fg=Accent["Fg"],
            Font=("Segoe UI Emoji", 10, "bold"),
            Width=104,
            Height=34,
        ).pack(side=tk.RIGHT)

        Flat_Button(
            Footer,
            "✖",
            self.destroy,
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=("Segoe UI Emoji", 10),
            Pad_X=14,
            Pad_Y=7,
            Tooltip="Cancel",
            Theme_Provider=Theme,
        ).pack(side=tk.RIGHT, padx=(0, 8))

        Body_Wrap = tk.Frame(self, bg=Theme["Bg_Hex"])
        Body_Wrap.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 4))

        Scroll_Canvas = tk.Canvas(Body_Wrap, bg=Theme["Bg_Hex"], highlightthickness=0, bd=0)
        Scroll_Canvas.pack(fill=tk.BOTH, expand=True)

        Columns = tk.Frame(Scroll_Canvas, bg=Theme["Bg_Hex"])
        Win_Id = Scroll_Canvas.create_window((0, 0), window=Columns, anchor="nw")

        Columns.bind("<Configure>", lambda _: Scroll_Canvas.configure(scrollregion=Scroll_Canvas.bbox("all")))
        Scroll_Canvas.bind("<Configure>", lambda Ev: Scroll_Canvas.itemconfigure(Win_Id, width=Ev.width))
        self.bind("<MouseWheel>", lambda Ev: Scroll_Canvas.yview_scroll(int(-1 * (Ev.delta / 120)), "units") if Scroll_Canvas.winfo_exists() else None)

        if self._Dlg_W >= 760:
            Columns.columnconfigure(0, weight=1, uniform="Col")
            Columns.columnconfigure(1, weight=1, uniform="Col")
            Left_Card = self._Make_Section_Card(Columns, "Appearance", 0, 0, Two_Cols=True)
            Right_Card = self._Make_Section_Card(Columns, "Captions & Output", 0, 1, Two_Cols=True)
        else:
            Columns.columnconfigure(0, weight=1)
            Left_Card = self._Make_Section_Card(Columns, "Appearance", 0, 0, Two_Cols=False)
            Right_Card = self._Make_Section_Card(Columns, "Captions & Output", 1, 0, Two_Cols=False)

        self._Add_Dropdown_Row(Left_Card, "Theme", self._Vars["Theme_Name"], list(Theme_Palettes.keys()))
        self._Add_Accent_Color_Row(Left_Card)
        self._Add_Check_Row(Left_Card, "Enable Glassy Look", self._Vars["Glassy_Look"])
        self._Add_Slider_Row(Left_Card, "Glassy Opacity (%)", self._Vars["Window_Opacity"], 80, 100)
        self._Add_Slider_Row(Left_Card, "UI Scale (%)", self._Vars["Ui_Scale"], 85, 130)
        self._Add_Check_Row(Left_Card, "Auto Browse Video On Launch", self._Vars["Auto_Browse_On_Launch"])
        self._Add_Check_Row(Left_Card, "Save .SRT & .TXT Subtitles", self._Vars["Export_Srt_File"])

        self._Add_Dropdown_Row(Right_Card, "Output Size Mode", self._Vars["Resolution_Mode"], Resolution_Mode_Options)
        self._Add_Slider_Row(Right_Card, "Auto Padding (Px)", self._Vars["Padding_Px"], 0, 80)
        self._Add_Custom_Size_Row(Right_Card)
        self._Add_Hex_Color_Row(Right_Card, "Green Screen Key Color", self._Vars["Screen_Bg_Color"], Screen_Bg_Presets)
        self._Add_Slider_Row(Right_Card, "Font Size Scale (%)", self._Vars["Font_Size_Scale"], 60, 160)
        self._Add_Slider_Row(Right_Card, "Max Words Per Block", self._Vars["Max_Words"], 2, 12)
        self._Add_Slider_Row(Right_Card, "Max Lines", self._Vars["Max_Lines"], 1, 3)
        self._Add_Dropdown_Row(Right_Card, "Text Case", self._Vars["Text_Case"], Text_Case_Options)
        self._Add_Dropdown_Row(Right_Card, "Pill Corner Style", self._Vars["Pill_Corner_Style"], Pill_Corner_Options)
        self._Add_Dropdown_Row(Right_Card, "Outer Pill Border", self._Vars["Pill_Border_Mode"], Pill_Border_Mode_Options)
        self._Add_Hex_Color_Row(Right_Card, "Pill Border Color", self._Vars["Pill_Border_Color"], [])
        self._Add_Hex_Color_Row(Right_Card, "Text Stroke Color", self._Vars["Stroke_Color"], [])

    def _Make_Section_Card(self, Parent, Title, Row_Idx, Col_Idx, Two_Cols=True):
        Theme = self._Theme
        Card = tk.Frame(Parent, bg=Theme["Card_Bg_Hex"], padx=16, pady=12, bd=0, highlightthickness=0)
        Pad_X = ((0, 8) if Col_Idx == 0 else (8, 0)) if Two_Cols else 0
        Card.grid(row=Row_Idx, column=Col_Idx, sticky="nsew", padx=Pad_X, pady=5)

        tk.Label(
            Card,
            text=Title,
            bg=Theme["Card_Bg_Hex"],
            fg=Theme["Text_Primary"],
            font=("Segoe UI", 11, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 8))
        return Card

    def _Add_Dropdown_Row(self, Parent, Label_Text, Var, Options):
        Theme = self._Theme
        Wrap = tk.Frame(Parent, bg=Theme["Card_Bg_Hex"])
        Wrap.pack(fill=tk.X, pady=(0, 8))

        tk.Label(
            Wrap,
            text=Label_Text,
            bg=Theme["Card_Bg_Hex"],
            fg=Theme["Text_Muted"],
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 2))

        Clean_Dropdown(Wrap, Var, Options, Theme, self._Accent, Font_Size=9).pack(fill=tk.X)

    def _Add_Custom_Size_Row(self, Parent):
        Theme = self._Theme
        Wrap = tk.Frame(Parent, bg=Theme["Card_Bg_Hex"])
        Wrap.pack(fill=tk.X, pady=(0, 8))

        tk.Label(
            Wrap,
            text="Custom Size (W × H)",
            bg=Theme["Card_Bg_Hex"],
            fg=Theme["Text_Muted"],
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 3))

        Row = tk.Frame(Wrap, bg=Theme["Card_Bg_Hex"])
        Row.pack(fill=tk.X)

        tk.Entry(
            Row,
            textvariable=self._Vars["Custom_Output_W"],
            width=7,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=self._Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=("Consolas", 9, "bold"),
            justify="center",
        ).pack(side=tk.LEFT, ipady=4)

        tk.Label(
            Row,
            text="×",
            bg=Theme["Card_Bg_Hex"],
            fg=Theme["Text_Muted"],
            font=("Segoe UI", 10, "bold"),
            padx=6,
        ).pack(side=tk.LEFT)

        tk.Entry(
            Row,
            textvariable=self._Vars["Custom_Output_H"],
            width=7,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=self._Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=("Consolas", 9, "bold"),
            justify="center",
        ).pack(side=tk.LEFT, ipady=4)

    def _Add_Accent_Color_Row(self, Parent):
        Theme = self._Theme
        Wrap = tk.Frame(Parent, bg=Theme["Card_Bg_Hex"])
        Wrap.pack(fill=tk.X, pady=(0, 8))

        tk.Label(
            Wrap,
            text="Highlight Color",
            bg=Theme["Card_Bg_Hex"],
            fg=Theme["Text_Muted"],
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 4))

        Row = tk.Frame(Wrap, bg=Theme["Card_Bg_Hex"])
        Row.pack(fill=tk.X)

        Accent_Swatch = tk.Frame(Row, bg=Normalize_Hex(self._Vars["Accent_Color"].get()), width=20, height=18, cursor="hand2")

        for Name, Hex_Val in Accent_Presets.items():
            Chip = tk.Frame(Row, bg=Hex_Val, width=20, height=18, cursor="hand2")
            Chip.pack(side=tk.LEFT, padx=(0, 5))
            Chip.pack_propagate(False)
            Chip.bind("<Button-1>", lambda _, N=Name, H=Hex_Val: (self._Vars["Accent_Name"].set(N), self._Vars["Accent_Color"].set(H), Accent_Swatch.configure(bg=H)))

        Accent_Swatch.pack(side=tk.LEFT, padx=(6, 4))
        Accent_Swatch.pack_propagate(False)

        Hex_Box = tk.Entry(
            Row,
            textvariable=self._Vars["Accent_Color"],
            width=8,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=self._Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=("Consolas", 9, "bold"),
            justify="center",
        )
        Hex_Box.pack(side=tk.LEFT, ipady=2, padx=(0, 6))

        def _Apply_Custom_Accent(Chosen_Hex):
            Clean = Normalize_Hex(Chosen_Hex)
            self._Vars["Accent_Name"].set("Custom")
            self._Vars["Accent_Color"].set(Clean)
            Accent_Swatch.configure(bg=Clean)

        def _On_Accent_Key(_):
            Raw = self._Vars["Accent_Color"].get().strip().lstrip("#")
            if len(Raw) == 6 and all(C in "0123456789abcdefABCDEF" for C in Raw):
                _Apply_Custom_Accent("#" + Raw)

        Hex_Box.bind("<KeyRelease>", _On_Accent_Key)
        Accent_Swatch.bind("<Button-1>", lambda _: self._Pick_Color_Popup("Highlight Color", self._Vars["Accent_Color"].get(), _Apply_Custom_Accent))

        Flat_Button(
            Row,
            "🎨",
            lambda: self._Pick_Color_Popup("Highlight Color", self._Vars["Accent_Color"].get(), _Apply_Custom_Accent),
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=("Segoe UI Emoji", 9),
            Pad_X=8,
            Pad_Y=2,
            Tooltip="Pick Highlight Color",
            Theme_Provider=Theme,
        ).pack(side=tk.RIGHT)

    def _Add_Slider_Row(self, Parent, Label_Text, Var, Min_Val, Max_Val):
        Theme = self._Theme
        Wrap = tk.Frame(Parent, bg=Theme["Card_Bg_Hex"])
        Wrap.pack(fill=tk.X, pady=(0, 8))

        Top = tk.Frame(Wrap, bg=Theme["Card_Bg_Hex"])
        Top.pack(fill=tk.X)

        tk.Label(
            Top,
            text=Label_Text,
            bg=Theme["Card_Bg_Hex"],
            fg=Theme["Text_Muted"],
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(side=tk.LEFT)

        tk.Label(
            Top,
            textvariable=Var,
            bg=Theme["Card_Bg_Hex"],
            fg=self._Accent["Text_Accent"],
            font=("Consolas", 9, "bold"),
            anchor="e",
        ).pack(side=tk.RIGHT)

        tk.Scale(
            Wrap,
            from_=Min_Val,
            to=Max_Val,
            orient=tk.HORIZONTAL,
            variable=Var,
            showvalue=False,
            bg=Theme["Card_Bg_Hex"],
            fg=Theme["Text_Primary"],
            troughcolor=Theme["Track_Bg"],
            activebackground=self._Accent["Primary"],
            highlightthickness=0,
            bd=0,
            sliderrelief=tk.FLAT,
            cursor="hand2",
        ).pack(fill=tk.X)

    def _Add_Check_Row(self, Parent, Label_Text, Var):
        Theme = self._Theme
        tk.Checkbutton(
            Parent,
            text=Label_Text,
            variable=Var,
            bg=Theme["Card_Bg_Hex"],
            fg=Theme["Text_Secondary"],
            selectcolor=Theme["Input_Bg"],
            activebackground=Theme["Card_Bg_Hex"],
            activeforeground=Theme["Text_Primary"],
            font=("Segoe UI", 9),
            anchor="w",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        ).pack(fill=tk.X, pady=3)

    def _Add_Hex_Color_Row(self, Parent, Label_Text, Var, Presets):
        Theme = self._Theme
        Wrap = tk.Frame(Parent, bg=Theme["Card_Bg_Hex"])
        Wrap.pack(fill=tk.X, pady=(0, 8))

        tk.Label(
            Wrap,
            text=Label_Text,
            bg=Theme["Card_Bg_Hex"],
            fg=Theme["Text_Muted"],
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 3))

        Row = tk.Frame(Wrap, bg=Theme["Card_Bg_Hex"])
        Row.pack(fill=tk.X)

        Swatch = tk.Frame(Row, bg=Normalize_Hex(Var.get()), width=20, height=18, cursor="hand2")
        Swatch.pack(side=tk.LEFT, padx=(0, 6))
        Swatch.pack_propagate(False)

        Hex_Entry = tk.Entry(
            Row,
            textvariable=Var,
            width=9,
            bg=Theme["Input_Bg"],
            fg=Theme["Text_Primary"],
            insertbackground=self._Accent["Primary"],
            relief=tk.FLAT,
            bd=0,
            font=("Consolas", 9, "bold"),
            justify="center",
        )
        Hex_Entry.pack(side=tk.LEFT, ipady=2, padx=(0, 8))

        def _Set_Color(Hex_Val):
            Clean = Normalize_Hex(Hex_Val)
            Var.set(Clean)
            Swatch.configure(bg=Clean)

        def _On_Key(_):
            Raw = Var.get().strip().lstrip("#")
            if len(Raw) == 6 and all(C in "0123456789abcdefABCDEF" for C in Raw):
                Swatch.configure(bg="#" + Raw.upper())

        Hex_Entry.bind("<KeyRelease>", _On_Key)
        Swatch.bind("<Button-1>", lambda _: self._Pick_Color_Popup(Label_Text, Var.get(), _Set_Color))

        for _, Hex_Val in Presets:
            Preset_Chip = tk.Frame(Row, bg=Hex_Val, width=20, height=16, cursor="hand2")
            Preset_Chip.pack(side=tk.LEFT, padx=(0, 5))
            Preset_Chip.pack_propagate(False)
            Preset_Chip.bind("<Button-1>", lambda _, H=Hex_Val: _Set_Color(H))

        Flat_Button(
            Row,
            "🎨",
            lambda: self._Pick_Color_Popup(Label_Text, Var.get(), _Set_Color),
            Bg=Theme["Btn_Secondary_Bg"],
            Hover_Bg=Theme["Btn_Secondary_Hover"],
            Fg=Theme["Btn_Secondary_Fg"],
            Font=("Segoe UI Emoji", 9),
            Pad_X=8,
            Pad_Y=2,
            Tooltip=f"Pick {Label_Text}",
            Theme_Provider=Theme,
        ).pack(side=tk.RIGHT)

    def _Pick_Color_Popup(self, Title_Text, Initial_Hex, Callback):
        In_App_Color_Picker(self, Title_Text, Initial_Hex, self._Theme, self._Accent, Callback)

    def _Handle_Reset_All(self):
        if self._On_Reset_All:
            self._On_Reset_All()
            self.destroy()
            return
        for Key, Val in Default_Settings.items():
            if Key in self._Vars:
                self._Vars[Key].set(Val)

    def _Handle_Save(self):
        Updated = copy.deepcopy(self._Initial_Settings)
        for Key, Var in self._Vars.items():
            try:
                Updated[Key] = Var.get()
            except Exception:
                pass
        Clean = Validate_Settings(Updated)
        if self._On_Apply:
            self._On_Apply(Clean)
        self.destroy()
