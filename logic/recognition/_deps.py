"""
كل الـ imports بتاعة زملائك في مكان واحد.
بنجرّب الأسماء النهائية بتاعتهم الأول. ولو لسه مش موجودة، بنستعمل bridge.py (ملف مؤقت على جهاز Member 5 بس).
"""
from ..dsp import stft                                                     # Member 2

_MISSING = ("{what} is not available yet: waiting for the final code from {who}. "
            "Add it to the project, or use the temporary bridge (logic/recognition/bridge.py).")


def _bridge(name, what, who):
    try:
        from . import bridge
        return getattr(bridge, name)
    except ImportError as e:
        raise ImportError(_MISSING.format(what=what, who=who)) from e


# Member 1: logic/audio/loader.py
try:
    from ..audio.loader import load_audio
except ImportError:
    load_audio = _bridge("load_audio_any", "load_audio", "Member 1")

# Member 3: fingerprint_spectrogram
try:
    from ..fingerprint import fingerprint_spectrogram
except ImportError:
    try:
        from ..fingerprint.generator import fingerprint_spectrogram
    except ImportError:
        fingerprint_spectrogram = _bridge("fingerprint_spectrogram", "fingerprint_spectrogram", "Member 3")

# Member 4: TrackDatabase
try:
    from ..database import TrackDatabase
except ImportError:
    try:
        from ..database.database import TrackDatabase
    except ImportError:
        TrackDatabase = _bridge("TrackDatabase", "TrackDatabase", "Member 4")
