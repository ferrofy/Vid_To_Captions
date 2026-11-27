Model_Options = [
    ("tiny", "Tiny  (~75 MB)"),
    ("base", "Base  (~145 MB)"),
    ("small", "Small  (~480 MB)"),
    ("medium", "Medium  (~1.5 GB)"),
    ("turbo", "Turbo  (~1.6 GB)"),
    ("large", "Large  (~3.0 GB)"),
]

Model_Repo_Map = {
    "tiny": "Systran/faster-whisper-tiny",
    "base": "Systran/faster-whisper-base",
    "small": "Systran/faster-whisper-small",
    "medium": "Systran/faster-whisper-medium",
    "turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "large": "Systran/faster-whisper-large-v3",
}

Model_Size_Labels = {
    "tiny": "~75 MB",
    "base": "~145 MB",
    "small": "~480 MB",
    "medium": "~1.5 GB",
    "turbo": "~1.6 GB",
    "large": "~3.0 GB",
}

Font_Catalog = [
    ("Segoe UI Black", "seguibl.ttf", None, "Bold Sans"),
    ("Arial Black", "ariblk.ttf", None, "Bold Sans"),
    ("Bahnschrift Bold", "bahnschrift.ttf", "Bold", "Bold Sans"),
    ("Bahnschrift Bold Condensed", "bahnschrift.ttf", "Bold Condensed", "Bold Sans"),
    ("Bahnschrift SemiBold", "bahnschrift.ttf", "SemiBold", "Bold Sans"),
    ("Segoe UI Variable Bold Display", "SegUIVar.ttf", "Bold Display", "Bold Sans"),
    ("Segoe UI Bold", "segoeuib.ttf", None, "Bold Sans"),
    ("Segoe UI Semibold", "seguisb.ttf", None, "Bold Sans"),
    ("Impact", "impact.ttf", None, "Display"),
    ("Franklin Gothic Medium", "framd.ttf", None, "Display"),
    ("Arial Bold", "arialbd.ttf", None, "Bold Sans"),
    ("Arial Bold Italic", "arialbi.ttf", None, "Display"),
    ("Calibri Bold", "calibrib.ttf", None, "Clean Sans"),
    ("Calibri Bold Italic", "calibriz.ttf", None, "Clean Sans"),
    ("Tahoma Bold", "tahomabd.ttf", None, "Clean Sans"),
    ("Trebuchet Bold", "trebucbd.ttf", None, "Clean Sans"),
    ("Verdana Bold", "verdanab.ttf", None, "Clean Sans"),
    ("Candara Bold", "Candarab.ttf", None, "Clean Sans"),
    ("Corbel Bold", "corbelb.ttf", None, "Clean Sans"),
    ("Gadugi Bold", "gadugib.ttf", None, "Clean Sans"),
    ("Ebrima Bold", "ebrimabd.ttf", None, "Clean Sans"),
    ("Georgia Bold", "georgiab.ttf", None, "Serif"),
    ("Georgia Bold Italic", "georgiaz.ttf", None, "Serif"),
    ("Sitka Display Bold", "SitkaVF.ttf", "Display Bold", "Serif"),
    ("Cambria Bold", "cambriab.ttf", None, "Serif"),
    ("Constantia Bold", "constanb.ttf", None, "Serif"),
    ("Palatino Bold", "palab.ttf", None, "Serif"),
    ("Times New Roman Bold", "timesbd.ttf", None, "Serif"),
    ("Comic Sans Bold", "comicbd.ttf", None, "Script"),
    ("Ink Free", "Inkfree.ttf", None, "Script"),
    ("Segoe Print Bold", "segoeprb.ttf", None, "Script"),
    ("Segoe Script Bold", "segoescb.ttf", None, "Script"),
    ("Gabriola", "Gabriola.ttf", None, "Script"),
    ("MV Boli", "mvboli.ttf", None, "Script"),
    ("Consolas Bold", "consolab.ttf", None, "Monospace"),
    ("Courier New Bold", "courbd.ttf", None, "Monospace"),
    ("Lucida Console", "lucon.ttf", None, "Monospace"),
]

Font_Categories = [
    "All",
    "Bold Sans",
    "Display",
    "Clean Sans",
    "Serif",
    "Script",
    "Monospace",
    "Custom",
]

Style_Options = [
    "Spoken Word Pill (No Outer Box)",
    "Dual Pill (Outer + Spoken Word BG)",
    "Modern Pill (Word Highlight)",
    "Clean Pill (No Word Highlight)",
    "Bold Outline (Word Highlight)",
    "Bold Outline (No Box)",
]

Position_Options = [
    "Center",
    "Bottom",
    "Top",
]

Resolution_Mode_Options = [
    "Auto (+Padding)",
    "Custom (W × H)",
    "Full Source Video",
]

Custom_Size_Presets = [
    ("1080×320", 1080, 320),
    ("1920×320", 1920, 320),
    ("1080×1080", 1080, 1080),
    ("1080×1920", 1080, 1920),
]

Text_Case_Options = [
    "As Spoken (Original)",
    "Title Case",
    "Upper Case",
    "Lower Case",
]

Pill_Corner_Options = [
    "Rounded",
    "Full Pill",
    "Soft Square",
]

Pill_Border_Mode_Options = [
    "No Border",
    "Auto Harmonious",
    "Custom Color",
]

Preview_Bg_Mode_Options = [
    "Black",
    "Custom Color",
]

Text_Color_Presets = [
    ("Pure White", "#FFFFFF"),
    ("Warm Cream", "#FFFBEB"),
    ("Soft Silver", "#CBD5E1"),
    ("Warm Gold", "#FDE047"),
    ("Ice Cyan", "#67E8F9"),
    ("Midnight Ink", "#0F172A"),
]

Active_Color_Presets = [
    ("Pure White", "#FFFFFF"),
    ("Amber Gold", "#FFD60A"),
    ("Electric Cyan", "#22D3EE"),
    ("Neon Mint", "#34D399"),
    ("Hot Coral", "#FB7185"),
    ("Sky Blue", "#60A5FA"),
]

Active_Bg_Presets = [
    ("Electric Blue", "#2563EB"),
    ("Crimson Red", "#E11D48"),
    ("Emerald", "#10B981"),
    ("Royal Violet", "#7C3AED"),
    ("Amber Gold", "#F59E0B"),
    ("Pure Black", "#000000"),
]

Pill_Bg_Presets = [
    ("Obsidian", "#101218"),
    ("Pure Black", "#000000"),
    ("Slate Dark", "#1E293B"),
    ("Deep Navy", "#0F172A"),
    ("Deep Indigo", "#1E1B4B"),
    ("Pure White", "#FFFFFF"),
]

Preview_Bg_Custom_Presets = [
    ("Green Screen", "#00FF00"),
    ("Dark Slate", "#1E293B"),
    ("Navy", "#0F172A"),
]

Screen_Bg_Presets = [
    ("Chroma Green", "#00FF00"),
    ("Studio Green", "#00B140"),
    ("Chroma Blue", "#0000FF"),
]

Theme_Palettes = {
    "Light Dark": {
        "Is_Light": False,
        "Bg_Hex": "#1C2028",
        "Bg_Grad_End": "#232834",
        "Card_Bg_Hex": "#252A34",
        "Card_Grad_End": "#2B313D",
        "Card_Hover_Hex": "#2E3440",
        "Input_Bg": "#181B22",
        "Input_Hover": "#20242E",
        "Input_Border": "#363D4B",
        "Text_Primary": "#F3F4F6",
        "Text_Secondary": "#D1D5DB",
        "Text_Muted": "#9CA3AF",
        "Log_Bg": "#161920",
        "Log_Fg": "#D1D5DB",
        "Menu_Bg": "#222731",
        "Menu_Fg": "#F3F4F6",
        "Track_Bg": "#161920",
        "Btn_Secondary_Bg": "#313846",
        "Btn_Secondary_Hover": "#3C4454",
        "Btn_Secondary_Fg": "#F3F4F6",
        "Btn_Disabled_Bg": "#2A2F3A",
        "Btn_Disabled_Fg": "#6B7280",
    },
    "Dark": {
        "Is_Light": False,
        "Bg_Hex": "#0A0C10",
        "Bg_Grad_End": "#11151E",
        "Card_Bg_Hex": "#13161D",
        "Card_Grad_End": "#181C26",
        "Card_Hover_Hex": "#1B202A",
        "Input_Bg": "#0C0E13",
        "Input_Hover": "#141821",
        "Input_Border": "#252B37",
        "Text_Primary": "#F9FAFB",
        "Text_Secondary": "#D1D5DB",
        "Text_Muted": "#8B95A5",
        "Log_Bg": "#080A0E",
        "Log_Fg": "#CBD5E1",
        "Menu_Bg": "#141720",
        "Menu_Fg": "#F9FAFB",
        "Track_Bg": "#0C0E13",
        "Btn_Secondary_Bg": "#1F2430",
        "Btn_Secondary_Hover": "#2A3140",
        "Btn_Secondary_Fg": "#F9FAFB",
        "Btn_Disabled_Bg": "#191C24",
        "Btn_Disabled_Fg": "#525B6C",
    },
    "White": {
        "Is_Light": True,
        "Bg_Hex": "#F1F4F9",
        "Bg_Grad_End": "#E6ECF5",
        "Card_Bg_Hex": "#FFFFFF",
        "Card_Grad_End": "#F7F9FC",
        "Card_Hover_Hex": "#F8FAFC",
        "Input_Bg": "#EEF2F7",
        "Input_Hover": "#E4EAF2",
        "Input_Border": "#CBD5E1",
        "Text_Primary": "#0F172A",
        "Text_Secondary": "#334155",
        "Text_Muted": "#64748B",
        "Log_Bg": "#F5F7FA",
        "Log_Fg": "#1E293B",
        "Menu_Bg": "#FFFFFF",
        "Menu_Fg": "#0F172A",
        "Track_Bg": "#E2E8F0",
        "Btn_Secondary_Bg": "#E2E8F0",
        "Btn_Secondary_Hover": "#CBD5E1",
        "Btn_Secondary_Fg": "#0F172A",
        "Btn_Disabled_Bg": "#E5E9F0",
        "Btn_Disabled_Fg": "#94A3B8",
    },
}

Accent_Presets = {
    "Electric Blue": "#3B82F6",
    "Emerald": "#10B981",
    "Amber Gold": "#F59E0B",
    "Rose Coral": "#F43F5E",
    "Royal Violet": "#8B5CF6",
    "Arctic Cyan": "#06B6D4",
}

Allow_Model_Patterns = [
    "config.json",
    "preprocessor_config.json",
    "model.bin",
    "tokenizer.json",
    "vocabulary.*",
]

Default_Settings = {
    "Last_Window_Geometry": "",
    "Last_Window_Zoomed": False,
    "Theme_Name": "Light Dark",
    "Accent_Name": "Electric Blue",
    "Accent_Color": "#3B82F6",
    "Glassy_Look": False,
    "Window_Opacity": 100,
    "Ui_Scale": 100,
    "Auto_Browse_On_Launch": False,
    "Output_Folder": "",
    "Export_Srt_File": True,
    "Model_Name": "small",
    "Font_Label": "Segoe UI Black",
    "Custom_Font_Path": "",
    "Style_Name": "Spoken Word Pill (No Outer Box)",
    "Position_Name": "Center",
    "Pill_Corner_Style": "Rounded",
    "Text_Color": "#FFFFFF",
    "Active_Color": "#FFFFFF",
    "Active_Bg_Color": "#2563EB",
    "Pill_Bg_Color": "#101218",
    "Pill_Border_Mode": "No Border",
    "Pill_Border_Color": "#343A4A",
    "Stroke_Color": "#000000",
    "Screen_Bg_Color": "#00FF00",
    "Resolution_Mode": "Auto (+Padding)",
    "Padding_Px": 20,
    "Custom_Output_W": 1080,
    "Custom_Output_H": 320,
    "Font_Size_Scale": 100,
    "Max_Words": 6,
    "Max_Lines": 2,
    "Text_Case": "As Spoken (Original)",
    "Preview_Sample_Text": "Your Captions Look Like This Right Here",
    "Preview_Bg_Mode": "Black",
    "Preview_Bg_Custom_Color": "#1E293B",
}
