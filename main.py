import sys

from Files.Requirements_Installer import Ensure_Ffmpeg_In_Path, Ensure_Requirements_With_Gui

Ensure_Requirements_With_Gui(Use_Gui=(len(sys.argv) <= 1))
Ensure_Ffmpeg_In_Path()

from Files import Load_Settings, Process_Video, Run_Gui
from Files.App_Config import Position_Options, Style_Options
from Files.Font_Manager import Get_Available_Fonts


def Main():
    if len(sys.argv) > 1:
        Video_Path = sys.argv[1].strip().strip('"').strip("'")
        Settings = Load_Settings()
        Model_Name = sys.argv[2] if len(sys.argv) > 2 else Settings.get("Model_Name", "small")
        Fonts = Get_Available_Fonts(Settings.get("Custom_Font_Path", ""))
        Saved_Label = Settings.get("Font_Label", Fonts[0][0])
        Font_Path, Font_Var = next(
            ((F[1], F[2]) for F in Fonts if F[0] == Saved_Label),
            (Fonts[0][1], Fonts[0][2]),
        )
        Process_Video(
            Video_Path=Video_Path,
            Model_Name=Model_Name,
            Font_Path=Font_Path,
            Font_Variation=Font_Var,
            Style_Name=Settings.get("Style_Name", Style_Options[0]),
            Position_Name=Settings.get("Position_Name", Position_Options[0]),
            Settings=Settings,
        )
    else:
        Run_Gui()


if __name__ == "__main__":
    Main()
