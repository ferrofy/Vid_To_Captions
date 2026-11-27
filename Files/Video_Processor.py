import bisect
import os
import tempfile
from pathlib import Path

import numpy as np

from Files.Audio_Transcriber import (
    Ensure_Model_Downloaded,
    Load_Audio_16k,
    Run_Transcription,
    Write_Srt_And_Txt,
)
from Files.Caption_Renderer import (
    Build_Caption_Chunks,
    Build_Timeline_Events,
    Compute_Font_Metrics,
)
from Files.Settings_Manager import Hex_To_Rgb, Validate_Settings


def Make_Greenscreen_Clip(Events, Output_W, Output_H, Duration, Fps, Screen_Bg_Rgb):
    from moviepy.editor import VideoClip

    Base_Green = np.full((Output_H, Output_W, 3), Screen_Bg_Rgb, dtype=np.uint8)
    Starts = [Ev[0] for Ev in Events]

    def _Make_Frame(T):
        Frame = Base_Green.copy()
        Idx = bisect.bisect_right(Starts, T) - 1
        if Idx >= 0:
            S, E, X, Y, Patch = Events[Idx]
            if S <= T < E:
                Ph, Pw = Patch.shape[:2]
                Frame[Y:Y + Ph, X:X + Pw] = Patch
        return Frame

    return VideoClip(_Make_Frame, duration=Duration).set_fps(Fps)


def Inspect_Video_Metadata(Video_Path):
    from moviepy.editor import VideoFileClip

    Vc = VideoFileClip(str(Video_Path))
    try:
        Raw_W, Raw_H = Vc.size
        Video_W = max(2, int(Raw_W) - (int(Raw_W) % 2))
        Video_H = max(2, int(Raw_H) - (int(Raw_H) % 2))
        Duration = float(Vc.duration or 0.0)
        Fps = float(Vc.fps) if Vc.fps and 1.0 <= float(Vc.fps) <= 60.0 else 30.0
        Has_Audio = Vc.audio is not None
        return {
            "Width": Video_W,
            "Height": Video_H,
            "Duration": Duration,
            "Fps": Fps,
            "Has_Audio": Has_Audio,
        }
    finally:
        Vc.close()


def Resolve_Output_Folder(Video_Path, Settings):
    Vid_Path_Obj = Path(Video_Path).resolve()
    Vid_Name = Vid_Path_Obj.stem
    Custom_Base = str(Settings.get("Output_Folder", "") or "").strip()
    Base_Dir = Path(Custom_Base).expanduser() if Custom_Base else Vid_Path_Obj.parent
    Out_Folder = Base_Dir / f"{Vid_Name}_Captions"
    Out_Folder.mkdir(parents=True, exist_ok=True)
    return Out_Folder, Vid_Name


def Process_Video(
    Video_Path,
    Model_Name,
    Font_Path,
    Font_Variation,
    Style_Name,
    Position_Name,
    Settings=None,
    Log_Cb=None,
    Status_Cb=None,
    Progress_Cb=None,
    Cancel_Event=None,
):
    import ctranslate2
    import proglog
    from faster_whisper import WhisperModel
    from moviepy.editor import AudioFileClip, VideoFileClip

    class _Gui_Progress_Logger(proglog.ProgressBarLogger):
        def __init__(self, On_Progress=None, Cancel_Ev=None):
            super().__init__()
            self.On_Progress = On_Progress
            self.Cancel_Ev = Cancel_Ev

        def bars_callback(self, bar, attr, value, old_value=None):
            if self.Cancel_Ev and self.Cancel_Ev.is_set():
                raise KeyboardInterrupt("Cancelled By User")
            if self.On_Progress and bar == "t":
                Total = self.bars[bar].get("total") or 1
                Pct = min(100.0, max(0.0, (value / Total) * 100.0))
                self.On_Progress(Pct)

    Active_Settings = Validate_Settings(Settings or {})

    def Log(Msg):
        if Log_Cb:
            Log_Cb(Msg)
        else:
            print(Msg)

    def Set_Status(Msg, Pct=None):
        if Status_Cb:
            Status_Cb(Msg)
        if Pct is not None and Progress_Cb:
            Progress_Cb(Pct)

    Resolved_Video_Path = str(Path(Video_Path).resolve())
    if not os.path.isfile(Resolved_Video_Path):
        raise FileNotFoundError(f"Video File Not Found: {Resolved_Video_Path}")

    Out_Folder, Vid_Name = Resolve_Output_Folder(Resolved_Video_Path, Active_Settings)
    Out_Video = str(Out_Folder / f"{Vid_Name}_GreenScreen.mp4")
    Out_Audio = str(Out_Folder / f"{Vid_Name}_Audio.wav")
    Out_Srt = str(Out_Folder / f"{Vid_Name}.srt")
    Out_Txt = str(Out_Folder / f"{Vid_Name}.txt")

    Set_Status("Inspecting Video ...", 4)
    Vc = VideoFileClip(Resolved_Video_Path)
    try:
        if Vc.audio is None:
            raise ValueError("Selected Video Has No Audio Track.")
        Raw_W, Raw_H = Vc.size
        Source_W = max(2, int(Raw_W) - (int(Raw_W) % 2))
        Source_H = max(2, int(Raw_H) - (int(Raw_H) % 2))
        Duration = float(Vc.duration)
        Fps = float(Vc.fps) if Vc.fps and 1.0 <= float(Vc.fps) <= 60.0 else 30.0

        Log(f"Source  : {Path(Resolved_Video_Path).name} ({Source_W}x{Source_H}, {Fps:.2f} Fps, {Duration:.2f}s)")
        Log(f"Output  : {Out_Folder}")

        Set_Status("Extracting Audio ...", 10)
        Log("Extracting Audio ...")
        Vc.audio.write_audiofile(
            Out_Audio,
            fps=44100,
            nbytes=2,
            codec="pcm_s16le",
            logger=None,
        )
    finally:
        Vc.close()

    if Cancel_Event and Cancel_Event.is_set():
        raise KeyboardInterrupt("Cancelled By User")

    Model_Dir = Ensure_Model_Downloaded(
        Model_Name,
        Status_Cb=Status_Cb,
        Progress_Cb=Progress_Cb,
        Log_Cb=Log_Cb,
        Cancel_Event=Cancel_Event,
    )

    if Cancel_Event and Cancel_Event.is_set():
        raise KeyboardInterrupt("Cancelled By User")

    Has_Cuda = ctranslate2.get_cuda_device_count() > 0
    Device = "cuda" if Has_Cuda else "cpu"
    Compute_Type = "float16" if Has_Cuda else "int8"

    Set_Status(f"Loading '{Model_Name}' ({Compute_Type.upper()}) ...", 18)
    Log(f"Loading Model '{Model_Name}' On {Device.upper()} ({Compute_Type}) ...")
    Model = WhisperModel(
        Model_Dir,
        device=Device,
        compute_type=Compute_Type,
        cpu_threads=os.cpu_count() or 4,
    )

    if Cancel_Event and Cancel_Event.is_set():
        raise KeyboardInterrupt("Cancelled By User")

    Set_Status("Transcribing English Speech ... 0%", 25)
    Log("Transcribing Audio (English) ...")
    Audio_Data = Load_Audio_16k(Out_Audio)
    Segments = Run_Transcription(
        Model,
        Audio_Data,
        Duration,
        Vad_Filter=True,
        Status_Cb=Status_Cb,
        Progress_Cb=Progress_Cb,
        Cancel_Event=Cancel_Event,
    )
    if not Segments:
        Segments = Run_Transcription(
            Model,
            Audio_Data,
            Duration,
            Vad_Filter=False,
            Status_Cb=Status_Cb,
            Progress_Cb=Progress_Cb,
            Cancel_Event=Cancel_Event,
        )
    del Model
    del Audio_Data

    if not Segments:
        raise ValueError("No English Speech Detected In This Video.")

    Font_Size, Loaded_Font, Max_Line_Px, Max_Words, Max_Lines = Compute_Font_Metrics(
        Font_Path, Font_Variation, Source_W, Source_H, Active_Settings
    )
    Text_Case = Active_Settings.get("Text_Case", "As Spoken (Original)")

    Chunks = Build_Caption_Chunks(
        Segments,
        Loaded_Font,
        Max_Line_Px,
        Max_Words=Max_Words,
        Max_Lines=Max_Lines,
        Text_Case=Text_Case,
    )
    if not Chunks:
        raise ValueError("No Caption Text Could Be Generated.")

    if Active_Settings.get("Export_Srt_File", True):
        Write_Srt_And_Txt(Chunks, Out_Srt, Out_Txt)
        Log(f"Saved Subtitles: {Path(Out_Srt).name}, {Path(Out_Txt).name}")

    Log(f"{len(Chunks)} Caption Block(s) Created:")
    for Ch in Chunks[:6]:
        Txt = " ".join(W["Word"] for W in Ch["Words"])
        Log(f"  [{Ch['Start']:5.1f}s -> {Ch['End']:5.1f}s]  {Txt}")
    if len(Chunks) > 6:
        Log(f"  ... And {len(Chunks) - 6} More")

    Set_Status("Pre-Rendering Styled Captions ...", 56)
    Events, Output_W, Output_H = Build_Timeline_Events(
        Chunks,
        Loaded_Font,
        Source_W,
        Source_H,
        Style_Name,
        Position_Name,
        Font_Size,
        Active_Settings,
    )

    Source_Pixels = max(1, Source_W * Source_H)
    Output_Pixels = Output_W * Output_H
    Saved_Pct = max(0.0, (1.0 - (Output_Pixels / Source_Pixels)) * 100.0)
    Res_Mode = Active_Settings.get("Resolution_Mode", "Auto (+Padding)")
    Padding_Px = Active_Settings.get("Padding_Px", 20)
    if Res_Mode == "Auto (+Padding)":
        Log(f"Output Canvas  : {Output_W}x{Output_H} (+{Padding_Px}px Padding, {Saved_Pct:.1f}% Fewer Pixels)")
    elif Res_Mode == "Custom (W × H)":
        Log(f"Output Canvas  : {Output_W}x{Output_H} (Custom W × H)")
    else:
        Log(f"Output Canvas  : {Output_W}x{Output_H} (Full Source Resolution)")

    Screen_Bg_Rgb = Hex_To_Rgb(Active_Settings.get("Screen_Bg_Color", "#00FF00"), (0, 255, 0))

    Gs_Clip = None
    Audio_Clip = None
    with tempfile.TemporaryDirectory() as Tmp_Dir:
        Tmp_Aac = os.path.join(Tmp_Dir, "Temp_Audio.m4a")
        try:
            Set_Status(f"Rendering {Output_W}x{Output_H} Video ... 0%", 60)
            Log(f"Rendering {Output_W}x{Output_H} Green-Screen Video + Audio ...")
            Gs_Clip = Make_Greenscreen_Clip(Events, Output_W, Output_H, Duration, Fps, Screen_Bg_Rgb)
            Audio_Clip = AudioFileClip(Out_Audio)
            Safe_Audio_End = min(float(Audio_Clip.duration), Duration)
            if Safe_Audio_End > 0:
                Audio_Clip = Audio_Clip.subclip(0, Safe_Audio_End)
                Gs_Clip = Gs_Clip.set_audio(Audio_Clip)

            def _Render_Pct(Pct):
                if Progress_Cb:
                    Progress_Cb(60.0 + (Pct * 0.40))
                if Status_Cb:
                    Status_Cb(f"Encoding {Output_W}x{Output_H} Video ... {Pct:.0f}%")

            Logger = _Gui_Progress_Logger(On_Progress=_Render_Pct, Cancel_Ev=Cancel_Event)
            Gs_Clip.write_videofile(
                Out_Video,
                fps=Fps,
                codec="libx264",
                audio_codec="aac",
                audio_bitrate="192k",
                preset="fast",
                temp_audiofile=Tmp_Aac,
                remove_temp=True,
                ffmpeg_params=["-crf", "18", "-pix_fmt", "yuv420p"],
                logger=Logger,
            )
        finally:
            if Gs_Clip is not None:
                try:
                    Gs_Clip.close()
                except Exception:
                    pass
            if Audio_Clip is not None:
                try:
                    Audio_Clip.close()
                except Exception:
                    pass

    Set_Status("Completed!", 100)
    Log(f"Done! Saved To: {Out_Folder}")
    Log(f"  - {Path(Out_Video).name} ({Output_W}x{Output_H})")
    Log(f"  - {Path(Out_Audio).name}")
    return str(Out_Folder), Out_Video, Out_Audio, (Output_W, Output_H)
