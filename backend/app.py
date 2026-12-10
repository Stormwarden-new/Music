import os
import shutil
import subprocess
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import librosa
import numpy as np

app = FastAPI(title="Stem & Riddim Studio API")

# Allow frontend to talk to backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("uploads")
OUTPUT_DIR = Path("separated")
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# Serve separated audio files so the frontend can play/download them
app.mount("/stems", StaticFiles(directory=str(OUTPUT_DIR)), name="stems")

# Starter database of tracks for similarity matching (expand this later!)
SONG_DATABASE = [
    {"title": "Island Breeze Riddim", "artist": "Local Producer", "bpm": 102, "energy": 0.65, "mood": "Groovy / Dancehall"},
    {"title": "Midnight Soca", "artist": "Carnival Beats", "bpm": 128, "energy": 0.88, "mood": "High Energy / Soca"},
    {"title": "Kingston Dub", "artist": "Roots Lab", "bpm": 78, "energy": 0.42, "mood": "Chill / Reggae"},
    {"title": "Sunset Afrobeats", "artist": "Wave Makers", "bpm": 105, "energy": 0.70, "mood": "Melodic / Afro-Caribbean"},
    {"title": "Bashment Bounce", "artist": " Riddim Syndicate", "bpm": 100, "energy": 0.82, "mood": "Club / Dancehall"},
]

def analyze_audio(file_path: Path):
    """Extracts BPM (rhythm speed) and RMS energy from the uploaded song."""
    y, sr = librosa.load(str(file_path), duration=60) # Analyze first 60s for speed
    tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    bpm = float(np.round(tempo[0] if isinstance(tempo, np.ndarray) else tempo, 1))
    
    rms = librosa.feature.rms(y=y)
    energy = float(np.round(np.mean(rms) * 5, 2)) # Normalized rough energy score
    return bpm, min(energy, 1.0)

def find_similar_songs(target_bpm: float, target_energy: float):
    """Finds tracks with close BPM (or half/double time) and similar energy."""
    scored_songs = []
    for song in SONG_DATABASE:
        # Check direct BPM difference or half/double-time match
        bpm_diff = min(
            abs(song["bpm"] - target_bpm),
            abs(song["bpm"] - (target_bpm / 2)),
            abs(song["bpm"] - (target_bpm * 2))
        )
        energy_diff = abs(song["energy"] - target_energy) * 50
        score = max(0, round(100 - (bpm_diff * 1.5 + energy_diff)))
        
        scored_songs.append({**song, "match_score": f"{score}%"})
        
    return sorted(scored_songs, key=lambda x: int(x["match_score"].replace("%", "")), reverse=True)[:3]

@app.post("/process-song/")
async def process_song(file: UploadFile = File(...)):
    if not file.filename.endswith((".mp3", ".wav", ".ogg", ".flac")):
        raise HTTPException(status_code=400, detail="Upload an MP3, WAV, OGG, or FLAC file.")

    # 1. Save uploaded file
    safe_name = Path(file.filename).stem.replace(" ", "_")
    file_path = UPLOAD_DIR / f"{safe_name}{Path(file.filename).suffix}"
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # 2. Analyze rhythm/beat for recommendations
    bpm, energy = analyze_audio(file_path)
    recommendations = find_similar_songs(bpm, energy)

    # 3. Run Demucs AI to isolate Vocals, Drums, Bass, and Other
    # Uses 'htdemucs' model (fast & high quality)
    try:
        subprocess.run(
            ["demucs", "-n", "htdemucs", "-o", str(OUTPUT_DIR), str(file_path)],
            check=True
        )
    except subprocess.CalledProcessError as e:
        raise HTTPException(status_code=500, detail=f"Stem separation failed: {e}")

    stem_folder = f"/stems/htdemucs/{safe_name}"
    return {
        "song_name": safe_name,
        "analysis": {"bpm": bpm, "energy": energy},
        "stems": {
            "vocals": f"{stem_folder}/vocals.wav",
            "drums": f"{stem_folder}/drums.wav",
            "bass": f"{stem_folder}/bass.wav",
            "other": f"{stem_folder}/other.wav",
        },
        "similar_songs": recommendations
    }
