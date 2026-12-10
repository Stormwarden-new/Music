const API_BASE = "http://127.0.0.1:8000";
let audioPlayers = [];

async function uploadSong() {
  const input = document.getElementById("audioInput");
  const status = document.getElementById("statusText");
  const btn = document.getElementById("uploadBtn");

  if (!input.files.length) {
    status.textContent = "Please select an audio file first.";
    return;
  }

  const formData = new FormData();
  formData.append("file", input.files[0]);

  btn.disabled = true;
  status.textContent = "⏳ Separating stems with AI & analyzing rhythm... (This takes 30–60 seconds)";

  try {
    const response = await fetch(`${API_BASE}/process-song/`, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      throw new Error("Server error while processing audio.");
    }

    const data = await response.json();
    renderResults(data);
    status.textContent = "✅ Done!";
  } catch (err) {
    status.textContent = `❌ Error: ${err.message}`;
  } finally {
    btn.disabled = false;
  }
}

function renderResults(data) {
  document.getElementById("results").classList.remove("hidden");
  document.getElementById("bpmDisplay").textContent = `${data.analysis.bpm} BPM`;
  document.getElementById("energyDisplay").textContent = `${Math.round(data.analysis.energy * 100)}%`;

  // Render Stems
  const stemsList = document.getElementById("stemsList");
  stemsList.innerHTML = "";
  audioPlayers = [];

  for (const [stemName, urlPath] of Object.entries(data.stems)) {
    const fullUrl = `${API_BASE}${urlPath}`;
    const audio = new Audio(fullUrl);
    audioPlayers.push(audio);

    const row = document.createElement("div");
    row.className = "stem-row";
    row.innerHTML = `
      <div>
        <strong>${stemName.toUpperCase()}</strong>
      </div>
      <div>
        <button onclick="toggleMute(this, ${audioPlayers.length - 1})">🔊 Active</button>
        <a href="${fullUrl}" download="${data.song_name}_${stemName}.wav">⬇️ Download WAV</a>
      </div>
    `;
    stemsList.appendChild(row);
  }

  // Render Recommendations
  const recList = document.getElementById("recommendationsList");
  recList.innerHTML = "";
  data.similar_songs.forEach((song) => {
    const div = document.createElement("div");
    div.className = "rec-item";
    div.innerHTML = `
      <div>
        <strong>${song.title}</strong> — ${song.artist}<br/>
        <small>${song.bpm} BPM • ${song.mood}</small>
      </div>
      <span class="badge">${song.match_score} Match</span>
    `;
    recList.appendChild(div);
  });
}

function playAll() {
  audioPlayers.forEach((audio) => {
    audio.currentTime = 0;
    audio.play();
  });
}

function stopAll() {
  audioPlayers.forEach((audio) => {
    audio.pause();
    audio.currentTime = 0;
  });
}

function toggleMute(btn, index) {
  const player = audioPlayers[index];
  player.muted = !player.muted;
  btn.textContent = player.muted ? "🔇 Muted" : "🔊 Active";
}
