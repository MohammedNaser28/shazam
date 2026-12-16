# Sonar ID

Shazam-style audio fingerprinting desktop app built with PySide6 Widgets.

## Requirements

- **Tested Python version:** Python 3.14 (note: `.github/workflows/python-app.yml` targets Python 3.10, which was not tested locally).
- **System tools:** `ffmpeg` is required only for decoding non-WAV formats such as `.mp3`; PortAudio is not required.
- **Install Python dependencies:** `pip install -r requirements.txt`.
- **Temporary files:** Set `SONAR_TMPDIR` to override the system temp directory used by the GUI backend.

## Running the GUI

```bash
pip install -r requirements.txt
python -m gui
```

CLI options:

- `python -m gui --backend logic` (default) — wraps the `logic/` DSP & recognition backend.
- `python -m gui --backend mock` — runs with `MockBackend` (`QTimer`-driven sample data).
- `python -m gui --screenshot [DIR]` — renders all six screens offscreen using `MockBackend` into `DIR` (default: `screenshots/`).
- `python main.py gui [db.sqlite]` — launches Sonar ID on the specified SQLite database.

## Database Export & Import

To move a built fingerprint database between machines without copying or committing `.sqlite` files directly, export it to a single compressed `.export` archive and rebuild it on the target machine:

```bash
python main.py export db.sqlite db.export
python main.py import db.export db.sqlite [--force]
python main.py export-info db.export
```

## Swapping the Backend

All UI screens talk only to the [`FingerprintBackend`](gui/backend/base.py) contract.
To plug in another backend implementation, change the backend factory in [`gui/app.py`](gui/app.py) (`create_backend`) — a one-line swap.

## Design Tokens & Assets

- Colour tokens, layout constants, and font loading (`Inter` and `JetBrains Mono`) live in [`gui/theme.py`](gui/theme.py).
- The QSS stylesheet lives in [`assets/style.qss`](assets/style.qss).
- Bundled font files and SVG icons live in [`assets/fonts/`](assets/fonts/) and [`assets/icons/`](assets/icons/).

## Known `logic/` Backend Gaps (`LogicBackend`)

`gui/backend/logic_adapter.py` wraps `logic/` without modifying any files under `logic/`. Where `logic/` does not expose a field or capability expected by the GUI, `LogicBackend` leaves it as `None` (and the UI hides the corresponding element) or surfaces an inline message:

1. **Database adapter bridge**: `logic/database/database.py` defines `RecitationDatabase` rather than `TrackDatabase`, so `logic/recognition/_deps.py` uses `logic/recognition/bridge.py`'s `TrackDatabase` adapter while `logic/audio/preprocessing.py` and `logic/audio/loader.py` handle audio loading and preprocessing directly.
2. **Spectrogram & constellation peaks (`MatchResult.spectrogram`, `MatchResult.peaks`)**: `logic.recognition.identify.identify()` returns a `MatchResult` without the STFT magnitude matrix or detected peaks, so `LogicBackend` sets both to `None` and the Identify result view hides the spectrogram panel.
3. **Song duration & per-song / total hash counts (`SongInfo.length`, `SongInfo.hash_count`, `total_hashes()`)**: `TrackDatabase` only exposes `count()` and `get_title(track_id)`, so length and hash counts are omitted from Library rows and subtitle.
4. **Incremental `add_songs(paths, params)`**: `logic.recognition.pipeline.build_database()` builds a fresh SQLite database from a folder rather than appending to an existing index, so `LogicBackend.add_songs` builds from the selected files.
5. **Runtime `Params` (`sample_rate`, `window_size`, `hop_size`)**: `logic/dsp.py` and `logic/config.py` use fixed module-level constants (`SAMPLE_RATE = 11025`, `WINDOW_SIZE = 1024`, `HOP_SIZE = 256`) rather than accepting runtime parameters.
6. **Evaluation tracks folder**: `logic.recognition.pipeline.run_evaluation()` requires an in-memory `tracks` dictionary loaded from the source folder; `LogicBackend` uses the folder from the most recent `add_songs` build and reports an inline error if no recordings folder is known.
