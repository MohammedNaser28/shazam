# Paths
SONGS_DIR = "songs"
CONVERTED_WAV_DIR = "converted_wavs"

# Audio & DSP parameters
SAMPLE_RATE = 11025                    # Target sample rate (Hz) for preprocessing and DSP
WINDOW_SIZE = 1024                     # STFT window size in samples (power of 2)
HOP_SIZE = 256                         # STFT hop size between frames in samples
N_BINS = WINDOW_SIZE // 2 + 1          # Number of one-sided STFT frequency bins

# Fingerprinting & pairing parameters
FAN_OUT = 5                            # Maximum target peaks paired per anchor peak
MIN_DT = 1                             # Minimum frame delta between paired peaks
MAX_DT = 50                            # Maximum frame delta between paired peaks
MAX_DF = 50                            # Maximum frequency-bin difference between paired peaks

# Recognition parameters
QUERY_SECONDS = 3.0                    # Query clip duration in seconds
MIN_VOTES = 12                         # Minimum smoothed histogram votes for a match
