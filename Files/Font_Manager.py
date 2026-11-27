import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from Files.App_Config import Font_Catalog


_Loaded_Font_Cache = {}


def Get_Custom_Fonts_Dir():
    Custom_Dir = Path(__file__).resolve().parent / "Custom_Fonts"
    Custom_Dir.mkdir(parents=True, exist_ok=True)
    return Custom_Dir


def Get_Font_Search_Dirs():
    return [
        Get_Custom_Fonts_Dir(),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts",
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
        Path("/usr/share/fonts"),
        Path("/System/Library/Fonts"),
    ]


def Find_Font_Path(File_Name):
    if not File_Name:
        return None
    Direct = Path(File_Name)
    if Direct.is_file():
        return str(Direct)
    for Search_Dir in Get_Font_Search_Dirs():
        if not str(Search_Dir):
            continue
        Candidate = Search_Dir / File_Name
        if Candidate.is_file():
            return str(Candidate)
    return None


def _Can_Load_Font(Font_Path, Variation=None):
    try:
        Loaded = ImageFont.truetype(Font_Path, 24)
        if Variation:
            try:
                Loaded.set_variation_by_name(Variation)
            except Exception:
                return False
        return True
    except Exception:
        return False


def Get_Available_Fonts(Custom_Font_Path=""):
    Found = []
    Seen_Keys = set()

    if Custom_Font_Path and Path(Custom_Font_Path).is_file():
        if _Can_Load_Font(Custom_Font_Path, None):
            Stem_Title = Path(Custom_Font_Path).stem.replace("_", " ").replace("-", " ").title()
            Label = f"{Stem_Title} (Custom)"
            Resolved = str(Path(Custom_Font_Path).resolve())
            Found.append((Label, Resolved, None, "Custom"))
            Seen_Keys.add((Resolved.lower(), ""))

    Custom_Dir = Get_Custom_Fonts_Dir()
    if Custom_Dir.is_dir():
        for Font_File in sorted(Custom_Dir.iterdir()):
            if Font_File.suffix.lower() in (".ttf", ".otf", ".ttc"):
                Resolved = str(Font_File.resolve())
                if (Resolved.lower(), "") not in Seen_Keys and _Can_Load_Font(Resolved, None):
                    Label = Font_File.stem.replace("_", " ").replace("-", " ").title()
                    Found.append((Label, Resolved, None, "Custom"))
                    Seen_Keys.add((Resolved.lower(), ""))

    for Label, File_Name, Variation, Category in Font_Catalog:
        Font_Path = Find_Font_Path(File_Name)
        if not Font_Path:
            continue
        Resolved = str(Path(Font_Path).resolve())
        Var_Key = Variation or ""
        if (Resolved.lower(), Var_Key) in Seen_Keys:
            continue
        Found.append((Label, Resolved, Variation, Category))
        Seen_Keys.add((Resolved.lower(), Var_Key))

    if not Found:
        Found.append(("Default Font", "", None, "Clean Sans"))
    return Found


def Load_Font(Font_Path, Size, Variation=None):
    Safe_Size = max(8, int(Size))
    Cache_Key = (Font_Path or "", Safe_Size, Variation or "")
    if Cache_Key in _Loaded_Font_Cache:
        return _Loaded_Font_Cache[Cache_Key]

    Result_Font = None
    if Font_Path:
        try:
            Font_Obj = ImageFont.truetype(Font_Path, Safe_Size)
            if Variation:
                try:
                    Font_Obj.set_variation_by_name(Variation)
                except Exception:
                    pass
            Result_Font = Font_Obj
        except OSError:
            pass

    if Result_Font is None:
        for _, File_Name, Var_Name, _ in Font_Catalog:
            Fallback_Path = Find_Font_Path(File_Name)
            if Fallback_Path:
                try:
                    Font_Obj = ImageFont.truetype(Fallback_Path, Safe_Size)
                    if Var_Name:
                        try:
                            Font_Obj.set_variation_by_name(Var_Name)
                        except Exception:
                            pass
                    Result_Font = Font_Obj
                    break
                except OSError:
                    pass

    if Result_Font is None:
        Result_Font = ImageFont.load_default()

    _Loaded_Font_Cache[Cache_Key] = Result_Font
    return Result_Font


def Render_Font_Preview_Pil(
    Font_Path,
    Variation=None,
    Sample_Text="Quick Fox Caption AaBb",
    Width=230,
    Height=34,
    Text_Color=(248, 250, 252, 255),
    Bg_Color=(17, 24, 39, 255),
):
    Canvas = Image.new("RGBA", (Width, Height), Bg_Color)
    Draw = ImageDraw.Draw(Canvas)

    Chosen_Font = Load_Font(Font_Path, max(12, int(Height * 0.56)), Variation)
    for Trial_Size in range(max(12, int(Height * 0.62)), 10, -2):
        Candidate = Load_Font(Font_Path, Trial_Size, Variation)
        Bbox = Draw.textbbox((0, 0), Sample_Text, font=Candidate)
        Text_W = Bbox[2] - Bbox[0]
        Text_H = Bbox[3] - Bbox[1]
        if Text_W <= Width - 12 and Text_H <= Height - 8:
            Chosen_Font = Candidate
            break

    Bbox = Draw.textbbox((0, 0), Sample_Text, font=Chosen_Font)
    Text_W = Bbox[2] - Bbox[0]
    Text_H = Bbox[3] - Bbox[1]
    X_Pos = 6 - Bbox[0]
    Y_Pos = (Height - Text_H) / 2.0 - Bbox[1]
    if Text_W > Width - 10:
        X_Pos = 4 - Bbox[0]

    Draw.text((X_Pos, Y_Pos), Sample_Text, font=Chosen_Font, fill=Text_Color)
    return Canvas.convert("RGB")
