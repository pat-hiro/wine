const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

const state = {
  tab: 'list',
  wines: [],
  search: '',
  sort: 'date',
  labelImagePath: null,
};

function showLoading(text = '処理中…') {
  $('#loadingText').textContent = text;
  $('#loadingOverlay').classList.remove('hidden');
}
function hideLoading() {
  $('#loadingOverlay').classList.add('hidden');
}

function switchTab(tab) {
  state.tab = tab;
  $$('.tab-btn').forEach(b => {
    const active = b.dataset.tab === tab;
    b.classList.toggle('border-wine-600', active);
    b.classList.toggle('text-wine-700', active);
    b.classList.toggle('dark:text-wine-300', active);
    b.classList.toggle('border-transparent', !active);
    b.classList.toggle('text-stone-500', !active);
  });
  $$('.tab-panel').forEach(p => p.classList.add('hidden'));
  $('#tab-' + tab).classList.remove('hidden');
  if (tab === 'list') loadList();
  if (tab === 'stats') loadStats();
}

function escapeHtml(s) {
  if (s == null) return '';
  return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function nl2br(s) { return escapeHtml(s).replace(/\n/g, '<br>'); }

function renderRatingStars(rating) {
  if (rating == null) return '';
  return `<span class="text-wine-500 font-semibold">★ ${rating.toFixed(1)}</span>`;
}

async function loadList() {
  const params = new URLSearchParams({ q: state.search, sort: state.sort });
  const res = await fetch('/api/wines?' + params);
  const data = await res.json();
  state.wines = data.items;
  const list = $('#wineList');
  list.innerHTML = '';
  if (!state.wines.length) {
    $('#emptyHint').classList.remove('hidden');
    return;
  }
  $('#emptyHint').classList.add('hidden');
  for (const w of state.wines) {
    const el = document.createElement('div');
    el.className = 'p-3 rounded-xl bg-white dark:bg-wine-900/40 border border-stone-200 dark:border-wine-800 flex gap-3 cursor-pointer active:scale-[.99] transition';
    el.onclick = () => openDetail(w.id);
    el.innerHTML = `
      ${w.image_url ? `<img src="${w.image_url}" class="w-16 h-20 object-cover rounded-lg flex-shrink-0"/>` : `<div class="w-16 h-20 rounded-lg bg-wine-200 dark:bg-wine-800 flex items-center justify-center text-2xl">🍷</div>`}
      <div class="flex-1 min-w-0">
        <div class="font-semibold truncate">${escapeHtml(w.name)} ${w.vintage ? `<span class="text-stone-400 font-normal">${escapeHtml(w.vintage)}</span>` : ''}</div>
        <div class="text-xs text-stone-500 truncate">${escapeHtml(w.producer || '')} ${w.region ? '· ' + escapeHtml(w.region) : ''}</div>
        <div class="flex items-center justify-between mt-1 text-xs text-stone-500">
          <span>${escapeHtml(w.date_drunk || '')}</span>
          ${renderRatingStars(w.rating)}
        </div>
      </div>`;
    list.appendChild(el);
  }
}

async function openDetail(id) {
  showLoading('読み込み中…');
  try {
    const res = await fetch('/api/wines/' + id);
    if (!res.ok) throw new Error();
    const w = await res.json();
    renderDetail(w);
    $('#detailModal').classList.remove('hidden');
  } finally { hideLoading(); }
}

function renderDetail(w) {
  $('#detailTitle').textContent = w.name + (w.vintage ? ' ' + w.vintage : '');
  const chips = [];
  if (w.region) chips.push(`<span class="chip bg-wine-100 text-wine-800 dark:bg-wine-800 dark:text-wine-100">${escapeHtml(w.region)}</span>`);
  if (w.grapes) chips.push(`<span class="chip bg-stone-200 text-stone-800 dark:bg-stone-700 dark:text-stone-100">${escapeHtml(w.grapes)}</span>`);
  if (w.producer) chips.push(`<span class="chip bg-stone-200 text-stone-800 dark:bg-stone-700 dark:text-stone-100">${escapeHtml(w.producer)}</span>`);

  const body = $('#detailBody');
  body.innerHTML = `
    ${w.image_url ? `<img src="${w.image_url}" class="w-full max-h-80 object-contain rounded-xl bg-stone-100 dark:bg-wine-900/40"/>` : ''}
    <div class="flex flex-wrap gap-1">${chips.join('')}</div>
    <div class="grid grid-cols-2 gap-2 text-sm">
      <div><span class="text-stone-500">日付：</span>${escapeHtml(w.date_drunk || '-')}</div>
      <div><span class="text-stone-500">評価：</span>${w.rating != null ? w.rating.toFixed(1) + ' / 10' : '-'}</div>
      <div><span class="text-stone-500">場所：</span>${escapeHtml(w.place || '-')}</div>
      <div><span class="text-stone-500">同行：</span>${escapeHtml(w.companions || '-')}</div>
    </div>
    ${section('テイスティングノート', w.tasting_notes)}
    ${section('ペアリング', w.pairing)}
    ${section('ワイン概要', w.overview)}
    ${section('投資・購入観点', w.investment_note)}
    ${w.raw_input ? section('元メモ', w.raw_input) : ''}
    <div class="flex gap-2 pt-2">
      <button data-act="edit" class="flex-1 btn-tap py-2 rounded-lg bg-stone-700 text-white">編集</button>
      <button data-act="delete" class="btn-tap px-4 py-2 rounded-lg bg-red-600 text-white">削除</button>
    </div>`;

  body.querySelector('[data-act="edit"]').onclick = () => renderEdit(w);
  body.querySelector('[data-act="delete"]').onclick = async () => {
    if (!confirm('削除しますか？')) return;
    await fetch('/api/wines/' + w.id, { method: 'DELETE' });
    $('#detailModal').classList.add('hidden');
    loadList();
  };
}

function section(title, content) {
  if (!content) return '';
  return `<div>
    <h3 class="text-sm font-semibold text-wine-700 dark:text-wine-300 mb-1">${title}</h3>
    <div class="text-sm leading-relaxed whitespace-pre-wrap">${nl2br(content)}</div>
  </div>`;
}

function renderEdit(w) {
  const body = $('#detailBody');
  const fields = [
    ['name', 'ワイン名', 'input'],
    ['vintage', 'ヴィンテージ', 'input'],
    ['producer', '生産者', 'input'],
    ['region', '産地', 'input'],
    ['grapes', '品種', 'input'],
    ['date_drunk', '飲んだ日', 'date'],
    ['place', '場所', 'input'],
    ['companions', '同行者', 'input'],
    ['rating', '評価 (10点)', 'number'],
    ['tasting_notes', 'テイスティングノート', 'textarea'],
    ['pairing', 'ペアリング', 'textarea'],
    ['overview', 'ワイン概要', 'textarea'],
    ['investment_note', '投資・購入観点', 'textarea'],
  ];
  body.innerHTML = `<form id="editForm" class="space-y-3">
    ${fields.map(([k, label, type]) => {
      const v = w[k] == null ? '' : w[k];
      if (type === 'textarea') {
        return `<div><label class="block text-sm font-medium mb-1">${label}</label>
          <textarea name="${k}" rows="4" class="w-full px-3 py-2 rounded-lg border border-stone-300 dark:border-wine-800 bg-white dark:bg-wine-900/40">${escapeHtml(v)}</textarea></div>`;
      }
      const inputType = type === 'date' ? 'date' : (type === 'number' ? 'number' : 'text');
      const step = type === 'number' ? 'step="0.1" min="0" max="10"' : '';
      return `<div><label class="block text-sm font-medium mb-1">${label}</label>
        <input name="${k}" type="${inputType}" ${step} value="${escapeHtml(v)}" class="w-full px-3 py-2 rounded-lg border border-stone-300 dark:border-wine-800 bg-white dark:bg-wine-900/40"/></div>`;
    }).join('')}
    <div class="flex gap-2 pt-2">
      <button type="button" data-act="cancel" class="flex-1 btn-tap py-2 rounded-lg bg-stone-500 text-white">キャンセル</button>
      <button type="submit" class="flex-1 btn-tap py-2 rounded-lg bg-wine-600 text-white font-semibold">保存</button>
    </div>
  </form>`;
  body.querySelector('[data-act="cancel"]').onclick = () => renderDetail(w);
  body.querySelector('#editForm').onsubmit = async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = {};
    for (const [k, v] of fd.entries()) {
      if (k === 'rating') payload[k] = v === '' ? null : parseFloat(v);
      else payload[k] = v;
    }
    showLoading('保存中…');
    try {
      const res = await fetch('/api/wines/' + w.id, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const updated = await res.json();
      renderDetail(updated);
      loadList();
    } finally { hideLoading(); }
  };
}

async function loadStats() {
  const res = await fetch('/api/wines/stats');
  const s = await res.json();
  $('#statTotal').textContent = s.total;
  $('#statAvg').textContent = s.avg_rating != null ? s.avg_rating.toFixed(2) : '-';
  renderBars('#statRegions', s.regions);
  renderBars('#statGrapes', s.grapes);
  renderBars('#statMonthly', s.monthly.map(m => ({ label: m.month, count: m.count })));
}

function renderBars(sel, items) {
  const container = $(sel);
  container.innerHTML = '';
  if (!items.length) { container.innerHTML = '<p class="text-stone-400 text-xs">データなし</p>'; return; }
  const max = Math.max(...items.map(i => i.count));
  for (const item of items) {
    const pct = (item.count / max) * 100;
    const row = document.createElement('div');
    row.innerHTML = `
      <div class="flex items-center justify-between text-xs mb-0.5">
        <span class="truncate">${escapeHtml(item.label)}</span>
        <span class="text-stone-500">${item.count}</span>
      </div>
      <div class="h-2 bg-stone-200 dark:bg-wine-900 rounded-full overflow-hidden">
        <div class="h-full bg-wine-500" style="width:${pct}%"></div>
      </div>`;
    container.appendChild(row);
  }
}

// --- Form handlers ---
$('#pickImageBtn').onclick = () => $('#imageInput').click();

$('#imageInput').onchange = (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    $('#imgPreview').src = reader.result;
    $('#imgPreview').classList.remove('hidden');
  };
  reader.readAsDataURL(file);
  $('#analyzeBtn').disabled = false;
  $('#imgStatus').textContent = file.name;
  state.labelImagePath = null;
};

$('#analyzeBtn').onclick = async () => {
  const file = $('#imageInput').files?.[0];
  if (!file) return;
  showLoading('ラベル解析中…');
  try {
    const fd = new FormData();
    fd.append('image', file);
    const res = await fetch('/api/wines/analyze-label', { method: 'POST', body: fd });
    if (!res.ok) throw new Error('解析失敗');
    const data = await res.json();
    state.labelImagePath = data.image_path;
    const form = $('#wineForm');
    for (const k of ['name', 'vintage', 'producer', 'region', 'grapes']) {
      if (data[k] && form[k] && !form[k].value) form[k].value = data[k];
    }
    $('#imgStatus').textContent = '✓ 自動入力しました';
  } catch (e) {
    alert('ラベル解析に失敗: ' + e.message);
  } finally { hideLoading(); }
};

$('#wineForm').onsubmit = async (e) => {
  e.preventDefault();
  const form = e.target;
  if (!form.name.value.trim()) return;
  const fd = new FormData(form);
  const file = $('#imageInput').files?.[0];
  if (state.labelImagePath) {
    fd.append('image_path', state.labelImagePath);
  } else if (file) {
    fd.append('image', file);
  }
  $('#submitBtn').disabled = true;
  showLoading('Claude で分析生成中…（15〜30秒）');
  try {
    const res = await fetch('/api/wines', { method: 'POST', body: fd });
    if (!res.ok) {
      const err = await res.text();
      throw new Error(err);
    }
    form.reset();
    $('#imgPreview').classList.add('hidden');
    $('#imgStatus').textContent = '';
    $('#analyzeBtn').disabled = true;
    state.labelImagePath = null;
    switchTab('list');
  } catch (e) {
    alert('保存失敗: ' + e.message);
  } finally {
    $('#submitBtn').disabled = false;
    hideLoading();
  }
};

// --- Events ---
$$('.tab-btn').forEach(b => b.onclick = () => switchTab(b.dataset.tab));

let searchTimer;
$('#searchInput').oninput = (e) => {
  clearTimeout(searchTimer);
  state.search = e.target.value;
  searchTimer = setTimeout(loadList, 250);
};
$('#sortSelect').onchange = (e) => { state.sort = e.target.value; loadList(); };

$('#closeDetail').onclick = () => $('#detailModal').classList.add('hidden');
$('#detailModal').onclick = (e) => { if (e.target.id === 'detailModal') $('#detailModal').classList.add('hidden'); };

$('#themeToggle').onclick = () => {
  document.documentElement.classList.toggle('dark');
  try { localStorage.setItem('wine-theme', document.documentElement.classList.contains('dark') ? 'dark' : 'light'); } catch {}
};

(function initTheme() {
  try {
    const t = localStorage.getItem('wine-theme');
    if (t === 'light') document.documentElement.classList.remove('dark');
    else document.documentElement.classList.add('dark');
  } catch {}
})();

loadList();
