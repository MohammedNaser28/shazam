import os
import numpy as np
from scipy.io import wavfile
from pydub import AudioSegment

#
# file by Akhatab
#

SUPPORTED_EXTENSIONS = (".wav", ".mp3")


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
        audio = AudioSegment.from_mp3(mp3_path)
        audio.export(wav_path, format="wav")

    return wav_path


def load_wav(wav_path: str) -> tuple[int, np.ndarray]:
    
#   Reads a .wav file and returns (sample_rate, raw_samples).
    
    if not os.path.isfile(wav_path):
        raise FileNotFoundError(f"WAV file not found: {wav_path}")

    sample_rate, data = wavfile.read(wav_path)
    return int(sample_rate), data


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
