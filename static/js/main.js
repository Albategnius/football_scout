/* ── Football Scout AI — Main JS ──────────────────────── */

const API = "";
let allPlayers = [];
let selectedPlayer = null;
let selectedPos = "All";
let comparePlayer1 = null;
let comparePlayer2 = null;

/* ── Toast ─────────────────────────────────────────────── */
function toast(msg, type = "success") {
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 3000);
}

/* ── Nav ───────────────────────────────────────────────── */
document.querySelectorAll(".nav-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
    document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
    btn.classList.add("active");
    const view = document.getElementById(`view-${btn.dataset.view}`);
    if (view) {
      view.classList.add("active");
      if (btn.dataset.view === "rankings") loadRankings();
      if (btn.dataset.view === "analysis") loadAnalysis();
    }
  });
});

/* ── Status ────────────────────────────────────────────── */
function setStatus(text, state = "idle") {
  const dot = document.getElementById("statusDot");
  const txt = document.getElementById("statusText");
  txt.textContent = text;
  dot.className = `status-dot ${state === "active" ? "active" : state === "loading" ? "loading" : ""}`;
}

/* ── Init: Load competitions ───────────────────────────── */
async function init() {
  try {
    const res = await fetch(`${API}/api/competitions`);
    const data = await res.json();
    const sel = document.getElementById("competitionSelect");
    data.competitions.forEach(c => {
      const opt = document.createElement("option");
      opt.value = c; opt.textContent = c;
      sel.appendChild(opt);
    });
  } catch (e) {
    toast("Failed to connect to API", "error");
  }
}
init();

/* ── Load Competition ──────────────────────────────────── */
document.getElementById("loadBtn").addEventListener("click", async () => {
  const comp = document.getElementById("competitionSelect").value;
  if (!comp) { toast("Select a competition first", "error"); return; }

  const prog = document.getElementById("loadProgress");
  const btn = document.getElementById("loadBtn");
  prog.style.display = "block";
  btn.disabled = true;
  setStatus("Loading data...", "loading");

  try {
    const res = await fetch(`${API}/api/load`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ competition: comp }),
    });
    const data = await res.json();

    if (!res.ok) throw new Error(data.error || "Load failed");

    toast(`✓ Loaded ${data.player_count} players`);
    setStatus(`${comp} — ${data.player_count} players`, "active");
    prog.style.display = "none";

    document.getElementById("playerSection").style.display = "block";
    document.getElementById("positionFilterSection").style.display = "block";

    await loadPlayerList();
  } catch (e) {
    toast(e.message, "error");
    setStatus("Load failed", "");
    prog.style.display = "none";
  } finally {
    btn.disabled = false;
  }
});

/* ── Player List ───────────────────────────────────────── */
async function loadPlayerList() {
  const res = await fetch(`${API}/api/players`);
  const data = await res.json();
  allPlayers = data.players || [];
  renderPlayerList(allPlayers);
}

function renderPlayerList(players) {
  const list = document.getElementById("playerList");
  list.innerHTML = "";
  players.slice(0, 80).forEach(name => {
    const item = document.createElement("div");
    item.className = `player-item ${name === selectedPlayer ? "active" : ""}`;
    item.innerHTML = `<span class="player-item-name">${name}</span>`;
    item.addEventListener("click", () => selectPlayer(name));
    list.appendChild(item);
  });
}

document.getElementById("playerSearch").addEventListener("input", (e) => {
  const q = e.target.value.toLowerCase();
  const filtered = allPlayers.filter(p => p.toLowerCase().includes(q));
  renderPlayerList(filtered);
});

/* ── Position Filter ───────────────────────────────────── */
document.querySelectorAll(".pos-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".pos-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    selectedPos = btn.dataset.pos;
    loadRankings();
    loadAnalysis();
  });
});

/* ── Select Player ─────────────────────────────────────── */
async function selectPlayer(name) {
  selectedPlayer = name;
  renderPlayerList(allPlayers.filter(p =>
    p.toLowerCase().includes(document.getElementById("playerSearch").value.toLowerCase())
  ));

  document.getElementById("emptyState").style.display = "none";
  document.getElementById("playerProfile").style.display = "block";
  document.getElementById("reportBody").innerHTML = `<span class="report-placeholder">Click "Generate Report" to create an AI-powered scouting analysis.</span>`;

  // Reset chat
  document.getElementById("chatMessages").innerHTML = "";

  try {
    const res = await fetch(`${API}/api/player/${encodeURIComponent(name)}`);
    const data = await res.json();

    if (!res.ok) throw new Error(data.error);

    renderProfile(data.profile);
    renderCharts(data.charts);
    renderSimilar(data.similar_players);
    renderStats(data.profile);
  } catch (e) {
    toast(e.message, "error");
  }
}

/* ── Render Profile Header ─────────────────────────────── */
function renderProfile(profile) {
  const initials = profile.player.split(" ").map(w => w[0]).join("").slice(0, 2).toUpperCase();
  document.getElementById("profileAvatar").textContent = initials;
  document.getElementById("profileName").textContent = profile.player;
  document.getElementById("profileTeam").textContent = `🏟 ${profile.team}`;
  document.getElementById("profilePos").textContent = `📍 ${profile.position_group}`;
  document.getElementById("profileMatches").textContent = `⚽ ${profile.matches_played} matches`;

  const scoreEl = document.getElementById("profileScore");
  scoreEl.textContent = profile.overall_score;
  scoreEl.style.color = profile.overall_score > 70 ? "var(--accent)" :
    profile.overall_score > 50 ? "var(--blue)" : "var(--red)";
}

/* ── Render Stats Row ──────────────────────────────────── */
function renderStats(profile) {
  const raw = profile.raw_stats || {};
  const statsRow = document.getElementById("statsRow");

  const stats = [
    { key: "goals", label: "Goals", highlight: true },
    { key: "xg", label: "xG" },
    { key: "shots", label: "Shots" },
    { key: "passes", label: "Passes" },
    { key: "dribbles", label: "Dribbles" },
    { key: "tackles", label: "Tackles" },
  ];

  statsRow.innerHTML = stats.map(s => {
    const val = raw[s.key] !== undefined ? parseFloat(raw[s.key]).toFixed(s.key === "xg" ? 2 : 0) : "—";
    return `
      <div class="stat-card ${s.highlight ? "highlight" : ""}">
        <div class="stat-value">${val}</div>
        <div class="stat-label">${s.label}</div>
      </div>`;
  }).join("");
}

/* ── Render Charts ─────────────────────────────────────── */
function renderCharts(charts) {
  if (charts.radar && Object.keys(charts.radar).length) {
    Plotly.newPlot("radarChart", charts.radar.data, charts.radar.layout, { responsive: true, displayModeBar: false });
  }
  if (charts.scatter && Object.keys(charts.scatter).length) {
    Plotly.newPlot("scatterChart", charts.scatter.data, charts.scatter.layout, { responsive: true, displayModeBar: false });
  }
}

/* ── Render Similar Players ────────────────────────────── */
function renderSimilar(players) {
  const grid = document.getElementById("similarGrid");
  if (!players || !players.length) {
    grid.innerHTML = `<span style="color:var(--text-dim)">No similar players found.</span>`;
    return;
  }
  grid.innerHTML = players.map(p => `
    <div class="similar-card" onclick="selectPlayer('${p.player.replace(/'/g, "\\'")}')">
      <div class="similar-name">${p.player}</div>
      <div class="similar-team">${p.team}</div>
      <div class="similar-sim">↔ ${p.similarity_score}% match</div>
    </div>`).join("");
}

/* ── Generate Report ───────────────────────────────────── */
document.getElementById("generateReportBtn").addEventListener("click", async () => {
  if (!selectedPlayer) return;
  const body = document.getElementById("reportBody");
  body.innerHTML = `<div class="spinner"></div> Generating AI report...`;

  try {
    const res = await fetch(`${API}/api/player/${encodeURIComponent(selectedPlayer)}/report`);
    const data = await res.json();
    body.innerHTML = formatReport(data.report);
  } catch (e) {
    body.innerHTML = `<span style="color:var(--red)">Report generation failed: ${e.message}</span>`;
  }
});

function formatReport(text) {
  // Convert markdown-ish text to HTML
  return text
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/^## (.+)$/gm, "<h2>$1</h2>")
    .replace(/^### (.+)$/gm, "<h3>$1</h3>")
    .replace(/^- (.+)$/gm, "• $1<br>")
    .replace(/\n/g, "<br>");
}

/* ── Rankings ──────────────────────────────────────────── */
async function loadRankings() {
  const view = document.getElementById("view-rankings");
  if (!view.classList.contains("active")) return;

  try {
    const res = await fetch(`${API}/api/rankings?position=${selectedPos}&top_n=20`);
    const data = await res.json();

    if (data.chart && Object.keys(data.chart).length) {
      document.getElementById("rankingsChart").innerHTML = `<div class="chart-label">TOP PLAYERS — ${selectedPos.toUpperCase()}</div><div id="rankingsChartInner" style="min-height:400px"></div>`;
      Plotly.newPlot("rankingsChartInner", data.chart.data, data.chart.layout, { responsive: true, displayModeBar: false });
    }

    if (data.rankings && data.rankings.length) {
      const wrap = document.getElementById("rankingsTable");
      wrap.innerHTML = `
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>Player</th>
              <th>Team</th>
              <th>Position</th>
              <th>Score</th>
              <th>Goals</th>
              <th>xG</th>
              <th>Passes/90</th>
            </tr>
          </thead>
          <tbody>
            ${data.rankings.map((p, i) => `
              <tr style="cursor:pointer" onclick="goToPlayer('${p.player.replace(/'/g, "\\'")}')">
                <td class="rank-num">${i + 1}</td>
                <td><strong>${p.player}</strong></td>
                <td style="color:var(--text-secondary)">${p.team || "—"}</td>
                <td style="color:var(--text-secondary)">${p.position_group || "—"}</td>
                <td class="score-cell ${p.scouting_score > 70 ? "score-high" : p.scouting_score > 50 ? "score-mid" : "score-low"}">
                  ${(p.scouting_score || 0).toFixed(1)}
                </td>
                <td>${(p.goals || 0).toFixed(0)}</td>
                <td>${(p.xg || 0).toFixed(2)}</td>
                <td>${(p.passes_p90 || 0).toFixed(1)}</td>
              </tr>`).join("")}
          </tbody>
        </table>`;
    }
  } catch (e) {
    console.error("Rankings error:", e);
  }
}

function goToPlayer(name) {
  document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
  document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
  document.querySelector('[data-view="scout"]').classList.add("active");
  document.getElementById("view-scout").classList.add("active");
  selectPlayer(name);
}

/* ── Analysis ──────────────────────────────────────────── */
async function loadAnalysis() {
  const view = document.getElementById("view-analysis");
  if (!view.classList.contains("active")) return;

  try {
    const heatRes = await fetch(`${API}/api/heatmap?position=${selectedPos}`);
    const heatData = await heatRes.json();
    if (heatData.chart && Object.keys(heatData.chart).length) {
      Plotly.newPlot("heatmapChart", heatData.chart.data, heatData.chart.layout, { responsive: true, displayModeBar: false });
    }

    const scatRes = await fetch(`${API}/api/scatter?x=xg_p90&y=goals_p90`);
    const scatData = await scatRes.json();
    if (scatData.chart && Object.keys(scatData.chart).length) {
      Plotly.newPlot("fullScatterChart", scatData.chart.data, scatData.chart.layout, { responsive: true, displayModeBar: false });
    }
  } catch (e) {
    console.error("Analysis error:", e);
  }
}

/* ── Compare ───────────────────────────────────────────── */
function setupCompareSearch(inputId, listId, badgeId, playerSetter) {
  const input = document.getElementById(inputId);
  const list = document.getElementById(listId);
  const badge = document.getElementById(badgeId);

  input.addEventListener("input", () => {
    const q = input.value.toLowerCase();
    if (!q) { list.classList.remove("visible"); return; }
    const filtered = allPlayers.filter(p => p.toLowerCase().includes(q)).slice(0, 20);
    list.innerHTML = filtered.map(p =>
      `<div class="player-item" data-name="${p}">${p}</div>`
    ).join("");
    list.classList.add("visible");

    list.querySelectorAll(".player-item").forEach(item => {
      item.addEventListener("click", () => {
        playerSetter(item.dataset.name);
        badge.textContent = item.dataset.name;
        badge.style.display = "block";
        input.value = "";
        list.classList.remove("visible");
      });
    });
  });
}

setupCompareSearch("compare1Search", "compare1List", "compare1Badge", (p) => comparePlayer1 = p);
setupCompareSearch("compare2Search", "compare2List", "compare2Badge", (p) => comparePlayer2 = p);

document.getElementById("compareBtn").addEventListener("click", async () => {
  if (!comparePlayer1 || !comparePlayer2) {
    toast("Select both players to compare", "error"); return;
  }

  const btn = document.getElementById("compareBtn");
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner"></span> Comparing...`;

  try {
    const res = await fetch(`${API}/api/compare`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ player1: comparePlayer1, player2: comparePlayer2 }),
    });
    const data = await res.json();

    document.getElementById("compareResults").style.display = "block";

    if (data.charts.radar1 && Object.keys(data.charts.radar1).length) {
      Plotly.newPlot("compareRadar1", data.charts.radar1.data, data.charts.radar1.layout, { responsive: true, displayModeBar: false });
    }
    if (data.charts.radar2 && Object.keys(data.charts.radar2).length) {
      Plotly.newPlot("compareRadar2", data.charts.radar2.data, data.charts.radar2.layout, { responsive: true, displayModeBar: false });
    }

    document.getElementById("compareText").innerHTML = formatReport(data.comparison_text);
  } catch (e) {
    toast(e.message, "error");
  } finally {
    btn.disabled = false;
    btn.innerHTML = "Compare Players";
  }
});

/* ── Chat ──────────────────────────────────────────────── */
document.getElementById("chatSendBtn").addEventListener("click", sendChat);
document.getElementById("chatInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter") sendChat();
});

async function sendChat() {
  const input = document.getElementById("chatInput");
  const q = input.value.trim();
  if (!q) return;

  appendChatMsg("user", q);
  input.value = "";

  const loadingId = appendChatMsg("assistant", "...");

  try {
    const res = await fetch(`${API}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: q, player: selectedPlayer }),
    });
    const data = await res.json();
    updateChatMsg(loadingId, data.response);
  } catch (e) {
    updateChatMsg(loadingId, `Error: ${e.message}`);
  }
}

let chatMsgCounter = 0;
function appendChatMsg(role, text) {
  const id = `msg-${chatMsgCounter++}`;
  const msgs = document.getElementById("chatMessages");
  const div = document.createElement("div");
  div.className = `chat-msg ${role}`;
  div.id = id;
  div.innerHTML = `<div class="chat-bubble">${text}</div>`;
  msgs.appendChild(div);
  msgs.scrollTop = msgs.scrollHeight;
  return id;
}

function updateChatMsg(id, text) {
  const el = document.getElementById(id);
  if (el) el.querySelector(".chat-bubble").innerHTML = formatReport(text);
}
