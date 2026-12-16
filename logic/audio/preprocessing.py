import numpy as np
from ..config import SAMPLE_RATE
from .loader import load_audio # loading audio files

#
# file by Akhatab
#

def to_float64(data: np.ndarray) -> np.ndarray:
    
    #Converts integer or floating-point PCM samples to float64 in roughly [-1.0, 1.0].
    #Handles uint8 (unsigned 8-bit PCM), signed ints (int16/int32), and floats.
    
    if data.dtype == np.uint8:
        # 8-bit WAV is unsigned [0, 255] with silence at 128
        return (data.astype(np.float64) - 128.0) / 128.0
    if np.issubdtype(data.dtype, np.signedinteger):
        scale = float(-np.iinfo(data.dtype).min)
        return data.astype(np.float64) / scale
    return data.astype(np.float64)


def to_mono(signal: np.ndarray) -> np.ndarray:
    
    # Converts stereo or multi-channel audio (N, channels) into mono (N,)
    # by averaging across channels.
    
    if signal.ndim == 1:
        return signal
    return np.mean(signal, axis=1)


def remove_dc_offset(signal: np.ndarray) -> np.ndarray:
    
    # Centers the signal around zero by subtracting the mean.
    # Prevents DC bias from distorting normalization or bin 0 in the FFT.
    
    if len(signal) == 0:
        return signal
    return signal - np.mean(signal)


def normalize_amplitude(signal: np.ndarray) -> np.ndarray:
    
    # Scales the signal so its maximum absolute amplitude is 1.0.
    # Makes loud and quiet recordings comparable.
    
    if len(signal) == 0:
        return signal
    peak = np.max(np.abs(signal))
    if peak > 0.0:
        return signal / peak
    return signal


def lowpass_filter(
    signal: np.ndarray,
    cutoff_hz: float,
    sample_rate: int,
    num_taps: int = 31,
) -> np.ndarray:
    
    # Applies a Hamming-windowed sinc FIR low-pass filter from scratch
    # to prevent high-frequency aliasing before downsampling.
    
    if len(signal) == 0 or cutoff_hz >= sample_rate / 2.0:
        return signal

    if num_taps % 2 == 0:
        num_taps += 1

    fc = cutoff_hz / float(sample_rate)  # Normalized cutoff in (0, 0.5)
    n = np.arange(-(num_taps // 2), num_taps // 2 + 1, dtype=np.float64)

    # Ideal sinc impulse response * Hamming window
    h = 2.0 * fc * np.sinc(2.0 * fc * n)
    hamming = 0.54 - 0.46 * np.cos(2.0 * np.pi * np.arange(num_taps) / (num_taps - 1))
    h *= hamming
    h /= np.sum(h)  # Unity DC gain

    return np.convolve(signal, h, mode="same")


def resample_audio(
    signal: np.ndarray,
    orig_sr: int,
    target_sr: int = SAMPLE_RATE,
) -> np.ndarray:
    
    #Resamples a 1D signal from `orig_sr` to `target_sr` using anti-aliasing
    #filtering (when downsampling) followed by linear interpolation.
    
    if orig_sr == target_sr or len(signal) == 0:
        return signal

    filtered = signal
    if orig_sr > target_sr:
        # Filter slightly below the new Nyquist frequency (0.45 * target_sr)
        filtered = lowpass_filter(signal, cutoff_hz=0.45 * target_sr, sample_rate=orig_sr)

    duration = len(filtered) / float(orig_sr)
    new_length = max(1, int(round(duration * target_sr)))

    old_indices = np.linspace(0.0, len(filtered) - 1, num=len(filtered))
    new_indices = np.linspace(0.0, len(filtered) - 1, num=new_length)

    return np.interp(new_indices, old_indices, filtered)


def preprocess_signal(
    raw_data: np.ndarray,
    sample_rate: int,
    target_sr: int = SAMPLE_RATE,
) -> tuple[int, np.ndarray]:
    
    # Full preprocessing pipeline on raw loaded audio data:
    #   1. Convert PCM data to float64
    #   2. Convert stereo/multi-channel to mono
    #   3. Remove DC offset
    #   4. Resample to target_sr (with anti-aliasing when downsampling)
    #   5. Normalize peak amplitude to [-1.0, 1.0]
    
    signal = to_float64(raw_data)
    signal = to_mono(signal)
    signal = remove_dc_offset(signal)
    signal = resample_audio(signal, orig_sr=sample_rate, target_sr=target_sr)
    signal = normalize_amplitude(signal)
    return target_sr, signal


def load_and_preprocess(
    file_path: str,
    target_sr: int = SAMPLE_RATE,
    wav_dir: str | None = None,
    overwrite_wav: bool = False,
) -> tuple[int, np.ndarray]:

    # Convenience function: loads a .wav or .mp3 file via audio_loader
    # and runs the full preprocessing pipeline.
   
    orig_sr, raw_data = load_audio(
        file_path, wav_dir=wav_dir, overwrite=overwrite_wav
    )
    return preprocess_signal(raw_data, sample_rate=orig_sr, target_sr=target_sr)


if __name__ == "__main__":
    # Quick test example:
    # sr, clean_signal = load_and_preprocess("example_song.mp3", target_sr=11025)
    # print(f"Preprocessed: sr={sr}, samples={len(clean_signal)}, "
    #       f"min={clean_signal.min():.3f}, max={clean_signal.max():.3f}")
    pass