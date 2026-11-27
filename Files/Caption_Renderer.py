import numpy as np
from PIL import Image, ImageDraw

from Files.Audio_Transcriber import Extract_Word_List
from Files.Font_Manager import Load_Font
from Files.Settings_Manager import (
    Auto_Pill_Border_Rgba,
    Hex_To_Rgb,
    Hex_To_Rgba,
    Shift_Hex_Brightness,
)


Style_Flags_Map = {
    "Spoken Word Pill (No Outer Box)": (False, True, True),
    "Dual Pill (Outer + Spoken Word BG)": (True, True, True),
    "Modern Pill (Word Highlight)": (True, False, True),
    "Clean Pill (No Word Highlight)": (True, False, False),
    "Bold Outline (Word Highlight)": (False, False, True),
    "Bold Outline (No Box)": (False, False, False),
}


def Get_Style_Flags(Style_Name):
    return Style_Flags_Map.get(Style_Name, (False, True, True))


def Split_Words_Into_Lines(Words, Draw, Font, Max_Line_Px, Max_Lines=2):
    if not Words:
        return []
    Texts = [W["Word"] for W in Words]
    Full_Line = " ".join(Texts)
    if Draw.textlength(Full_Line, font=Font) <= Max_Line_Px:
        return [Words]

    if Max_Lines == 2 and len(Words) >= 2:
        Best_Split = None
        Best_Diff = float("inf")
        for Idx in range(1, len(Words)):
            Left = " ".join(Texts[:Idx])
            Right = " ".join(Texts[Idx:])
            Lw = Draw.textlength(Left, font=Font)
            Rw = Draw.textlength(Right, font=Font)
            if Lw <= Max_Line_Px and Rw <= Max_Line_Px:
                Diff = abs(Lw - Rw)
                if Diff < Best_Diff:
                    Best_Diff = Diff
                    Best_Split = [Words[:Idx], Words[Idx:]]
        if Best_Split is not None:
            return Best_Split

    Lines = []
    Current = []
    for W in Words:
        Trial = " ".join([X["Word"] for X in Current] + [W["Word"]])
        if Current and Draw.textlength(Trial, font=Font) > Max_Line_Px:
            Lines.append(Current)
            Current = [W]
        else:
            Current.append(W)
    if Current:
        Lines.append(Current)
    return Lines


def Build_Caption_Chunks(Segments, Font, Max_Line_Px, Max_Words=6, Max_Lines=2, Text_Case="As Spoken (Original)"):
    Words = Extract_Word_List(Segments, Text_Case=Text_Case)
    if not Words:
        return []

    Dummy = Image.new("RGBA", (1, 1))
    Draw = ImageDraw.Draw(Dummy)

    Chunks = []
    Current = []

    for W in Words:
        if not Current:
            Current.append(W)
            continue

        Prev = Current[-1]
        Gap = W["Start"] - Prev["End"]
        Ends_Sentence = Prev["Word"][-1:] in ".!?" and len(Current) >= 2
        Too_Many_Words = len(Current) >= Max_Words

        Would_Exceed_Lines = False
        if not (Gap > 0.45 or Ends_Sentence or Too_Many_Words):
            Trial_Lines = Split_Words_Into_Lines(Current + [W], Draw, Font, Max_Line_Px, Max_Lines=Max_Lines)
            if len(Trial_Lines) > Max_Lines:
                Would_Exceed_Lines = True
            else:
                for Ln in Trial_Lines:
                    if Draw.textlength(" ".join(X["Word"] for X in Ln), font=Font) > Max_Line_Px:
                        Would_Exceed_Lines = True
                        break

        if Gap > 0.45 or Ends_Sentence or Too_Many_Words or Would_Exceed_Lines:
            Chunks.append(Current)
            Current = [W]
        else:
            Current.append(W)

    if Current:
        Chunks.append(Current)

    Chunk_Objs = []
    for Ch in Chunks:
        Lines = Split_Words_Into_Lines(Ch, Draw, Font, Max_Line_Px, Max_Lines=Max_Lines)
        C_Start = max(0.0, Ch[0]["Start"])
        C_End = max(Ch[-1]["End"], C_Start + 0.15)
        Chunk_Objs.append({
            "Start": C_Start,
            "End": C_End,
            "Words": Ch,
            "Lines": Lines,
        })

    for I in range(len(Chunk_Objs) - 1):
        if Chunk_Objs[I]["End"] > Chunk_Objs[I + 1]["Start"]:
            Chunk_Objs[I]["End"] = max(Chunk_Objs[I]["Start"] + 0.05, Chunk_Objs[I + 1]["Start"])

    return Chunk_Objs


def Compute_Font_Metrics(Font_Path, Font_Variation, Source_W, Source_H, Settings):
    Resolution_Mode = Settings.get("Resolution_Mode", "Auto (+Padding)")
    Size_Scale = max(0.60, min(1.60, float(Settings.get("Font_Size_Scale", 100)) / 100.0))

    if Resolution_Mode == "Custom (W × H)":
        Target_W = max(128, int(Settings.get("Custom_Output_W", 1080)))
        Target_H = max(64, int(Settings.get("Custom_Output_H", 320)))
        Raw_Font_Size = min(Target_W * 0.058, Target_H * 0.30)
        Base_Size = max(20, int(round(Raw_Font_Size * Size_Scale)))
        Max_Line_Px = max(100, int(Target_W * 0.86))
        Default_Words = 4 if Target_W < 720 else 6
    else:
        Is_Portrait = Source_H > Source_W
        Base_Dim = min(Source_W, Source_H)
        Base_Size = max(28, int(round(Base_Dim * (0.056 if Is_Portrait else 0.062) * Size_Scale)))
        Max_Line_Px = int(Source_W * (0.84 if Is_Portrait else 0.78))
        Default_Words = 5 if Is_Portrait else 7

    Loaded_Font = Load_Font(Font_Path, Base_Size, Font_Variation)
    Max_Words = int(Settings.get("Max_Words", Default_Words))
    Max_Lines = int(Settings.get("Max_Lines", 2))
    return Base_Size, Loaded_Font, Max_Line_Px, Max_Words, Max_Lines


def _Resolve_Render_Colors(Settings):
    Text_Rgba = Hex_To_Rgba(Settings.get("Text_Color", "#FFFFFF"), 255, (255, 255, 255, 255))
    Active_Rgba = Hex_To_Rgba(Settings.get("Active_Color", "#FFFFFF"), 255, (255, 255, 255, 255))
    Active_Bg_Rgba = Hex_To_Rgba(Settings.get("Active_Bg_Color", "#2563EB"), 255, (37, 99, 235, 255))
    Pill_Bg_Hex = Settings.get("Pill_Bg_Color", "#101218")
    Pill_Fill_Rgba = Hex_To_Rgba(Pill_Bg_Hex, 255, (16, 18, 24, 255))

    Border_Mode = Settings.get("Pill_Border_Mode", "No Border")
    if Border_Mode == "No Border":
        Pill_Border_Rgba = None
    elif Border_Mode == "Custom Color":
        Pill_Border_Rgba = Hex_To_Rgba(Settings.get("Pill_Border_Color", "#343A4A"), 255, (52, 58, 74, 255))
    else:
        Pill_Border_Rgba = Auto_Pill_Border_Rgba(Pill_Bg_Hex)

    Stroke_Rgba = Hex_To_Rgba(Settings.get("Stroke_Color", "#000000"), 255, (0, 0, 0, 255))
    Shadow_Rgba = (0, 0, 0, 225)
    Screen_Bg_Rgb = Hex_To_Rgb(Settings.get("Screen_Bg_Color", "#00FF00"), (0, 255, 0))
    return (
        Text_Rgba,
        Active_Rgba,
        Active_Bg_Rgba,
        Pill_Fill_Rgba,
        Pill_Border_Rgba,
        Stroke_Rgba,
        Shadow_Rgba,
        Screen_Bg_Rgb,
    )


def _Compute_Radius(Font_Size, Box_W, Box_H, Corner_Style, Is_Word_Box=False):
    Half_Min = max(4, min(Box_H // 2 - 1, Box_W // 2 - 1))
    if Corner_Style == "Full Pill":
        return Half_Min
    if Corner_Style == "Soft Square":
        Base = max(5, int(Font_Size * (0.12 if Is_Word_Box else 0.16)))
        return min(Base, Half_Min)
    Base = max(8, int(Font_Size * (0.24 if Is_Word_Box else 0.36)))
    return min(Base, Half_Min)


def Render_Caption_Patch(
    Lines,
    Active_Word_Obj,
    Font,
    Max_Box_W,
    Max_Box_H,
    Style_Name,
    Font_Size,
    Settings,
    Return_Rgba=False,
):
    Dummy = Image.new("RGBA", (1, 1))
    Dd = ImageDraw.Draw(Dummy)
    Ref_Bb = Dd.textbbox((0, 0), "Agjpqy", font=Font, anchor="ls")
    Top_Rel = Ref_Bb[1]
    Bot_Rel = Ref_Bb[3]
    Ink_H = max(Bot_Rel - Top_Rel, int(Font_Size * 0.80))

    Use_Outer_Pill, Use_Word_Pill, Use_Highlight = Get_Style_Flags(Style_Name)
    Corner_Style = Settings.get("Pill_Corner_Style", "Rounded")

    Stroke_W = max(2, int(Font_Size * 0.085)) if not Use_Outer_Pill else max(1, int(Font_Size * 0.04))
    Shadow_Ox = max(2, int(Font_Size * 0.05))
    Shadow_Oy = max(2, int(Font_Size * 0.06))

    Word_Pad_X = max(10, int(Font_Size * 0.24)) if Use_Word_Pill else 0
    Word_Pad_Y = max(5, int(Font_Size * 0.14)) if Use_Word_Pill else 0
    Base_Space_W = Dd.textlength(" ", font=Font)
    Space_W = Base_Space_W + (int(Word_Pad_X * 0.65) if Use_Word_Pill else 0)

    Line_Gap = max(10, int(Font_Size * 0.30)) if Use_Word_Pill else max(8, int(Font_Size * 0.24))
    Pad_X = (max(24, int(Font_Size * 0.52)) if Use_Outer_Pill else max(16, int(Font_Size * 0.28))) + Word_Pad_X
    Pad_Y = (max(14, int(Font_Size * 0.34)) if Use_Outer_Pill else max(12, int(Font_Size * 0.24))) + Word_Pad_Y

    Line_Widths = []
    for Ln in Lines:
        Lw = sum(Dd.textlength(W["Word"], font=Font) for W in Ln) + Space_W * max(0, len(Ln) - 1)
        Line_Widths.append(Lw)

    Max_Text_W = max(Line_Widths) if Line_Widths else 10
    Total_Text_H = len(Lines) * Ink_H + max(0, len(Lines) - 1) * Line_Gap

    Box_W = int(round(Max_Text_W)) + 2 * Pad_X + Stroke_W * 2 + Shadow_Ox
    Box_H = int(round(Total_Text_H)) + 2 * Pad_Y + Stroke_W * 2 + Shadow_Oy
    if Max_Box_W > 0:
        Box_W = min(Box_W, Max_Box_W)
    if Max_Box_H > 0:
        Box_H = min(Box_H, Max_Box_H)
    Box_W = max(24, Box_W)
    Box_H = max(24, Box_H)

    (
        Text_Rgba,
        Active_Rgba,
        Active_Bg_Rgba,
        Pill_Fill_Rgba,
        Pill_Border_Rgba,
        Stroke_Rgba,
        Shadow_Rgba,
        Screen_Bg_Rgb,
    ) = _Resolve_Render_Colors(Settings)

    Canvas = Image.new("RGBA", (Box_W, Box_H), (0, 0, 0, 0))
    Draw = ImageDraw.Draw(Canvas)

    if Use_Outer_Pill:
        Radius = _Compute_Radius(Font_Size, Box_W, Box_H, Corner_Style, Is_Word_Box=False)
        Border_Width = max(2, int(Font_Size * 0.04)) if Pill_Border_Rgba else 0
        Draw.rounded_rectangle(
            [0, 0, Box_W - 1, Box_H - 1],
            radius=Radius,
            fill=Pill_Fill_Rgba,
            outline=Pill_Border_Rgba,
            width=Border_Width,
        )

    Cur_Top = (Box_H - Total_Text_H - Shadow_Oy) / 2.0
    for Ln, Lw in zip(Lines, Line_Widths):
        Baseline_Y = Cur_Top - Top_Rel
        Cur_X = (Box_W - Lw - Shadow_Ox) / 2.0
        for W in Ln:
            Txt = W["Word"]
            Txt_W = Dd.textlength(Txt, font=Font)
            Is_Active = Use_Highlight and (W is Active_Word_Obj)

            if Is_Active and Use_Word_Pill:
                Px0 = max(1, int(round(Cur_X - Word_Pad_X - Stroke_W * 0.4)))
                Py0 = max(1, int(round(Cur_Top - Word_Pad_Y)))
                Px1 = min(Box_W - 2, int(round(Cur_X + Txt_W + Word_Pad_X + Stroke_W * 0.4)))
                Py1 = min(Box_H - 2, int(round(Cur_Top + Ink_H + Word_Pad_Y)))
                Word_Radius = _Compute_Radius(Font_Size, Px1 - Px0, Py1 - Py0, Corner_Style, Is_Word_Box=True)
                Draw.rounded_rectangle(
                    [Px0, Py0, Px1, Py1],
                    radius=Word_Radius,
                    fill=Active_Bg_Rgba,
                )

            Fill_Col = Active_Rgba if Is_Active else Text_Rgba
            if not (Is_Active and Use_Word_Pill):
                Draw.text(
                    (Cur_X + Shadow_Ox, Baseline_Y + Shadow_Oy),
                    Txt,
                    font=Font,
                    fill=Shadow_Rgba,
                    anchor="ls",
                    stroke_width=Stroke_W,
                    stroke_fill=Shadow_Rgba,
                )
            Word_Stroke_W = max(1, int(Stroke_W * 0.55)) if (Is_Active and Use_Word_Pill) else Stroke_W
            Draw.text(
                (Cur_X, Baseline_Y),
                Txt,
                font=Font,
                fill=Fill_Col,
                anchor="ls",
                stroke_width=Word_Stroke_W,
                stroke_fill=Stroke_Rgba,
            )
            Cur_X += Txt_W + Space_W
        Cur_Top += Ink_H + Line_Gap

    if Return_Rgba:
        return Canvas

    Bg_Patch = Image.new("RGBA", (Box_W, Box_H), (*Screen_Bg_Rgb, 255))
    Composed = Image.alpha_composite(Bg_Patch, Canvas).convert("RGB")
    return np.asarray(Composed, dtype=np.uint8)


def Compute_Box_Position(Output_W, Output_H, Box_W, Box_H, Resolution_Mode, Position_Name):
    Box_X = max(0, (Output_W - Box_W) // 2)
    if Resolution_Mode == "Auto (+Padding)" or Position_Name == "Center":
        Box_Y = max(0, (Output_H - Box_H) // 2)
    elif Position_Name == "Top":
        Box_Y = max(0, int(Output_H * 0.08))
    else:
        Margin_Bottom = int(Output_H * (0.14 if Output_H > Output_W else 0.08))
        Box_Y = max(0, Output_H - Box_H - Margin_Bottom)
    return Box_X, Box_Y


def Build_Timeline_Events(Chunks, Font, Source_W, Source_H, Style_Name, Position_Name, Font_Size, Settings):
    Raw_Events = []
    _, _, Use_Highlight = Get_Style_Flags(Style_Name)
    Resolution_Mode = Settings.get("Resolution_Mode", "Auto (+Padding)")
    Padding_Px = max(0, int(Settings.get("Padding_Px", 20)))

    if Resolution_Mode == "Custom (W × H)":
        Custom_W = max(128, int(Settings.get("Custom_Output_W", 1080)))
        Custom_H = max(64, int(Settings.get("Custom_Output_H", 320)))
        Max_Allowed_W = Custom_W - (Custom_W % 2)
        Max_Allowed_H = Custom_H - (Custom_H % 2)
    elif Resolution_Mode == "Full Source Video":
        Max_Allowed_W = Source_W
        Max_Allowed_H = Source_H
    else:
        Max_Allowed_W = 0
        Max_Allowed_H = 0

    for Ch in Chunks:
        Lines = Ch["Lines"]
        C_Words = Ch["Words"]
        C_Start = Ch["Start"]
        C_End = Ch["End"]

        if not Use_Highlight or len(C_Words) <= 1:
            Active = C_Words[0] if (Use_Highlight and C_Words) else None
            Patch = Render_Caption_Patch(
                Lines, Active, Font, Max_Allowed_W, Max_Allowed_H, Style_Name, Font_Size, Settings
            )
            Raw_Events.append((C_Start, C_End, Patch))
            continue

        for Idx, W in enumerate(C_Words):
            E_Start = C_Start if Idx == 0 else max(C_Start, W["Start"])
            E_End = C_End if Idx == len(C_Words) - 1 else min(C_End, max(E_Start + 0.02, C_Words[Idx + 1]["Start"]))
            if E_End <= E_Start:
                continue
            Patch = Render_Caption_Patch(
                Lines, W, Font, Max_Allowed_W, Max_Allowed_H, Style_Name, Font_Size, Settings
            )
            Raw_Events.append((E_Start, E_End, Patch))

    if not Raw_Events:
        Fallback_W = max(64, 2 * Padding_Px + 64)
        Fallback_H = max(64, 2 * Padding_Px + 64)
        return [], Fallback_W + (Fallback_W % 2), Fallback_H + (Fallback_H % 2)

    if Resolution_Mode == "Auto (+Padding)":
        Max_Patch_W = max(Ev[2].shape[1] for Ev in Raw_Events)
        Max_Patch_H = max(Ev[2].shape[0] for Ev in Raw_Events)
        Raw_Out_W = Max_Patch_W + 2 * Padding_Px
        Raw_Out_H = Max_Patch_H + 2 * Padding_Px
        Output_W = max(2, Raw_Out_W + (Raw_Out_W % 2))
        Output_H = max(2, Raw_Out_H + (Raw_Out_H % 2))
    elif Resolution_Mode == "Custom (W × H)":
        Output_W = max(2, Max_Allowed_W)
        Output_H = max(2, Max_Allowed_H)
    else:
        Output_W = max(2, Source_W - (Source_W % 2))
        Output_H = max(2, Source_H - (Source_H % 2))

    Positioned_Events = []
    for S, E, Patch in Raw_Events:
        Ph, Pw = Patch.shape[:2]
        X, Y = Compute_Box_Position(Output_W, Output_H, Pw, Ph, Resolution_Mode, Position_Name)
        Positioned_Events.append((S, E, X, Y, Patch))

    Positioned_Events.sort(key=lambda Item: Item[0])
    Cleaned = []
    for Ev in Positioned_Events:
        S, E, X, Y, P = Ev
        if Cleaned and S < Cleaned[-1][1]:
            S = Cleaned[-1][1]
        if E > S:
            Cleaned.append((S, E, X, Y, P))

    return Cleaned, Output_W, Output_H


def Build_Preview_Data(
    Sample_Text,
    Source_W,
    Source_H,
    Font_Path,
    Font_Variation,
    Settings,
    Active_Word_Index=0,
):
    Clean_Text = (Sample_Text or "").strip() or "Your Captions Look Like This Right Here"
    Font_Size, Loaded_Font, Max_Line_Px, Max_Words, Max_Lines = Compute_Font_Metrics(
        Font_Path, Font_Variation, Source_W, Source_H, Settings
    )
    Text_Case = Settings.get("Text_Case", "As Spoken (Original)")
    Dummy_Segments = [{"Start": 0.0, "End": 3.0, "Text": Clean_Text, "Words": []}]
    Chunks = Build_Caption_Chunks(
        Dummy_Segments,
        Loaded_Font,
        Max_Line_Px,
        Max_Words=max(Max_Words, 12),
        Max_Lines=Max_Lines,
        Text_Case=Text_Case,
    )
    if not Chunks:
        return None

    First_Chunk = Chunks[0]
    Words = First_Chunk["Words"]
    Safe_Idx = Active_Word_Index % max(1, len(Words))
    Active_Word_Obj = Words[Safe_Idx] if Words else None

    Style_Name = Settings.get("Style_Name", "Spoken Word Pill (No Outer Box)")
    Resolution_Mode = Settings.get("Resolution_Mode", "Auto (+Padding)")
    Custom_W = max(128, int(Settings.get("Custom_Output_W", 1080)))
    Custom_H = max(64, int(Settings.get("Custom_Output_H", 320)))
    Max_Box_W = (Custom_W - (Custom_W % 2)) if Resolution_Mode == "Custom (W × H)" else 0
    Max_Box_H = (Custom_H - (Custom_H % 2)) if Resolution_Mode == "Custom (W × H)" else 0

    Patch_Rgba = Render_Caption_Patch(
        First_Chunk["Lines"],
        Active_Word_Obj,
        Loaded_Font,
        Max_Box_W,
        Max_Box_H,
        Style_Name,
        Font_Size,
        Settings,
        Return_Rgba=True,
    )

    Padding_Px = max(0, int(Settings.get("Padding_Px", 20)))
    Patch_W, Patch_H = Patch_Rgba.size

    if Resolution_Mode == "Auto (+Padding)":
        Raw_W = Patch_W + 2 * Padding_Px
        Raw_H = Patch_H + 2 * Padding_Px
        Est_Out_W = max(2, Raw_W + (Raw_W % 2))
        Est_Out_H = max(2, Raw_H + (Raw_H % 2))
    elif Resolution_Mode == "Custom (W × H)":
        Est_Out_W = max(2, Custom_W - (Custom_W % 2))
        Est_Out_H = max(2, Custom_H - (Custom_H % 2))
    else:
        Est_Out_W = max(2, Source_W - (Source_W % 2))
        Est_Out_H = max(2, Source_H - (Source_H % 2))

    return {
        "Patch_Rgba": Patch_Rgba,
        "Patch_W": Patch_W,
        "Patch_H": Patch_H,
        "Est_Out_W": Est_Out_W,
        "Est_Out_H": Est_Out_H,
        "Word_Count": len(Words),
        "Active_Word": Words[Safe_Idx]["Word"] if Words else "",
        "Font_Size": Font_Size,
    }


def Render_Preview_Stage_Image(
    Preview_Data,
    Viewport_W,
    Viewport_H,
    Settings,
):
    Viewport_W = max(200, int(Viewport_W))
    Viewport_H = max(120, int(Viewport_H))

    Bg_Mode = Settings.get("Preview_Bg_Mode", "Black")
    if Bg_Mode == "Custom Color":
        Stage_Hex = Settings.get("Preview_Bg_Custom_Color", "#1E293B")
        Stage_Rgb = Hex_To_Rgb(Stage_Hex, (30, 41, 59))
    else:
        Stage_Hex = "#000000"
        Stage_Rgb = (0, 0, 0)

    Resolution_Mode = Settings.get("Resolution_Mode", "Auto (+Padding)")
    Position_Name = Settings.get("Position_Name", "Center")

    if Resolution_Mode == "Custom (W × H)" and Preview_Data is not None:
        Outer_Hex = Shift_Hex_Brightness(Stage_Hex, 14 if Stage_Rgb == (0, 0, 0) else -18)
        Outer_Rgb = Hex_To_Rgb(Outer_Hex, (14, 14, 18))
        Stage = Image.new("RGBA", (Viewport_W, Viewport_H), (*Outer_Rgb, 255))

        Est_W = max(2, Preview_Data["Est_Out_W"])
        Est_H = max(2, Preview_Data["Est_Out_H"])
        Patch_Rgba = Preview_Data["Patch_Rgba"]
        Patch_W, Patch_H = Patch_Rgba.size

        Frame_Canvas = Image.new("RGBA", (Est_W, Est_H), (*Stage_Rgb, 255))
        Px, Py = Compute_Box_Position(Est_W, Est_H, Patch_W, Patch_H, Resolution_Mode, Position_Name)
        Frame_Canvas.alpha_composite(Patch_Rgba, (Px, Py))

        Max_Fit_W = max(80, Viewport_W - 24)
        Max_Fit_H = max(60, Viewport_H - 24)
        Scale = min(Max_Fit_W / Est_W, Max_Fit_H / Est_H, 1.0)
        Disp_W = max(16, int(round(Est_W * Scale)))
        Disp_H = max(16, int(round(Est_H * Scale)))
        Scaled_Frame = Frame_Canvas.resize((Disp_W, Disp_H), Image.Resampling.LANCZOS)

        Ox = (Viewport_W - Disp_W) // 2
        Oy = (Viewport_H - Disp_H) // 2
        Stage.paste(Scaled_Frame, (Ox, Oy))

        Edge_Color = (255, 255, 255, 65) if sum(Stage_Rgb) < 380 else (15, 23, 42, 70)
        Draw = ImageDraw.Draw(Stage)
        Draw.rectangle([Ox, Oy, Ox + Disp_W - 1, Oy + Disp_H - 1], outline=Edge_Color, width=1)
        return Stage.convert("RGB")

    Stage = Image.new("RGBA", (Viewport_W, Viewport_H), (*Stage_Rgb, 255))
    if Preview_Data is None:
        return Stage.convert("RGB")

    Patch_Rgba = Preview_Data["Patch_Rgba"]
    Patch_W, Patch_H = Patch_Rgba.size

    Max_Fit_W = max(100, Viewport_W - 36)
    Max_Fit_H = max(60, Viewport_H - 36)
    Scale = min(Max_Fit_W / Patch_W, Max_Fit_H / Patch_H, 1.15)
    if abs(Scale - 1.0) > 0.02:
        Disp_W = max(16, int(round(Patch_W * Scale)))
        Disp_H = max(16, int(round(Patch_H * Scale)))
        Scaled_Patch = Patch_Rgba.resize((Disp_W, Disp_H), Image.Resampling.LANCZOS)
    else:
        Disp_W, Disp_H = Patch_W, Patch_H
        Scaled_Patch = Patch_Rgba

    Ox = (Viewport_W - Disp_W) // 2
    if Position_Name == "Top":
        Oy = max(14, int(Viewport_H * 0.12))
    elif Position_Name == "Bottom":
        Oy = max(14, Viewport_H - Disp_H - int(Viewport_H * 0.12))
    else:
        Oy = (Viewport_H - Disp_H) // 2

    Stage.alpha_composite(Scaled_Patch, (Ox, Oy))
    return Stage.convert("RGB")
