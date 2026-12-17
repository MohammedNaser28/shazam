import os
import shutil
import subprocess
import sys
import tempfile
import wave
import numpy as np

try:
    from scipy.io import wavfile
except ImportError:
    wavfile = None

try:
    from pydub import AudioSegment
except ImportError:
    AudioSegment = None

#
# file by Akhatab
#

SUPPORTED_EXTENSIONS = (".wav", ".mp3")
_EXTRA_FFMPEG_EXTENSIONS = (".m4a", ".flac", ".ogg")


def _find_ffmpeg() -> str | None:
    exe_name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.extend([
            os.path.join(meipass, "bin", exe_name),
            os.path.join(meipass, exe_name),
        ])
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        candidates.extend([
            os.path.join(exe_dir, "bin", exe_name),
            os.path.join(exe_dir, exe_name),
        ])
    for path in candidates:
        if os.path.isfile(path):
            return path
    which = shutil.which("ffmpeg")
    if which:
        return which
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.isfile(exe):
            return exe
    except Exception:
        pass
    return None


def _convert_with_ffmpeg(src_path: str, wav_path: str) -> None:
    ffmpeg = _find_ffmpeg()
    if ffmpeg is None:
        raise RuntimeError(
            "Cannot decode non-WAV audio: neither pydub nor ffmpeg is available."
        )
    run_kwargs = {
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt":
        run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    res = subprocess.run(
        [ffmpeg, "-v", "error", "-i", src_path, "-y", wav_path],
        **run_kwargs,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg failed converting {src_path}: {res.stderr.strip()}")


def _read_wav_stdlib(wav_path: str) -> tuple[int, np.ndarray]:
    with wave.open(wav_path, "rb") as w:
        n_channels = w.getnchannels()
        sampwidth = w.getsampwidth()
        sample_rate = w.getframerate()
        raw = w.readframes(w.getnframes())

    if sampwidth == 1:
        data = np.frombuffer(raw, dtype=np.uint8)
    elif sampwidth == 2:
        data = np.frombuffer(raw, dtype="<i2")
    elif sampwidth == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        padded = np.zeros((b.shape[0], 4), dtype=np.uint8)
        padded[:, 1:4] = b
        data = padded.view("<i4").ravel() >> 8
    elif sampwidth == 4:
        data = np.frombuffer(raw, dtype="<i4")
    else:
        raise ValueError(f"Unsupported WAV sample width: {sampwidth} bytes")

    if n_channels > 1:
        data = data.reshape(-1, n_channels)
    return int(sample_rate), data


def convert_mp3_to_wav(mp3_path: str,  wav_path: str | None = None, wav_dir: str | None = None, overwrite: bool = False,) -> str:
#✨notes for syntax here ya shabab:
#This is Python's union type syntax 👉 wav_path: str | None = None
#written in type hints: the expected data type of a variable, function parameter, or return value
 
 
# Converts an MP3 file to WAV format and returns the resulting WAV file path.

# Arguments:
#     mp3_path: Path to the source .mp3 file.
#     wav_path: Explicit output .wav path. If None, derived from mp3_path.
#     wav_dir: Optional directory to store converted .wav files (used if wav_path is None).
#     overwrite: If False and the target .wav already exists, skips re-conversion.
    
    if not os.path.isfile(mp3_path):
        raise FileNotFoundError(f"MP3 file not found: {mp3_path}")

    if wav_path is None:
        base_name = os.path.splitext(os.path.basename(mp3_path))[0] + ".wav"
        target_dir = wav_dir if wav_dir is not None else os.path.dirname(mp3_path)
        if target_dir:
            os.makedirs(target_dir, exist_ok=True)
        wav_path = os.path.join(target_dir, base_name)

    if overwrite or not os.path.isfile(wav_path):
        if AudioSegment is not None:
            audio = AudioSegment.from_mp3(mp3_path)
            audio.export(wav_path, format="wav")
        else:
            _convert_with_ffmpeg(mp3_path, wav_path)

    return wav_path


def load_wav(wav_path: str) -> tuple[int, np.ndarray]:
    
#   Reads a .wav file and returns (sample_rate, raw_samples).
    
    if not os.path.isfile(wav_path):
        raise FileNotFoundError(f"WAV file not found: {wav_path}")

    if wavfile is not None:
        sample_rate, data = wavfile.read(wav_path)
        return int(sample_rate), data

    try:
        return _read_wav_stdlib(wav_path)
    except wave.Error:
        with tempfile.TemporaryDirectory(prefix="shazam_wav_pcm_") as tmp_dir:
            pcm_path = os.path.join(tmp_dir, "pcm16.wav")
            _convert_with_ffmpeg(wav_path, pcm_path)
            return _read_wav_stdlib(pcm_path)


def load_audio(file_path: str,wav_dir: str | None = None,overwrite: bool = False,) -> tuple[int, np.ndarray]:
    
    # Loads an audio file (.wav or .mp3).
    # If the file is .mp3, converts it to .wav first, then loads the .wav file.

    # Returns:
    #     (sample_rate, raw_samples)
    
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"Audio file not found: {file_path}")

    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".mp3":
        wav_path = convert_mp3_to_wav(file_path, wav_dir=wav_dir, overwrite=overwrite)
    elif ext in _EXTRA_FFMPEG_EXTENSIONS:
        base_name = os.path.splitext(os.path.basename(file_path))[0] + ".wav"
        target_dir = wav_dir if wav_dir is not None else os.path.dirname(file_path)
        if target_dir:
            os.makedirs(target_dir, exist_ok=True)
        wav_path = os.path.join(target_dir, base_name)
        if overwrite or not os.path.isfile(wav_path):
            _convert_with_ffmpeg(file_path, wav_path)
    elif ext == ".wav":
        wav_path = file_path
    else:
        raise ValueError(
            f"Unsupported format '{ext}'. Supported formats: {SUPPORTED_EXTENSIONS}"
        )

    return load_wav(wav_path)


def convert_folder_mp3_to_wav(
    input_dir: str,
    output_dir: str | None = None,
    overwrite: bool = False,
) -> list[str]:
   
   # Batch-converts all .mp3 files in `input_dir` into .wav files.
   # Returns a list of generated .wav file paths.
   
    if not os.path.isdir(input_dir):
        raise NotADirectoryError(f"Directory not found: {input_dir}")

    wav_paths = []
    for fname in sorted(os.listdir(input_dir)):
        if fname.lower().endswith(".mp3"):
            mp3_path = os.path.join(input_dir, fname)
            wav_path = convert_mp3_to_wav(
                mp3_path, wav_dir=output_dir, overwrite=overwrite
            )
            wav_paths.append(wav_path)

    return wav_paths


# Quick test example:
    
if __name__ == "__main__":
    # sr, raw = load_audio("Atomic Atlas - Kaino.mp3", wav_dir="converted_wavs")
    # print(f"Loaded sample_rate={sr}, shape={raw.shape}, dtype={raw.dtype}")    
    pass 
# pass : is  A no-op placeholder so Python doesn't throw an IndentationError while the block is empty.
