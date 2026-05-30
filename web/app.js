"use strict";

const RANKS = "AKQJT98765432".split("");
const SUITS = [
  { s: "s", glyph: "♠", cls: "suit-s" },
  { s: "h", glyph: "♥", cls: "suit-h" },
  { s: "d", glyph: "♦", cls: "suit-d" },
  { s: "c", glyph: "♣", cls: "suit-c" },
];

const state = {
  players: 2,
  selRank: null,
  board: [],          // array of "Ah"
  activePos: null,
  data: null,         // last /api/solution response
};

const $ = (id) => document.getElementById(id);

// ----- board picker -----
function renderPickers() {
  const rwrap = $("ranks");
  rwrap.innerHTML = "";
  RANKS.forEach((r) => {
    const b = document.createElement("button");
    b.className = "rank-btn" + (state.selRank === r ? " on" : "");
    b.textContent = r;
    b.onclick = () => { state.selRank = (state.selRank === r ? null : r); renderPickers(); };
    rwrap.appendChild(b);
  });
  const swrap = $("suits");
  swrap.innerHTML = "";
  SUITS.forEach((su) => {
    const b = document.createElement("button");
    b.className = "suit-btn " + su.cls;
    b.textContent = su.glyph;
    b.onclick = () => addCard(su.s);
    swrap.appendChild(b);
  });
}

function addCard(suit) {
  if (!state.selRank) { setBoardStatus("先にランクを選んでください"); return; }
  const card = state.selRank + suit;
  if (state.board.includes(card)) { setBoardStatus("そのカードは既にあります"); return; }
  if (state.board.length >= 3) { setBoardStatus("既に3枚です。クリアしてやり直してください"); return; }
  state.board.push(card);
  state.selRank = null;
  renderPickers();
  renderBoard();
  if (state.board.length === 3) loadSolution();
}

function glyphFor(card) {
  const su = SUITS.find((x) => x.s === card[1]);
  return `<span class="board-slot ${su.cls}">${card[0]}${su.glyph}</span>`;
}

function renderBoard() {
  $("board").innerHTML = state.board.map(glyphFor).join(" ");
}

function setBoardStatus(msg) { $("boardStatus").textContent = msg; }

// ----- solution loading & rendering -----
async function loadSolution() {
  if (state.board.length !== 3) return;
  const flop = state.board.join("");
  setBoardStatus("読み込み中…");
  try {
    const res = await fetch(`/api/solution?flop=${flop}&players=${state.players}`);
    if (!res.ok) { setBoardStatus("エラー: " + (await res.text())); return; }
    state.data = await res.json();
    const positions = Object.keys(state.data.positions);
    if (!state.activePos || !positions.includes(state.activePos)) state.activePos = positions[0];
    setBoardStatus(`ボード: ${state.board.join(" ")} ／ 正規形: ${state.data.canonical}`);
    $("resultPanel").style.display = "block";
    renderTabs();
    renderGrid();
  } catch (e) {
    setBoardStatus("通信エラー: " + e.message);
  }
}

function renderTabs() {
  const tabs = $("posTabs");
  tabs.innerHTML = "";
  Object.keys(state.data.positions).forEach((pos) => {
    const info = state.data.positions[pos];
    const b = document.createElement("button");
    b.className = pos === state.activePos ? "on" : "";
    b.textContent = pos + (info.exists ? "" : " ・未登録");
    b.onclick = () => { state.activePos = pos; renderTabs(); renderGrid(); };
    tabs.appendChild(b);
  });
  $("importPos").textContent = state.activePos;
}

function freqColor(freq) {
  // 0 -> fold gray, 0.5 -> amber, 1 -> green
  if (freq <= 0) return "#2a313d";
  const stops = [
    [0.0, [42, 49, 61]],
    [0.5, [183, 121, 31]],
    [1.0, [25, 195, 125]],
  ];
  let lo = stops[0], hi = stops[stops.length - 1];
  for (let i = 0; i < stops.length - 1; i++) {
    if (freq >= stops[i][0] && freq <= stops[i + 1][0]) { lo = stops[i]; hi = stops[i + 1]; break; }
  }
  const t = (freq - lo[0]) / (hi[0] - lo[0] || 1);
  const c = lo[1].map((v, k) => Math.round(v + (hi[1][k] - v) * t));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}

function renderGrid() {
  const info = state.data.positions[state.activePos];
  const area = $("gridArea");
  if (!info.exists) {
    area.innerHTML = `<div class="hint">このボード・ポジション（${state.activePos}）のGTOレンジは未登録です。
      下の「取り込む」から貼り付けて保存してください。</div>`;
    $("rangeMeta").textContent = "";
    return;
  }
  let html = '<div class="grid">';
  info.grid.forEach((row) => {
    row.forEach((cell) => {
      if (cell.available === 0) {
        html += `<div class="cell na"><span class="lab">${cell.label}</span></div>`;
      } else {
        const pct = Math.round((cell.freq || 0) * 100);
        html += `<div class="cell" style="background:${freqColor(cell.freq)}">
                   <span class="lab">${cell.label}</span>
                   ${pct > 0 ? `<span class="pct">${pct}</span>` : ""}</div>`;
      }
    });
  });
  html += "</div>";
  area.innerHTML = html;
  $("rangeMeta").textContent = `${state.activePos}: ${info.combos_in_range} コンボ`;
}

// ----- import -----
async function saveRange() {
  if (state.board.length !== 3) return;
  const text = $("rangeInput").value.trim();
  if (!text) { $("saveStatus").textContent = "レンジを貼り付けてください"; return; }
  $("saveStatus").textContent = "保存中…";
  const res = await fetch("/api/solution", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      flop: state.board.join(""), players: state.players,
      position: state.activePos, range: text,
    }),
  });
  if (res.ok) {
    const j = await res.json();
    $("saveStatus").textContent = `保存しました（${j.combos} コンボ）`;
    $("rangeInput").value = "";
    loadSolution();
  } else {
    $("saveStatus").textContent = "エラー: " + (await res.text());
  }
}

// ----- wiring -----
function setPlayers(n) {
  state.players = n;
  $("p2").classList.toggle("on", n === 2);
  $("p3").classList.toggle("on", n === 3);
  state.activePos = null;
  if (state.board.length === 3) loadSolution();
}

$("p2").onclick = () => setPlayers(2);
$("p3").onclick = () => setPlayers(3);
$("clear").onclick = () => {
  state.board = []; state.selRank = null; state.data = null;
  renderPickers(); renderBoard();
  $("resultPanel").style.display = "none";
  setBoardStatus("3枚選んでください（例: As Kd 7c）");
};
$("saveRange").onclick = saveRange;

renderPickers();
renderBoard();
