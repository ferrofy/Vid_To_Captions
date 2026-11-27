import colorsys
import copy
import json
from pathlib import Path

from Files.App_Config import (
    Accent_Presets,
    Default_Settings,
    Pill_Border_Mode_Options,
    Pill_Corner_Options,
    Position_Options,
    Preview_Bg_Mode_Options,
    Resolution_Mode_Options,
    Style_Options,
    Text_Case_Options,
    Theme_Palettes,
)


def Get_Settings_File_Path():
    return Path(__file__).resolve().parent / "User_Settings.json"


def Normalize_Hex(Color_Value, Fallback="#FFFFFF"):
    if not isinstance(Color_Value, str):
        return Fallback
    Cleaned = Color_Value.strip().lstrip("#")
    if len(Cleaned) == 3 and all(Ch in "0123456789abcdefABCDEF" for Ch in Cleaned):
        Cleaned = "".join(Ch * 2 for Ch in Cleaned)
    if len(Cleaned) == 6 and all(Ch in "0123456789abcdefABCDEF" for Ch in Cleaned):
        return "#" + Cleaned.upper()
    return Fallback


def Hex_To_Rgb(Color_Value, Fallback=(255, 255, 255)):
    Normalized = Normalize_Hex(Color_Value, "")
    if not Normalized:
        return Fallback
    return (
        int(Normalized[1:3], 16),
        int(Normalized[3:5], 16),
        int(Normalized[5:7], 16),
    )


def Rgb_To_Hex(R, G, B):
    return "#{:02X}{:02X}{:02X}".format(
        max(0, min(255, int(R))),
        max(0, min(255, int(G))),
        max(0, min(255, int(B))),
    )


def Hex_To_Rgba(Color_Value, Alpha=255, Fallback=(255, 255, 255, 255)):
    Normalized = Normalize_Hex(Color_Value, "")
    if not Normalized:
        return Fallback
    R, G, B = Hex_To_Rgb(Normalized)
    return (R, G, B, max(0, min(255, int(Alpha))))


def Shift_Hex_Brightness(Hex_Color, Delta):
    R, G, B = Hex_To_Rgb(Hex_Color, (59, 130, 246))
    return Rgb_To_Hex(R + Delta, G + Delta, B + Delta)


def Shift_Hex_Hue_And_Brightness(Hex_Color, Hue_Shift=0.06, Val_Delta=0.06):
    R, G, B = Hex_To_Rgb(Hex_Color, (59, 130, 246))
    H, S, V = colorsys.rgb_to_hsv(R / 255.0, G / 255.0, B / 255.0)
    H2 = (H + Hue_Shift) % 1.0
    V2 = max(0.25, min(1.0, V + Val_Delta))
    S2 = max(0.35, min(1.0, S)) if S > 0.1 else S
    R2, G2, B2 = colorsys.hsv_to_rgb(H2, S2, V2)
    return Rgb_To_Hex(round(R2 * 255), round(G2 * 255), round(B2 * 255))


def Compute_Contrast_Text(Hex_Color):
    R, G, B = Hex_To_Rgb(Hex_Color, (59, 130, 246))
    Luminance = (0.299 * R + 0.587 * G + 0.114 * B)
    return "#0F172A" if Luminance >= 168 else "#FFFFFF"


def Build_Dynamic_Accent(Settings_Dict, Theme):
    Accent_Name = Settings_Dict.get("Accent_Name", "Electric Blue")
    if Accent_Name == "Custom":
        Base_Hex = Normalize_Hex(Settings_Dict.get("Accent_Color", "#3B82F6"), "#3B82F6")
    else:
        Base_Hex = Accent_Presets.get(
            Accent_Name,
            Normalize_Hex(Settings_Dict.get("Accent_Color", "#3B82F6"), "#3B82F6"),
        )

    Is_Light = Theme.get("Is_Light", False)
    Grad_End = Shift_Hex_Hue_And_Brightness(Base_Hex, Hue_Shift=0.065, Val_Delta=0.06 if not Is_Light else -0.04)
    Hover_Hex = Shift_Hex_Brightness(Base_Hex, -18 if Is_Light else 22)
    Hover_Grad_End = Shift_Hex_Brightness(Grad_End, -18 if Is_Light else 22)
    Text_Hex = Shift_Hex_Brightness(Base_Hex, -24 if Is_Light else 36)
    Fg_On_Primary = Compute_Contrast_Text(Base_Hex)

    return {
        "Primary": Base_Hex,
        "Grad_End": Grad_End,
        "Hover": Hover_Hex,
        "Hover_Grad_End": Hover_Grad_End,
        "Text_Accent": Text_Hex,
        "Fg": Fg_On_Primary,
        "Focus_Hex": Base_Hex,
    }


def Auto_Pill_Border_Rgba(Pill_Bg_Hex):
    R, G, B = Hex_To_Rgb(Pill_Bg_Hex, (16, 18, 24))
    Luminance = (0.299 * R) + (0.587 * G) + (0.114 * B)
    if Luminance >= 145:
        return (max(0, R - 48), max(0, G - 48), max(0, B - 48), 255)
    return (min(255, R + 42), min(255, G + 44), min(255, B + 54), 255)


def Is_Color_Close_To_Screen(Color_Hex, Screen_Hex, Threshold=55):
    R1, G1, B1 = Hex_To_Rgb(Color_Hex, (255, 255, 255))
    R2, G2, B2 = Hex_To_Rgb(Screen_Hex, (0, 255, 0))
    Dist = ((R1 - R2) ** 2 + (G1 - G2) ** 2 + (B1 - B2) ** 2) ** 0.5
    return Dist <= Threshold


def Clamp_Int(Value, Min_Val, Max_Val, Fallback):
    try:
        Num = int(round(float(Value)))
        return max(Min_Val, min(Max_Val, Num))
    except Exception:
        return Fallback


def Snap_Even_Int(Value, Min_Val, Max_Val, Fallback):
    Num = Clamp_Int(Value, Min_Val, Max_Val, Fallback)
    if Num % 2 != 0:
        Num = min(Max_Val, Num + 1)
    return max(2, Num)


def Validate_Settings(Raw_Dict):
    Merged = copy.deepcopy(Default_Settings)
    if isinstance(Raw_Dict, dict):
        for Key, Val in Raw_Dict.items():
            if Key in Merged:
                Merged[Key] = Val

    Legacy_Theme_Map = {
        "Midnight Aurora": "Light Dark",
        "Obsidian Slate": "Dark",
        "Royal Amethyst": "Dark",
        "Emerald Cyber": "Dark",
        "Clean Daylight": "White",
    }
    if Merged["Theme_Name"] in Legacy_Theme_Map:
        Merged["Theme_Name"] = Legacy_Theme_Map[Merged["Theme_Name"]]
    if Merged["Theme_Name"] not in Theme_Palettes:
        Merged["Theme_Name"] = Default_Settings["Theme_Name"]

    if Merged["Accent_Name"] != "Custom" and Merged["Accent_Name"] not in Accent_Presets:
        Merged["Accent_Name"] = Default_Settings["Accent_Name"]

    if Merged["Resolution_Mode"] == "Compact Captions (+Padding)":
        Merged["Resolution_Mode"] = "Auto (+Padding)"
    if Merged["Resolution_Mode"] not in Resolution_Mode_Options:
        Merged["Resolution_Mode"] = Default_Settings["Resolution_Mode"]

    if Merged["Style_Name"] not in Style_Options:
        Merged["Style_Name"] = Default_Settings["Style_Name"]
    if Merged["Position_Name"] not in Position_Options:
        Merged["Position_Name"] = Default_Settings["Position_Name"]
    if Merged["Pill_Corner_Style"] not in Pill_Corner_Options:
        Merged["Pill_Corner_Style"] = Default_Settings["Pill_Corner_Style"]
    if Merged["Text_Case"] not in Text_Case_Options:
        Merged["Text_Case"] = Default_Settings["Text_Case"]
    if Merged["Pill_Border_Mode"] not in Pill_Border_Mode_Options:
        Merged["Pill_Border_Mode"] = Default_Settings["Pill_Border_Mode"]
    if Merged["Preview_Bg_Mode"] not in Preview_Bg_Mode_Options:
        Merged["Preview_Bg_Mode"] = Default_Settings["Preview_Bg_Mode"]

    Merged["Last_Window_Geometry"] = str(Merged.get("Last_Window_Geometry", "") or "").strip()
    Merged["Last_Window_Zoomed"] = bool(Merged.get("Last_Window_Zoomed", False))
    Merged["Output_Folder"] = str(Merged.get("Output_Folder", "") or "").strip()
    Merged["Export_Srt_File"] = bool(Merged.get("Export_Srt_File", True))

    Merged["Glassy_Look"] = bool(Merged["Glassy_Look"])
    Merged["Window_Opacity"] = Clamp_Int(Merged["Window_Opacity"], 80, 100, 100)
    Merged["Ui_Scale"] = Clamp_Int(Merged["Ui_Scale"], 85, 130, 100)
    Merged["Padding_Px"] = Clamp_Int(Merged["Padding_Px"], 0, 100, 20)
    Merged["Custom_Output_W"] = Snap_Even_Int(Merged.get("Custom_Output_W", 1080), 128, 3840, 1080)
    Merged["Custom_Output_H"] = Snap_Even_Int(Merged.get("Custom_Output_H", 320), 64, 2160, 320)
    Merged["Font_Size_Scale"] = Clamp_Int(Merged["Font_Size_Scale"], 60, 160, 100)
    Merged["Max_Words"] = Clamp_Int(Merged["Max_Words"], 2, 12, 6)
    Merged["Max_Lines"] = Clamp_Int(Merged["Max_Lines"], 1, 3, 2)
    Merged["Auto_Browse_On_Launch"] = bool(Merged["Auto_Browse_On_Launch"])

    Merged["Accent_Color"] = Normalize_Hex(Merged["Accent_Color"], Default_Settings["Accent_Color"])
    Merged["Text_Color"] = Normalize_Hex(Merged["Text_Color"], Default_Settings["Text_Color"])
    Merged["Active_Color"] = Normalize_Hex(Merged["Active_Color"], Default_Settings["Active_Color"])
    Merged["Active_Bg_Color"] = Normalize_Hex(Merged["Active_Bg_Color"], Default_Settings["Active_Bg_Color"])
    Merged["Pill_Bg_Color"] = Normalize_Hex(Merged["Pill_Bg_Color"], Default_Settings["Pill_Bg_Color"])
    Merged["Pill_Border_Color"] = Normalize_Hex(Merged["Pill_Border_Color"], Default_Settings["Pill_Border_Color"])
    Merged["Stroke_Color"] = Normalize_Hex(Merged["Stroke_Color"], Default_Settings["Stroke_Color"])
    Merged["Screen_Bg_Color"] = Normalize_Hex(Merged["Screen_Bg_Color"], Default_Settings["Screen_Bg_Color"])
    Merged["Preview_Bg_Custom_Color"] = Normalize_Hex(
        Merged["Preview_Bg_Custom_Color"], Default_Settings["Preview_Bg_Custom_Color"]
    )

    if not str(Merged.get("Preview_Sample_Text", "")).strip():
        Merged["Preview_Sample_Text"] = Default_Settings["Preview_Sample_Text"]

    return Merged


def Load_Settings():
    Settings_Path = Get_Settings_File_Path()
    if Settings_Path.is_file():
        try:
            with open(Settings_Path, "r", encoding="utf-8") as File_Handle:
                Raw_Data = json.load(File_Handle)
            return Validate_Settings(Raw_Data)
        except Exception:
            pass
    return copy.deepcopy(Default_Settings)


def Save_Settings(Settings_Dict):
    Clean_Settings = Validate_Settings(Settings_Dict)
    Settings_Path = Get_Settings_File_Path()
    Settings_Path.parent.mkdir(parents=True, exist_ok=True)
    with open(Settings_Path, "w", encoding="utf-8") as File_Handle:
        json.dump(Clean_Settings, File_Handle, indent=2)
    return Clean_Settings


def Reset_Settings():
    return Save_Settings(copy.deepcopy(Default_Settings))
