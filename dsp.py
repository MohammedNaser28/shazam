import numpy as np

SAMPLE_RATE = 11025
WINDOW_SIZE = 1024
HOP_SIZE = 256
N_BINS = 513


def hamming(N):
    if isinstance(N, bool) or not isinstance(N, (int, np.integer)) or N <= 1:
        raise ValueError("invalid window size")
    n = np.arange(N, dtype=np.float64)
    return 0.54 - 0.46 * np.cos(2.0 * np.pi * n / (N - 1))


def _fft(x):
    n = len(x)
    if n == 1:
        return x.copy()
    e = _fft(x[0::2])
    o = _fft(x[1::2])
    k = np.arange(n // 2, dtype=np.float64)
    t = np.exp(-2j * np.pi * k / n) * o
    return np.concatenate([e + t, e - t])


def fft(x):
    a = np.asarray(x, dtype=np.complex128)
    if a.ndim != 1:
        raise ValueError("must be 1d")
    n = a.shape[0]
    if n <= 0 or (n & (n - 1)) != 0:
        raise ValueError("length must be power of 2")
    return _fft(a)


def stft(samples):
    s = np.asarray(samples, dtype=np.float64)
    if s.ndim != 1 or s.shape[0] < WINDOW_SIZE:
        raise ValueError("invalid samples")
    frames = 1 + (s.shape[0] - WINDOW_SIZE) // HOP_SIZE
    w = hamming(WINDOW_SIZE)
    out = np.empty((frames, N_BINS), dtype=np.float64)
    for i in range(frames):
        st = i * HOP_SIZE
        f = s[st : st + WINDOW_SIZE] * w
        out[i] = np.abs(fft(f)[:N_BINS])
    return out
