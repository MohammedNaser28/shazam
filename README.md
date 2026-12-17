# Shazam (Audio Fingerprinting)

Audio fingerprinting and recognition desktop application (GUI & CLI) built with custom DSP (Hamming window, radix-2 FFT, STFT), constellation peak pairing, and an in-memory FNV-1a hash index backed by SQLite.

## Installation

1. **Clone the repository**
   ```bash
   git clone <repo-url>
   cd dsp-FCIS-ASU
   ```

2. **Create and activate a virtual environment** (Python 3.10+ recommended)
   ```bash
   python -m venv .venv
   # Linux / macOS
   source .venv/bin/activate
   # Windows (PowerShell)
   .venv\Scripts\Activate.ps1
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Run the application**
   - **GUI:**
     ```bash
     python main.py
     ```
     (or `python main.py gui [db.sqlite]`)
   - **CLI:**
     ```bash
     python main.py build <songs_folder> db.sqlite
     python main.py identify <clip.wav> db.sqlite
     ```

## Download Pre-built Database & Songs

Download `db_backup_2026-12-17.sqlite` and the audio files from Google Drive:

- **Google Drive folder:** https://drive.google.com/drive/folders/1PGGd3rkezR3zASfAo97GCCp8xbASDd49?fbclid=IwAR0BB-gKccrHcCLe0h-bLbeNi8f7BXU94_flftp5NVcAieaLD68NNqey6DE

### Restoring the Database (Required)

You **must** use **Restore Database…** in the app to add/load `db_backup_2026-12-17.sqlite`:

1. Launch the app (`python main.py`) and open the **Library** tab.
2. Click **Restore Database…**.
3. Select the downloaded `db_backup_2026-12-17.sqlite` file and confirm **Yes** when prompted to replace the active library database.

### Adding Songs

To add songs to your library (from the Drive songs or your own `.wav` / `.mp3` files):

- **In the GUI:** Open the **Library** tab and click **Add songs** to pick audio files, or **Build folder…** to index an entire folder of songs.
- **In the CLI:**
  ```bash
  python main.py build <songs_folder> db.sqlite
  ```

---

Finger printing Project

Members:

Member 1:
- [ ] Audio Processing
	- [ ] process wav file
	- [ ] check wav file
	- [ ] convert to wav (Recommened option)

Member 2:
- [ ] DSP Algorithms
	- [ ] Implementing FFT
	- [ ] Hamming Window
	- [ ] STFT

Member 3:
- [ ] Fingerprint Generation
	- [ ] fingerprint extraction algorithm
	- [ ] extracting audio features
	- [ ] generating unique fingerprints.

Member 4:
- [ ] Database & Hashing
	- [ ] Managing the song database
	- [ ] storing fingerprints
	- [ ] implementing hash tables
	- [ ] optimizing fingerprint lookup.

Member 5:
- [ ] Song Recognition
	- [ ] Matching query fingerprints
	- [ ] timestamp alignment
	- [ ] identifying songs
	- [ ] calculating confidence
	- [ ] measuring recognition performance.

Anyone:
- [ ] GUI
	- [ ] window to select audio file (button, file system dialog)
	- [ ] window appear (to present if it a valid file or not)
	- [ ] button to convert to wav if it exist
	- [ ] window (showing the wavs)
	- [ ] window showing match audio
	- [ ] window to re search again
