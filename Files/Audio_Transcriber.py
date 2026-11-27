import io
import os
import shutil
import stat
import subprocess
import threading
import time
from pathlib import Path

import numpy as np

from Files.App_Config import Allow_Model_Patterns, Model_Repo_Map


def Format_Bytes(Num_Bytes):
    if Num_Bytes >= 1024 ** 3:
        return f"{Num_Bytes / (1024 ** 3):.2f} GB"
    if Num_Bytes >= 1024 ** 2:
        return f"{Num_Bytes / (1024 ** 2):.1f} MB"
    if Num_Bytes >= 1024:
        return f"{Num_Bytes / 1024:.0f} KB"
    return f"{Num_Bytes} B"


def Get_Hub_Cache_Dir():
    return Path(
        os.environ.get("HF_HUB_CACHE")
        or (Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub")
    )


def Get_Model_Repo_Id(Model_Name):
    return Model_Repo_Map.get(Model_Name, f"Systran/faster-whisper-{Model_Name}")


def Get_Model_Cache_Dir(Model_Name):
    Repo_Id = Get_Model_Repo_Id(Model_Name)
    return Get_Hub_Cache_Dir() / f"models--{Repo_Id.replace('/', '--')}"


def _Dir_Size_Bytes(Dir_Path):
    Total = 0
    for Root_Path, _, Files in os.walk(Dir_Path):
        for F_Name in Files:
            Fp = Path(Root_Path) / F_Name
            try:
                if Fp.is_file() and not Fp.is_symlink():
                    Total += Fp.stat().st_size
            except OSError:
                pass
    return Total


def Is_Model_Cached(Model_Name):
    Cache_Dir = Get_Model_Cache_Dir(Model_Name)
    Snaps = Cache_Dir / "snapshots"
    if Snaps.is_dir():
        for Snap in Snaps.iterdir():
            if (Snap / "model.bin").is_file() or (Snap / "model.bin").is_symlink():
                return True
    try:
        import faster_whisper

        faster_whisper.download_model(Model_Name, local_files_only=True)
        return True
    except Exception:
        return False


def Get_Model_Status(Model_Name):
    Cache_Dir = Get_Model_Cache_Dir(Model_Name)
    Cached = Is_Model_Cached(Model_Name)
    if Cached and Cache_Dir.is_dir():
        Size_Bytes = _Dir_Size_Bytes(Cache_Dir)
        return {
            "Cached": True,
            "Size_Bytes": Size_Bytes,
            "Size_Text": Format_Bytes(Size_Bytes),
        }
    return {
        "Cached": False,
        "Size_Bytes": 0,
        "Size_Text": "Not Downloaded",
    }


def _Remove_Readonly_Handler(Func, Path_Str, _):
    try:
        os.chmod(Path_Str, stat.S_IWRITE)
        Func(Path_Str)
    except Exception:
        pass


def Delete_Cached_Model(Model_Name):
    Cache_Dir = Get_Model_Cache_Dir(Model_Name)
    if Cache_Dir.is_dir():
        shutil.rmtree(Cache_Dir, onerror=_Remove_Readonly_Handler)
        return True
    return False


def Ensure_Model_Downloaded(Model_Name, Status_Cb=None, Progress_Cb=None, Log_Cb=None, Cancel_Event=None):
    import faster_whisper
    import faster_whisper.utils as Fw_Utils
    import huggingface_hub
    from tqdm import tqdm

    try:
        return faster_whisper.download_model(Model_Name, local_files_only=True)
    except Exception:
        pass

    Repo_Id = Fw_Utils._MODELS.get(Model_Name, Get_Model_Repo_Id(Model_Name))
    if Log_Cb:
        Log_Cb(f"Downloading Model '{Model_Name}' From {Repo_Id} ...")
    if Status_Cb:
        Status_Cb(f"Preparing Download For '{Model_Name}' ...")
    if Progress_Cb:
        Progress_Cb(0.0)

    State = {"Start": time.time(), "Last_Ui": 0.0, "Max_N": 0, "Lock": threading.Lock()}

    class Gui_Download_Tqdm(tqdm):
        def __init__(self, *args, **kwargs):
            self._Is_Bytes = kwargs.get("unit") == "B"
            self._Bar_Name = kwargs.pop("name", "")
            kwargs.pop("log_level", None)
            kwargs["disable"] = False
            kwargs["file"] = io.StringIO()
            super().__init__(*args, **kwargs)

        def _Emit(self, Force=False):
            if Cancel_Event and Cancel_Event.is_set():
                raise KeyboardInterrupt("Cancelled By User")
            if not self._Is_Bytes:
                return
            if self._Bar_Name and self._Bar_Name not in (
                "huggingface_hub.snapshot_download",
                "huggingface_hub.snapshot_download.transfer",
            ):
                return
            Total = self.total or 0
            if Total <= 0:
                return
            Now = time.time()
            with State["Lock"]:
                if self.n < State["Max_N"] and not Force:
                    return
                if self.n > State["Max_N"]:
                    State["Max_N"] = self.n
                if not Force and (Now - State["Last_Ui"]) < 0.12:
                    return
                State["Last_Ui"] = Now
                Cur_N = max(self.n, State["Max_N"])
            Pct = min(100.0, max(0.0, (Cur_N / Total) * 100.0))
            Elapsed = max(0.05, Now - State["Start"])
            Speed = (Cur_N / Elapsed) / (1024 ** 2)
            if Progress_Cb:
                Progress_Cb(Pct)
            if Status_Cb:
                Status_Cb(
                    f"Downloading '{Model_Name}': {Format_Bytes(Cur_N)} / {Format_Bytes(Total)} ({Pct:.0f}% • {Speed:.1f} MB/s)"
                )

        def update(self, n=1):
            Res = super().update(n)
            self._Emit()
            return Res

        def refresh(self, *args, **kwargs):
            Res = super().refresh(*args, **kwargs)
            self._Emit()
            return Res

        def close(self):
            try:
                if self._Is_Bytes and (self.total or 0) > 0:
                    self._Emit(Force=True)
            except Exception:
                pass
            super().close()

    Model_Dir = huggingface_hub.snapshot_download(
        Repo_Id,
        allow_patterns=Allow_Model_Patterns,
        tqdm_class=Gui_Download_Tqdm,
    )
    if Log_Cb:
        Log_Cb(f"Model '{Model_Name}' Download Complete.")
    return Model_Dir


def Load_Audio_16k(Audio_Path):
    import imageio_ffmpeg

    Cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-nostdin",
        "-threads",
        "0",
        "-i",
        Audio_Path,
        "-f",
        "s16le",
        "-ac",
        "1",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "16000",
        "-",
    ]
    Res = subprocess.run(Cmd, capture_output=True, check=True)
    return np.frombuffer(Res.stdout, np.int16).astype(np.float32) / 32768.0


def Run_Transcription(Model, Audio_Data, Duration, Vad_Filter, Status_Cb=None, Progress_Cb=None, Cancel_Event=None):
    Seg_Iter, _ = Model.transcribe(
        Audio_Data,
        language="en",
        task="transcribe",
        word_timestamps=True,
        vad_filter=Vad_Filter,
        initial_prompt="Clear English speech with proper punctuation and capitalization.",
    )
    Segments = []
    for Seg in Seg_Iter:
        if Cancel_Event and Cancel_Event.is_set():
            raise KeyboardInterrupt("Cancelled By User")
        Words = [{"Word": W.word, "Start": float(W.start), "End": float(W.end)} for W in (Seg.words or [])]
        Segments.append({
            "Start": float(Seg.start),
            "End": float(Seg.end),
            "Text": Seg.text,
            "Words": Words,
        })
        if Duration > 0:
            Pct = min(100.0, max(0.0, (float(Seg.end) / Duration) * 100.0))
            if Progress_Cb:
                Progress_Cb(25.0 + Pct * 0.30)
            if Status_Cb:
                Status_Cb(f"Transcribing English Speech ... {Pct:.0f}%")
    return Segments


def Apply_Text_Case(Token, Text_Case):
    if Text_Case == "Title Case":
        return Token.title()
    if Text_Case == "Upper Case":
        return Token.upper()
    if Text_Case == "Lower Case":
        return Token.lower()
    return Token


def Extract_Word_List(Segments, Text_Case="As Spoken (Original)"):
    Words = []
    for Seg in Segments:
        Seg_Words = Seg.get("Words") or []
        if Seg_Words:
            for W in Seg_Words:
                Token = str(W.get("Word", "")).strip()
                if not Token:
                    continue
                Token = Apply_Text_Case(Token, Text_Case)
                Ws = float(W.get("Start", Seg["Start"]))
                We = float(W.get("End", Seg["End"]))
                if We < Ws:
                    We = Ws + 0.05
                Words.append({"Word": Token, "Start": Ws, "End": We})
        else:
            Raw_Tokens = str(Seg.get("Text", "")).strip().split()
            if not Raw_Tokens:
                continue
            S0 = float(Seg["Start"])
            S1 = max(float(Seg["End"]), S0 + 0.1)
            Step = (S1 - S0) / len(Raw_Tokens)
            for Idx, Token in enumerate(Raw_Tokens):
                Token = Apply_Text_Case(Token, Text_Case)
                Words.append({
                    "Word": Token,
                    "Start": S0 + Idx * Step,
                    "End": S0 + (Idx + 1) * Step,
                })
    return Words


def _Format_Srt_Time(Seconds):
    Ms_Total = max(0, int(round(Seconds * 1000)))
    Hours, Rem = divmod(Ms_Total, 3600000)
    Minutes, Rem = divmod(Rem, 60000)
    Secs, Ms = divmod(Rem, 1000)
    return f"{Hours:02d}:{Minutes:02d}:{Secs:02d},{Ms:03d}"


def Write_Srt_And_Txt(Chunks, Srt_Path, Txt_Path):
    Srt_Lines = []
    Txt_Lines = []
    for Idx, Ch in enumerate(Chunks, start=1):
        Block_Text = " ".join(W["Word"] for W in Ch["Words"]).strip()
        if not Block_Text:
            continue
        Srt_Lines.append(f"{Idx}\n{_Format_Srt_Time(Ch['Start'])} --> {_Format_Srt_Time(Ch['End'])}\n{Block_Text}\n")
        Txt_Lines.append(Block_Text)

    with open(Srt_Path, "w", encoding="utf-8") as Srt_File:
        Srt_File.write("\n".join(Srt_Lines))
    with open(Txt_Path, "w", encoding="utf-8") as Txt_File:
        Txt_File.write("\n".join(Txt_Lines))
