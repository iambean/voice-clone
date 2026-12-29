'use strict';
const prefs = JSON.parse(document.documentElement.dataset.studio || '{}');
const storageNamespace = prefs.storageNamespace || 'communityStudio';
const podcastPage = new URLSearchParams(location.search).get('view') === 'podcast';
const shelfPage = new URLSearchParams(location.search).get('view') === 'books';
const el = (t) => document.createElement(t);
const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)],
  audio = $('#audio'),
  modal = $('#modal');
const PATH = {
  sound: 'M3 10v4m4-9v14m5-17v20m5-15v10m4-7v4',
  edit: 'm4 16 12-12 4 4-12 12H4zM13 7l4 4',
  play: 'M6 4v16l14-8z',
  pause: 'M6 5h4v14H6zM14 5h4v14h-4z',
  prev: 'M5 5v14M19 5v14L8 12z',
  next: 'M19 5v14M5 5v14l11-7z',
  plus: 'M4 12h16M12 4v16',
  undo: 'M4 10h10a6 6 0 0 1 6 6v2M9 5l-5 5 5 5',
  redo: 'M20 10H10a6 6 0 0 0-6 6v2M15 5l5 5-5 5',
  more: 'M4 12h.1M12 12h.1M20 12h.1',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3q-1 .5-1 2m0 3v.1',
  save: 'M12 3v11m-4-4 4 4 4-4M4 15v5h16v-5',
  history: 'M3 5v5h5M3 10a9 9 0 1 1 1 7m8-10v5l3 2',
  close: 'M6 6l12 12M6 18 18 6',
  paste: 'M8 5H5v16h14V5h-3M8 3h8v5H8zM9 12h6m-6 4h5',
  spark: 'm10 3 2.3 6.7L19 12l-6.7 2.3L10 21l-2.3-6.7L1 12l6.7-2.3zM19 2v5m-2.5-2.5h5',
};
const icon = (k, n = 17) =>
  '<svg width="' +
  n +
  '" height="' +
  n +
  '" viewBox="0 0 24 24" fill="' +
  (['play', 'pause', 'next', 'prev'].includes(k) ? 'currentColor' : 'none') +
  '" stroke="currentColor" stroke-width="' +
  (k === 'more' ? 3.5 : 1.8) +
  '" stroke-linecap="round" stroke-linejoin="round"><path d="' +
  PATH[k] +
  '"/></svg>';
function portrait(r) {
  let j = r === 'Serena',
    h = j ? '#37314f' : '#89442f';
  return (
    '<svg class="portrait" viewBox="0 0 40 40"><rect width="40" height="40" fill="' +
    (j ? '#d9d6ff' : '#fbe2c2') +
    '"/><path fill="' +
    h +
    '" d="M7 33Q2 5 19 5Q36 4 33 34Z"/><path fill="' +
    (j ? '#7968e6' : '#dd7943') +
    '" d="M4 40Q6 29 20 29Q34 29 36 40Z"/><path fill="#ffcfad" d="M17 27v5q3 5 6 0v-5M10 18Q10 8 20 8T30 18V21Q29 30 20 30T10 21Z"/><path fill="' +
    h +
    '" d="' +
    (j
      ? 'M8 20Q6 7 19 6Q33 5 32 23Q24 19 20 11Q16 18 8 20'
      : 'M7 20Q8 4 21 5Q34 6 32 20L27 15V18L19 14V17L11 16Z') +
    '"/><g fill="#382e3d"><circle cx="15.5" cy="21" r="1.05"/><circle cx="24.5" cy="21" r="1.05"/></g><path d="M18 25q2 2 4 0" stroke="#af5a50" fill="none" stroke-linecap="round"/></svg>'
  );
}
const esc = (s) =>
  String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');

let book = [],
  styles = [],
  records = [],
  indexReady = false,
  baseReady = false,
  installing = false,
  state,
  pending,
  versions = [],
  past = [],
  future = [],
  files = [],
  refUrl;
let mode = 'B',
  busy = false,
  notice,
  pollTimer,
  playTimer,
  playId = '',
  chain = false,
  status = {},
  cursor = null;
const singlePage = !shelfPage && !podcastPage;
const featuredIds = ['vivian', 'serena', 'uncle_fu'];
const preferredVoice = () => getVoice(prefs.defaultVoice)?.id || getVoice('vivian')?.id || book[0]?.id || '';
const baseVoice = (x) => x.model === 'qwen' && getVoice(x.voice)?.clone;
const key = storageNamespace + (singlePage ? '.single.1' : '.document.1'),
  clone = structuredClone,
  rows = () => state.list,
  cur = () => rows()[state.sel],
  num = (i) => String(i + 1).padStart(2, '0');
const popular = ['自然', '愤怒', '兴奋', '激昂', '冷漠'],
  palette = [
    ['#197866', '#e4f5ee'],
    ['#c44a3c', '#ffece7'],
    ['#ae630e', '#fff1db'],
    ['#7044c0', '#f0e8ff'],
    ['#416797', '#e5effb'],
  ];
const getVoice = (id) => book.find((v) => v.id === id),
  name = (id) => getVoice(id)?.name || '缺少声线';
const options = (arr, val) =>
  arr
    .map(([id, title]) => `<option value="${esc(id)}" ${val === id ? 'selected' : ''}>${esc(title)}</option>`)
    .join('');
const sources = () => [...new Set(records.map((e) => e.source))];
const fileURL = (f) => '/audio/' + encodeURIComponent(f),
  takeURL = (id) => '/takes/' + encodeURIComponent(id);
function face(id) {
  if (id === prefs.defaultVoice && getVoice(id)?.clone) return portrait('Serena');
  if (id === 'vivian' || id === 'serena') return portrait(name(id));
  return `<span class="portrait letter" style="background:${voiceTraits[id]?.[3] || '#e2e6ff'}">${esc(name(id).slice(0, 1))}</span>`;
}
function defaultModel(id) {
  if (!getVoice(id)?.clone || baseReady) return 'qwen';
  return indexReady ? 'index' : modelState.fish ? 'fish' : 'qwen';
}
function reconcileVoice(row) {
  const clone = getVoice(row.voice)?.clone;
  const ready = clone
    ? row.model === 'qwen'
      ? baseReady
      : row.model === 'index'
        ? indexReady
        : row.model === 'fish' && modelState.fish
    : row.model === 'qwen';
  if (!ready) row.model = defaultModel(row.voice);
}
function updateSetup() {
  $('#setup').textContent =
    book.length === 0
      ? '从「模型管理」安装内置人物，或在「人物管理」添加自己的声音。'
      : book.some((v) => v.clone) && !baseReady && !indexReady && !modelState.fish
        ? '请在「模型管理」安装 Qwen Base、IndexTTS-2 或 Fish。'
        : '';
}
function lineDefaults() {
  return {
    id: crypto.randomUUID(),
    voice: preferredVoice(),
    model: defaultModel(preferredVoice()),
    source: sources().includes(prefs.defaultSource) ? prefs.defaultSource : '',
    style: '自然',
    strength: 100,
    text: '',
    speed: 1,
    pitch: 0,
    gain: 0,
    pan: 0,
    gap: 0.35,
    start: 0,
  };
}
function fresh() {
  return {
    title: singlePage ? '单句试听' : '未命名播客',
    sel: 0,
    list: [lineDefaults()],
    mode: 'dialog',
    fmt: 'wav',
    temp: 0.72,
    pause: 300,
    norm: true,
  };
}
function note(text) {
  const node = $('#toast');
  clearTimeout(notice);
  node.textContent = text;
  notice = setTimeout(() => (node.textContent = ''), 4200);
}
function mark() {
  past.push(clone(state));
  if (past.length > 60) past.shift();
  future = [];
}
function undo(back) {
  const s = back ? past : future;
  if (!s.length) return;
  (back ? future : past).push(clone(state));
  state = s.pop();
  draw();
  reveal();
}
function persist() {
  if (shelfPage) return;
  try {
    localStorage.setItem(key, JSON.stringify({ state, pending, versions, mode }));
  } catch {
    note('浏览器存储不足，草稿未保存。请导出剧本。');
  }
}
function save() {
  persist();
  if ($('#singleCount')) $('#singleCount').textContent = cur().text.length + ' / 3000 字符';
  $('.meta').textContent = rows().length + ' 句 · ' + rows().reduce((a, x) => a + x.text.length, 0) + ' 字';
  const clear = $('#clearScript');
  if (clear) clear.disabled = rows().length === 1 && !cur().text;
  $('#undo').disabled = !past.length;
  $('#redo').disabled = !future.length;
  $('#versions').innerHTML = icon('history') + (singlePage ? '试听记录' : '版本记录');
}
function fields(r) {
  let { id, take, signature, cloneModel, ...body } = r;
  return body;
}
function signature(r, doc = state) {
  let { gap, start, ...params } = fields(r);
  return JSON.stringify([
    params,
    doc.temp,
    doc.pause,
    doc.norm,
    r.model === 'index' ? records.filter((e) => e.source === r.source).map((e) => e.id) : [],
  ]);
}
function ready(r) {
  return r.take && signature(r) === r.signature;
}
function wholeKey(doc = state) {
  return JSON.stringify([
    doc.mode,
    doc.fmt,
    doc.list.map((r) => [signature(r, doc), r.take, r.gap, r.start]),
  ]);
}
function wholeReady() {
  return state.master && state.master.key === wholeKey();
}
function reset() {
  playbackGeneration++;
  pendingPreview = '';
  clearTimeout(playTimer);
  chain = false;
  playId = '';
  audio.pause();
  audio.removeAttribute('src');
  audio.load();
  if (activeBlob) URL.revokeObjectURL(activeBlob);
  activeBlob = '';
}
function playUI() {
  if (!state || shelfPage) return;
  const isWhole = playId === 'whole',
    i = state.sel,
    x = cur(),
    live = playId && (pendingPreview || !audio.paused);
  $('#playing').textContent = isWhole
    ? '全篇 · ' + state.title
    : (singlePage ? '' : num(i) + '　') +
      name(x.voice) +
      ' · ' +
      (baseVoice(x) && !/[【\[]/.test(x.text) && x.style === '自然' ? '原声' : emotionSummary(x));
  const msg = status.phase === 'busy' || status.phase === 'error' ? status.msg : null;
  const kind = $('#kind');
  kind.textContent =
    msg ||
    (isWhole ? '已生成播客' : ready(x) ? '当前句已生成' : x.take ? '设置已改，请重新生成' : '当前句待生成');
  if (pendingPreview) kind.textContent = '正在加载试听…';
  kind.title = kind.textContent;
  const file = isWhole
    ? state.master?.file
    : singlePage && ready(x)
      ? versions.find((v) => v.doc.list[0]?.take === x.take)?.job
      : null;
  const dl = $('#download');
  dl.hidden = !file && !ready(x);
  if (!dl.hidden) {
    dl.href = file ? fileURL(file) : takeURL(x.take);
    dl.download = file || state.title + '-' + num(i) + '.wav';
  }
  $('#play').innerHTML = icon(live ? 'pause' : 'play', 20);
  $('#prev').disabled = !i;
  $('#next').disabled = i === rows().length - 1;
  $('#all').textContent = chain
    ? '停止连播'
    : isWhole && live
      ? '暂停全篇'
      : wholeReady()
        ? '播放全篇'
        : '连播全篇';
  $('#publishRecording').disabled = busy;
  $('#whole').textContent = busy ? '合成中…' : state.mode === 'mix' ? '生成混音' : '生成播客';
  const blank = rows().some((r) => !r.text.trim());
  const count = rows().reduce((n, r) => n + r.text.length, 0);
  const rendered = rows().filter(ready).length;
  $('#whole').disabled = busy || blank || count > 3000 || rows().some((r) => !getVoice(r.voice));
  $('#whole').title = blank
    ? '请先填写空白台词'
    : count > 3000
      ? '全篇超过 3000 字符'
      : '复用已有录音，生成其余台词';
  $('#lineCount').textContent =
    (count > 3000 ? '超出 ' + (count - 3000) + ' 字符' : rendered + ' / ' + rows().length + ' 句已生成') +
    ' · ' +
    state.fmt.toUpperCase();
  $('#lineCount').classList.toggle('err', count > 3000);
  $('#play').disabled = !playId && !ready(x);
  $('#all').disabled = !wholeReady() && !chain && (state.mode === 'mix' || rendered !== rows().length);
  $('#all').title = $('#all').disabled ? '请先生成播客或逐句合成' : '播放全篇';
  if (!msg && !x.text.trim()) kind.textContent = '输入台词后即可生成';
  if (!msg && ready(x) && singlePage) kind.textContent = '已生成 · 可下载或重新生成';
  if (!msg && x.text.trim() && !ready(x))
    kind.textContent = x.take ? '已修改 · 重新生成本句' : '待生成 · 点击生成试听';
  $('#play').setAttribute('aria-label', live ? '暂停' : '播放');
  $('#wave').setAttribute('aria-disabled', String(!playId));
  $$('.make').forEach((b) => {
    b.disabled = busy || !x.text.trim() || !getVoice(x.voice);
    b.innerHTML =
      icon('spark') +
      (busy
        ? '合成中…'
        : singlePage
          ? ready(x)
            ? '重新生成'
            : '生成试听'
          : ready(x)
            ? '重新生成本段'
            : '生成本段');
  });
  $$('.line .play').forEach((b) => {
    const r = rows()[+b.dataset.i];
    const on = live && playId === r.id;
    b.classList.toggle('on', !!on);
    b.classList.toggle('fresh', !ready(r));
    b.title = ready(r) ? '试听当前句' : '生成并试听本句';
    b.setAttribute('aria-label', '第' + (Number(b.dataset.i) + 1) + '句 · ' + b.title);
    b.innerHTML = icon(on ? 'pause' : ready(r) ? 'play' : 'spark', 15);
    b.disabled = !ready(r) && (busy || !r.text.trim());
  });
}
function timeUI() {
  let duration = Number.isFinite(audio.duration) ? audio.duration : 0,
    t = audio.currentTime || 0;
  const clock = (t) => Math.floor(t / 60) + ':' + String(Math.floor(t % 60)).padStart(2, '0');
  $('#wave').setAttribute('aria-valuenow', String(duration ? Math.round((t / duration) * 100) : 0));
  $('#clock').textContent = clock(t) + ' / ' + clock(duration);
  $$('.wave i').forEach((b, i) => b.classList.toggle('hit', duration && i / 120 < t / duration));
}
function waveform(url, blob) {
  let wave = $('#wave');
  wave.replaceChildren(...Array.from({ length: 120 }, () => document.createElement('i')));
  if (!url) return;
  const token = playbackGeneration;
  const bytes = blob
    ? blob.arrayBuffer()
    : fetch(url, { headers: { Range: 'bytes=0-19999999' } }).then((r) => {
        const total = Number((r.headers.get('content-range') || '').split('/')[1]);
        if (total > 20000000) {
          r.body.cancel();
          throw Error('音频过长，跳过波形');
        }
        return r.arrayBuffer();
      });
  bytes
    .then(async (data) => {
      if (data.byteLength > 20e6 || playbackGeneration !== token) return;
      const ctx = new OfflineAudioContext(1, 1, 24000);
      const out = await ctx.decodeAudioData(data);
      if (playbackGeneration !== token) return;
      const a = out.getChannelData(0),
        n = Math.floor(a.length / 120);
      $$('.wave i').forEach((b, i) => {
        let m = 0;
        for (let k = 0; k < n; k++) m = Math.max(m, Math.abs(a[i * n + k]));
        b.style.height = 100 * Math.sqrt(m) + '%';
      });
    })
    .catch(() => {});
}
// Immutable takes only. Never persist private audio or prefetch full exports.
const previews = new Map();
const maxPreviewBytes = 1024 * 1024;
let activeBlob = '',
  pendingPreview = '',
  playbackGeneration = 0;

function preview(url, background = false) {
  if (previews.has(url)) {
    const hit = previews.get(url);
    previews.delete(url);
    previews.set(url, hit);
    return hit;
  }
  if (background && [...previews.values()].filter((e) => !e.blob).length >= 2) return;
  const controller = new AbortController();
  const entry = { controller };
  previews.set(url, entry);
  while (previews.size > 6) {
    const victim = [...previews.keys()].find((k) => k !== pendingPreview);
    previews.get(victim).controller.abort();
    previews.delete(victim);
  }
  const timeout = setTimeout(() => controller.abort(), 8000);
  entry.promise = fetch(url, {
    signal: controller.signal,
    redirect: 'error',
    cache: 'no-store',
    priority: background ? 'low' : 'high',
  })
    .then(async (res) => {
      const bytes = Number(res.headers.get('Content-Length'));
      if (
        !res.ok ||
        !res.headers.get('Content-Type')?.startsWith('audio/') ||
        !bytes ||
        bytes > maxPreviewBytes
      ) {
        controller.abort();
        return null;
      }
      const blob = await res.blob();
      if (blob.size !== bytes) return null;
      entry.blob = blob;
      return blob;
    })
    .catch(() => null)
    .finally(() => {
      clearTimeout(timeout);
      if (!entry.blob && previews.get(url) === entry) previews.delete(url);
    });
  return entry;
}

function warmLines(skipCurrent = false) {
  if (shelfPage || document.hidden || navigator.connection?.saveData) return;
  const list = rows();
  const next = state.sel + 1 < list.length ? state.sel + 1 : state.sel - 1;
  for (const i of skipCurrent ? [next] : [state.sel, next]) {
    const row = list[i];
    if (row && ready(row) && row.text.length <= 48) preview(takeURL(row.take), true);
  }
}

function listen(url, id) {
  const generation = ++playbackGeneration;
  playId = id;
  const start = (blob) => {
    if (generation !== playbackGeneration) return;
    pendingPreview = '';
    if (activeBlob) URL.revokeObjectURL(activeBlob);
    activeBlob = '';
    audio.src = blob ? (activeBlob = URL.createObjectURL(blob)) : url;
    audio.play().catch((e) => {
      if (generation !== playbackGeneration || e.name === 'AbortError') return;
      if (e.name === 'NotAllowedError') return note('音频已就绪，请点播放');
      reset();
      paint();
      note('音频加载失败，请重试');
    });
    // Start playback first. The waveform reads the same bytes as the player.
    if (blob) waveform(url, blob);
    else {
      waveform(null);
      // Native streaming for large takes and exports gets the first request.
      const drawWave = () => {
        if (generation === playbackGeneration) waveform(url);
      };
      audio.addEventListener('playing', drawWave, { once: true });
    }
    playUI();
  };
  if (id === 'whole' || cur().text.length > 48) return start(null);
  pendingPreview = url;
  const entry = preview(url);
  if (entry.blob) return start(entry.blob);
  playUI();
  entry.promise.then(start);
}
function playLine(i, continuous = false) {
  if (state.sel !== i) select(i);
  if (!ready(cur())) {
    make(false);
    return;
  }
  if (playId === cur().id && !continuous) {
    toggle();
    return;
  }
  reset();
  chain = continuous;
  listen(takeURL(cur().take), cur().id);
}
function toggle() {
  clearTimeout(playTimer);
  if (pendingPreview) {
    reset();
    paint();
    return;
  }
  if (!playId && !ready(cur())) return note('请先生成当前句，再试听');
  if (!playId) return playLine(state.sel);
  if (audio.paused) audio.play().catch(() => note('无法播放'));
  else audio.pause();
}
function all() {
  if (playId === 'whole') return toggle();
  if (chain) {
    reset();
    paint();
    return;
  }
  if (wholeReady()) {
    reset();
    listen(fileURL(state.master.file), 'whole');
    return;
  }
  if (state.mode === 'mix' || rows().some((r) => !ready(r)))
    return note('请先点「生成播客」或「生成混音」，已有录音会自动复用');
  playLine(0, true);
  reveal();
}
audio.onloadedmetadata = audio.ontimeupdate = timeUI;
audio.onplay = audio.onpause = playUI;
audio.onplaying = () => warmLines(playId !== 'whole');
window.addEventListener('pagehide', () => {
  for (const entry of previews.values()) entry.controller.abort();
  previews.clear();
  if (activeBlob || pendingPreview) {
    reset();
    paint();
  }
});
audio.onended = () => {
  if (chain && state.sel + 1 < rows().length)
    playTimer = setTimeout(() => {
      playLine(state.sel + 1, true);
      reveal();
    }, cur().gap * 1000);
  else {
    chain = false;
    playUI();
  }
};
function setBusy(s) {
  status = s;
  busy = s.phase === 'busy';
  playUI();
}
async function make(full = false) {
  if (busy) return;
  if (singlePage) full = false;
  const doc = clone(state),
    list = full ? doc.list : [doc.list[doc.sel]];
  if (list.some((r) => !getVoice(r.voice))) return note('人物已删除，请重新选择声线');
  if (
    list.some(
      (r) => !modelState[r.model === 'qwen' ? (getVoice(r.voice)?.clone ? 'base' : 'custom') : r.model],
    )
  )
    return note('请先在模型管理安装相应模型');
  if (list.some((r) => !r.text.trim())) return note('请先填写空白台词或将它删除');
  if (modal.open) modal.close();
  const { fmt, temp, pause, norm } = doc;
  const publishAudio = Boolean((singlePage || full) && $('#publishRecording').checked);
  const cfg = {
    publishAudio,
    recordingName: singlePage ? '单句试听' : state.title,
    mode: full ? doc.mode : 'solo',
    fmt,
    temp,
    pause,
    norm,
    lines: list.map((r) => ({ ...fields(r), take: full && ready(r) ? r.take : null })),
  };
  reset();
  setBusy({ phase: 'busy', msg: '提交合成…' });
  try {
    const res = await api('/generate', cfg);
    if (publishAudio) $('#publishRecording').checked = false;
    pending = { doc, full, job: res.job, takes: res.takes, signatures: list.map((r) => signature(r, doc)) };
    persist();
    poll();
  } catch (e) {
    setBusy({});
    note(e.message);
  }
}
function finish() {
  const { doc, full, job, takes, signatures } = pending,
    original = full ? doc.list : [doc.list[doc.sel]];
  let matched = true;
  original.forEach((r, i) => {
    r.take = takes[i];
    r.signature = signatures[i];
    const live = rows().find((v) => v.id === r.id);
    if (live && signature(live) === r.signature) {
      live.take = r.take;
      live.signature = r.signature;
    } else matched = false;
  });
  if (full) {
    doc.master = { key: wholeKey(doc), file: job };
    matched = matched && wholeKey() === doc.master.key;
    if (matched) state.master = doc.master;
  }
  if (status.msg?.includes('iCloud')) note(status.msg);
  versions.unshift({ doc, full, job });
  versions = versions.slice(0, 25);
  pending = null;
  save();
  paint();
  if (matched && !modal.open && (full || cur().id === original[0].id)) {
    if (full) listen(fileURL(job), 'whole');
    else playLine(state.sel);
  } else note('合成完成，在版本记录中试听');
}
async function poll() {
  clearTimeout(pollTimer);
  try {
    const s = await api('/status');
    files = s.files;
    setBusy(s);
    await reconcileModels(s);
    if (pending && (s.file === pending.job || files.includes(pending.job))) finish();
    else if (pending && s.phase !== 'busy') {
      pending = null;
      persist();
      note(s.msg || '合成已中断');
    }
    if ($('#bookList')) await refreshBooks();
  } catch (e) {
    note('暂时连接不上本机服务，正在重试');
    pollTimer = setTimeout(poll, 3000);
    return;
  }
  if (busy || shelfPage || $('#modelCards')) pollTimer = setTimeout(poll, busy ? 1000 : 5000);
}

function stopDialogAudio() {
  for (const a of modal.querySelectorAll('audio')) a.pause();
}
function show(title, body) {
  stopDialogAudio();
  modal.innerHTML = `<div class="between"><h3>${title}</h3><button class="ico" onclick="modal.close()" aria-label="关闭">${icon('close')}</button></div>${body}`;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
const voiceTraits = {
  vivian: ['女声', '普通话', '明亮清脆', '#fbdfc5'],
  serena: ['女声', '普通话', '轻柔温暖', '#fbe2eb'],
  uncle_fu: ['男声', '普通话', '成熟低沉', '#d8ebe7'],
  eric: ['男声', '四川话', '活泼微哑', '#ffebc9'],
  dylan: ['男声', '北京话', '清亮自然', '#dae6ff'],
  ryan: ['男声', '英语', '节奏鲜明', '#e8defe'],
  aiden: ['男声', '美式英语', '阳光清晰', '#d7eee0'],
  ono_anna: ['女声', '日语', '轻快俏皮', '#ffdfd9'],
  sohee: ['女声', '韩语', '温润细腻', '#e3e1ff'],
};
function sampleURL(v) {
  return (v.clone ? '/voices/' : '/samples/') + encodeURIComponent(v.id);
}
function voiceInfo(v) {
  return v.clone ? '我的克隆 · 参考原声' : voiceTraits[v.id]?.slice(0, 3).join(' · ') || '内置角色';
}
function replaceRole(from, to) {
  if (!podcastPage || from === to || !getVoice(to)) return;
  const affected = rows().filter((r) => r.voice === from);
  if (!affected.length) return;
  const fallback = defaultModel(to);
  const cloneTarget = getVoice(to).clone;
  const incompatible =
    cloneTarget && rows().findIndex((r) => r.voice === from && /[【\[]\s*情感\s*[:：]/.test(r.text));
  if (cloneTarget && incompatible >= 0) {
    $('#roleHint').textContent =
      '第 ' + (incompatible + 1) + ' 句含自定义情感描述，改用预设标签后才能换成克隆人物。';
    return;
  }
  if (cloneTarget && fallback === 'qwen' && !baseReady) {
    $('#roleHint').textContent = '请先在模型管理中安装一个支持克隆的模型。';
    return;
  }
  mark();
  for (const row of affected) {
    row.voice = to;
    reconcileVoice(row);
    if (row.model !== 'index') row.source = '';
    row.take = row.signature = null;
  }
  delete state.master;
  modal.close();
  draw();
  note('已将 ' + name(from) + ' 的 ' + affected.length + ' 句换为 ' + name(to) + '，可撤销');
}

function showVoices(forBook = false, replaceAll = false) {
  const selected = forBook ? $('#nvoice').value : cur().voice;
  const counts = new Map();
  if (podcastPage) for (const r of rows()) counts.set(r.voice, (counts.get(r.voice) || 0) + 1);
  const scope = podcastPage
    ? `<label class="roleScope">替换范围<select id="roleScope">
        <option value="">仅第 ${num(state.sel)} 句</option>
        ${options(
          [...counts].map(([id, n]) => [id, name(id) + ' · 全部 ' + n + ' 句']),
          replaceAll ? selected : '',
        )}
      </select></label><small id="roleHint" role="status"></small>`
    : `<p>试听后选择，应用到${forBook ? '本书旁白' : '单句'}。内置角色统一试听中文，克隆声线播放参考原声。</p>`;
  show(
    replaceAll ? '替换角色' : '人物管理',
    `${scope}
    <div class="filterRow"><input type="search" id="voiceSearch" placeholder="搜索名称、音色或语言" aria-label="搜索声线">
    <select id="voiceType" aria-label="声线类别"><option value="">全部声线</option><option>我的克隆</option><option>内置角色</option><option>男声</option><option>女声</option></select></div>
    <div class="filterRow" id="voiceResults"><small role="status"></small><button class="primary" id="new">＋ 添加声线</button></div>
    <div id="voiceList" class="list"></div><button class="border" id="moreVoices">展开更多人物</button>
    <div class="samplePlayer"><small id="sampleName">点击试听，对比不同声线</small><audio controls id="voicePlayer" preload="none"></audio></div>`,
  );
  const player = $('#voicePlayer'),
    list = $('#voiceList');
  let current = '';
  function playback() {
    for (const btn of list.querySelectorAll('.audition')) {
      const on = current === btn.dataset.id && !player.paused;
      btn.innerHTML = icon(on ? 'pause' : 'play', 13) + (on ? '暂停' : '试听');
      btn.setAttribute('aria-pressed', String(on));
    }
  }
  player.onplay = player.onpause = playback;
  let expanded = false;
  for (const v of book) {
    const row = el('div');
    row.dataset.common = String(v.clone || featuredIds.includes(v.id) || v.id === selected);
    row.className = 'voiceRow' + (selected === v.id ? ' selected' : '');
    row.dataset.search = (
      v.name +
      ' ' +
      voiceInfo(v) +
      ' ' +
      (v.clone ? '我的克隆' : '内置角色')
    ).toLowerCase();
    row.innerHTML =
      face(v.id) +
      `<div class="vName"><b>${esc(v.name)}</b><small>${esc(voiceInfo(v))}</small></div>
      <button class="audition" aria-label="试听 ${esc(v.name)}"></button><button class="choose">${selected === v.id ? '已选择' : '选择'}</button>`;
    let btn = row.querySelector('.audition');
    if (v.sample === false) {
      btn.disabled = true;
      btn.title = '请在模型管理中生成试听';
    }
    btn.dataset.id = v.id;
    btn.onclick = () => {
      if (current === v.id && !player.paused) return player.pause();
      if (current !== v.id) {
        current = v.id;
        player.src = sampleURL(v);
      }
      $('#sampleName').textContent = v.name + (v.clone ? ' · 参考原声' : ' · 窗外的雨停了，我们出去走走吧。');
      player.play().catch((e) => {
        if (e.name !== 'AbortError' && current === v.id)
          $('#sampleName').textContent = '无法播放，请检查本地录音';
      });
    };
    row.querySelector('.choose').onclick = () => {
      const from = $('#roleScope')?.value;
      if (from) return replaceRole(from, v.id);
      modal.close();
      if (forBook) {
        $('#nvoice').innerHTML = voiceOpts(v.id);
        if (v.id !== selected) $('#nvoice').dispatchEvent(new Event('change'));
      } else if (v.id !== selected) setVoice(v.id);
    };
    if (v.clone) {
      const manage = el('button');
      manage.className = 'manageVoice';
      manage.title = '改名或删除 ' + v.name;
      manage.innerHTML = icon('more');
      manage.onclick = () => editVoice(v, forBook);
      row.append(manage);
    }
    list.append(row);
  }
  playback();
  function filter() {
    let count = 0;
    const filtering = !!($('#voiceSearch').value.trim() || $('#voiceType').value);
    $('#moreVoices').hidden = filtering || !list.querySelector('[data-common="false"]');
    $('#moreVoices').textContent = expanded ? '收起更多人物' : '展开更多人物';
    for (const row of list.children) {
      row.hidden = ![$('#voiceSearch').value.trim().toLowerCase(), $('#voiceType').value].every((q) =>
        row.dataset.search.includes(q),
      );
      if (!filtering && !expanded && row.dataset.common === 'false') row.hidden = true;
      if (!row.hidden) count++;
    }
    $('#voiceResults small').textContent = count ? count + ' 条声线' : '未找到匹配的声线';
    list.scrollTop = 0;
  }
  $('#moreVoices').onclick = () => {
    expanded = !expanded;
    filter();
  };
  $('#voiceSearch').oninput = $('#voiceType').onchange = filter;
  function updateScope() {
    const from = $('#roleScope')?.value;
    if (podcastPage) {
      $('#roleHint').textContent = from
        ? '保留台词、情绪和停顿，替换后可撤销。'
        : '默认仅改本句，可切换为全部台词。';
      for (const row of list.children) {
        const id = row.querySelector('.audition').dataset.id;
        const same = id === (from || selected);
        const btn = row.querySelector('.choose');
        row.classList.toggle('selected', same);
        row.dataset.common = String(getVoice(id).clone || featuredIds.includes(id) || counts.has(id));
        btn.disabled = same;
        btn.textContent = from
          ? same
            ? '原角色'
            : '替换 ' + counts.get(from) + ' 句'
          : same
            ? '已选择'
            : '选择';
        btn.setAttribute('aria-label', btn.textContent + ' · ' + name(id));
      }
    }
    filter();
  }
  if (podcastPage) $('#roleScope').onchange = updateScope;
  updateScope();
  $('#new').onclick = () => {
    modal.close();
    $('#voiceImport').dataset.target = forBook ? 'book' : 'script';
    $('#voiceImport').showModal();
  };
}
function editVoice(v, forBook) {
  const keep = prefs.archiveVoices || v.linked;
  const deletion = keep
    ? '删除只会从人物列表移除，保留本地录音与转写。'
    : '删除会永久移除本地参考录音和转写。';
  show(
    '管理人物',
    `<label>人物名称<input type="text" id="renameVoice" maxlength="40" value="${esc(v.name)}"></label>
 <p>${deletion}已生成的音频保留。</p>
 <div class="between"><button class="danger" id="removeVoice">删除人物</button><button class="border" id="returnList">返回</button><button class="primary" id="updateVoice">保存名称</button></div><p class="err" id="manageMsg"></p>`,
  );
  $('#returnList').onclick = () => showVoices(forBook);
  async function manage(action) {
    if (
      action === 'delete' &&
      !confirm(
        (keep ? '从人物库移除「' : '永久删除本地录音与转写「') +
          v.name +
          '」？使用该人物的台词需重新选择声音。',
      )
    )
      return;
    try {
      const old = forBook ? $('#nvoice').value : null;
      await api('/voices/manage', { id: v.id, action, name: $('#renameVoice').value });
      await loadVoices();
      if (forBook) {
        $('#nvoice').innerHTML = voiceOpts(getVoice(old) ? old : preferredVoice());
        $('#nvoice').dispatchEvent(new Event('change'));
      } else {
        if (singlePage && !getVoice(cur().voice)) setVoice(preferredVoice());
        draw();
      }
      showVoices(forBook);
    } catch (e) {
      $('#manageMsg').textContent = e.message;
    }
  }
  $('#removeVoice').onclick = () => manage('delete');
  $('#updateVoice').onclick = () => manage('rename');
}
function setVoice(id) {
  const x = cur();
  if (id === x.voice) return;
  mark();
  x.voice = id;
  reconcileVoice(x);
  if (baseVoice(x)) {
    x.style = '自然';
    x.strength = 100;
  }
  refreshLine();
}
function voiceOpts(id) {
  const shown = book.filter((v) => v.clone || featuredIds.includes(v.id) || v.id === id);
  return (
    options(
      shown.map((v) => [v.id, v.clone ? name(v.id) : v.name + ' · ' + (voiceTraits[v.id]?.[1] || '内置')]),
      id,
    ) + (shown.length < book.length ? '<option value="more">更多人物…</option>' : '')
  );
}
function modelOpts(x) {
  const clone = !!getVoice(x.voice)?.clone;
  return ['base', 'custom', 'index', 'fish']
    .map((id) => {
      const compatible = id === 'custom' ? !clone : clone;
      const usable = compatible && modelState[id];
      const reason = !modelState[id]
        ? '未安装'
        : !compatible
          ? id === 'custom'
            ? '仅内置人物'
            : '仅克隆人物'
          : '';
      const key = id === 'base' || id === 'custom' ? 'qwen' : id;
      const value = compatible ? key : 'unavailable-' + id;
      const label = catalog[id][0] + (reason ? ' · ' + reason : '');
      return `<option value="${value}" ${usable ? '' : 'disabled'} ${compatible && x.model === key ? 'selected' : ''}>${label}</option>`;
    })
    .join('');
}
function sourceOpts(x) {
  return x.model === 'index'
    ? options([...sources().map((n) => [n, n]), ['', '仅模型预设']], x.source)
    : '<option>' + (getVoice(x.voice)?.clone ? '声线自带' : '模型指令') + '</option>';
}
function match(x, style) {
  return x.model === 'index' && records.some((r) => r.source === x.source && r.style === style);
}
function hint() {
  const x = cur(),
    index = x.model === 'index';
  let msg = index
    ? x.strength
      ? match(x, x.style)
        ? x.source + ' · ' + x.style + '录音'
        : x.style === '自然'
          ? '人物原声'
          : '使用模型预设'
      : '原声 · 强度 0'
    : getVoice(x.voice)?.clone
      ? '通过语速、音高与停顿调节'
      : '支持自定义情感指令';
  if (x.model === 'fish') msg = 'Fish · 情绪使用语气标签，强度为近似提示';
  if (x.text.match(/[【\[]/)) {
    const missing = Array.from(
      x.text.matchAll(/[【\[]\s*([^：:\]】]+?)(?:[：:](\d+))?\s*[\]】]/g),
      (m) => m[1],
    ).filter((s) => styles.includes(s) && !match(x, s));
    msg =
      index && missing.length
        ? '标签用预设或原声 · ' + [...new Set(missing)].join('、')
        : '句内标签优先 · [默认] 恢复本句设置';
  }
  $$('.hintline').forEach((n) => {
    n.textContent = msg;
    n.title = msg;
  });
}
function panel() {
  const x = cur(),
    ix = x.model === 'index';
  const names = [...popular];
  if (!names.includes(x.style)) names[4] = x.style;
  const featured = [...new Set([preferredVoice(), ...featuredIds, x.voice])].filter((id) => getVoice(id));
  return `<div class="between"><h3>第 ${num(state.sel)} 句</h3><button class="ico" onclick="historyView()" title="版本记录">${icon('history')}</button></div>
 <div class="section"><div class="between"><label>人物</label><button class="ico tiny" onclick="showVoices()">人物管理 ›</button></div>
 <div class="pills">${featured.map((id) => `<button class="pick ${x.voice === id ? 'chosen' : ''}" onclick="setVoice('${id}')">${face(id)}<span>${esc(name(id))}</span></button>`).join('')}</div></div>
 <div class="pickers"><label>合成模型<select aria-label="合成模型" onchange="change('model',this.value)">${modelOpts(x)}</select></label>
 <label ${ix ? '' : 'hidden'}>情感来源<select aria-label="情感来源" ${ix ? '' : 'disabled'} onchange="change('source',this.value)">${sourceOpts(x)}</select></label></div>
 <div class="section emotionBlock" ${baseVoice(x) ? 'hidden' : ''}><label>情绪</label><div class="emotions">${names.map((n) => `<button style="--color:${color(n)[0]}" class="${x.style === n ? 'chosen' : ''}" onclick="change('style','${n}')"><i class="dot"></i>${n}</button>`).join('')}<button onclick="stylePicker()">更多 ›</button></div></div>
 <div class="section strengthBlock" ${baseVoice(x) ? 'hidden' : ''}><div class="between"><label>情感强度</label><strong class="value">${x.strength}%</strong></div><input aria-label="情感强度" type="range" min="0" max="100" step="1" value="${x.strength}" oninput="strength(this)" onchange="delete this.dataset.started"><small class="hintline"></small></div>
 ${baseVoice(x) ? '<small class="nativeHint">沿用人物原声。</small>' : ''}
 <button class="primary wide make"  onclick="make(false)"></button>
 <button class="adv" onclick="advanced()">语速与音高<span>${x.speed}×　${state.mode === 'mix' ? '起点 ' + x.start : x.gap}s　›</span></button>`;
}
function stylePicker() {
  show(
    '选择情绪',
    `<p>带 ● 的情绪有对应参考录音，其他使用模型预设或原声。</p><div class="taglist">${styles.map((s) => `<button onclick="modal.close();change('style','${s}')">${match(cur(), s) ? '● ' : ''}${s}</button>`).join('')}</div>`,
  );
}
const color = (s) => palette[popular.indexOf(s)] || ['#6f577f', '#f3ebfa'];
// Only text that will be spoken contributes a label. A pause keeps the current emotion.
function spokenEmotions(x) {
  const base = { style: x.style, strength: x.strength };
  let current = base;
  const result = [];
  const parts = x.text
    .replaceAll('【', '[')
    .replaceAll('】', ']')
    .split(/(\[[^\[\]\r\n]*\])/);
  parts.forEach((part, index) => {
    if (index % 2 === 0) {
      if (!/[\p{L}\p{N}_]/u.test(part)) return;
      const last = result.at(-1);
      if (last?.style !== current.style || last?.strength !== current.strength) result.push(current);
      return;
    }
    const token = part.slice(1, -1).replace('：', ':');
    const sep = token.indexOf(':');
    const key = (sep < 0 ? token : token.slice(0, sep)).trim();
    const value = sep < 0 ? '' : token.slice(sep + 1).trim();
    if (key === '默认' && sep < 0) current = base;
    else if (key === '情感' && value) current = { style: '自定义', strength: base.strength };
    else if (styles.includes(key) && (sep < 0 || (/^\d{1,3}$/.test(value) && +value <= 100)))
      current = { style: key, strength: sep < 0 ? base.strength : +value };
  });
  return result.length ? result : [current];
}
function emotionSummary(x) {
  return spokenEmotions(x)
    .map((e) => e.style + ' ' + e.strength + '%')
    .join(' → ');
}
function tag(x, i) {
  const has = /[【\[]/.test(x.text);
  if (baseVoice(x) && !has && x.style === '自然')
    return `<button class="tag" style="--color:#197866;--wash:#e4f5ee" onclick="settings(${i})">原声</button>`;
  const badges = spokenEmotions(x).map((e) => {
    const [ink, wash] = color(e.style);
    return `<span class="emotionBadge" style="color:${ink};background:${wash}"><i></i>${esc(e.style)} ${esc(e.strength)}%</span>`;
  });
  return `<button class="tag emotionsInOrder" onclick="editExpression(${i})" title="${has ? '查看或修改句内标签' : '更改情绪'}">${badges.join('')}</button>`;
}
function field(x, i) {
  return `<textarea rows="1" aria-label="第${i + 1}句台词" placeholder="输入台词，或粘贴一段文字…" onfocus="select(${i})" oninput="typing(this,${i})" onblur="delete this.dataset.started" onkeydown="splitLine(event,${i})">${esc(x.text)}</textarea>`;
}
function line(x, i) {
  const role = `<button class="person" title="${esc(name(x.voice))}" onclick="select(${i});showVoices()">${face(x.voice)}<span>${esc(name(x.voice))}</span></button>`;
  const play = `<button class="play" data-i="${i}" onclick="playLine(${i})"></button>`;
  const more = `<button class="ico more" title="更多操作" onclick="menu(${i})">${icon('more')}</button>`;
  const number = state.mode === 'mix' ? x.start + 's' : num(i);
  const inside =
    mode === 'C'
      ? role + `<div class="bubble">${tag(x, i)}${field(x, i)}</div>` + play + more
      : `<span class="num">${number}</span>` + role + field(x, i) + tag(x, i) + play + more;
  return `<div data-i="${i}" class="line ${state.sel === i ? 'sel ' : ''}${x.voice !== rows()[0].voice ? 'right' : ''}" onclick="if(!event.target.closest('button,textarea'))select(${i})">${inside}</div>`;
}
function tagbar() {
  return `<div class="tagbar"><button onclick="insertPicker()">＋ 插入情绪</button><button onclick="insert('[停顿:0.5秒]','0.5')">停顿</button><button onclick="insert('[默认]')">恢复本句情绪</button></div>`;
}
function draw() {
  reset();
  document.body.dataset.v = mode;
  if (singlePage) $('#publishText').textContent = '本次同步到 iCloud';
  $('#title').innerHTML = esc(state.title) + icon('edit', 15);
  $$('.switch button[data-v]').forEach((b) => {
    b.classList.toggle('chosen', b.dataset.v === mode);
    b.setAttribute('aria-pressed', String(b.dataset.v === mode));
  });
  let doc = `<div class="dochead between"><div class="flex"><b>${state.mode === 'mix' ? '多轨混音' : mode === 'B' ? '剧本' : '对白'}</b><small class="hide">点击文字直接编辑</small></div><div><button id="replaceRole" onclick="showVoices(false,true)">替换角色</button><button id="clearScript" class="danger" title="清空全部台词" onclick="clearScript()">清空</button><button onclick="example()">示例</button><button onclick="paste()">${icon('paste', 15)}粘贴多句</button><button onclick="add(rows().length)">${icon('plus', 15)}加一句</button></div></div>`;
  $('#canvas').innerHTML =
    mode === 'A'
      ? `<article class="quick"><div class="between"><b>试一句</b><small id="singleCount"></small></div><div class="line sel" data-i="0">${field(cur(), 0)}</div><div id="inspector">${panel()}</div><details class="singleMore"><summary>标签和输出设置</summary>${tagbar()}<button onclick="settingsDialog()">输出格式与采样</button></details></article>`
      : `<div class="layout"><div><article class="${mode === 'C' ? 'chat' : ''}">${doc}${rows().map(line).join('')}<div class="docfoot between"><button onclick="add(rows().length)">${icon('plus')}添加台词</button>${tagbar()}</div></article><div class="help">Enter 拆句 · Shift + Enter 换行 · ⌘ / Ctrl + Enter 生成本句</div></div><aside id="inspector">${panel()}</aside></div>`;
  $$('.line textarea').forEach(resize);
  paint();
  save();
}
function paint() {
  hint();
  playUI();
  timeUI();
  if (!playId) waveform(null);
}
function refreshPanel() {
  $('#inspector').innerHTML = panel();
  if (modal.open && $('#portable')) $('#portable').innerHTML = panel();
}
function refreshLine() {
  reset();
  if (mode !== 'A') {
    $('.line.sel').outerHTML = line(cur(), state.sel);
    resize($('.line.sel textarea'));
  }
  refreshPanel();
  paint();
  save();
}
function select(i) {
  if (i === state.sel) return;
  reset();
  state.sel = i;
  if (mode === 'A') {
    draw();
    return;
  }
  $$('.line').forEach((n) => n.classList.toggle('sel', +n.dataset.i === i));
  refreshPanel();
  paint();
  save();
}
function reveal() {
  const a = $('.line.sel');
  if (!a) return;
  let r = a.getBoundingClientRect();
  if (r.top < 0 || r.bottom > innerHeight - 154) a.scrollIntoView({ block: 'center' });
}
function editExpression(i) {
  select(i);
  const matches = [...cur().text.matchAll(/[【\[]([^】\]\n]+)[】\]]/g)];
  if (!matches.length) return settings(i);
  show(
    '句内标签',
    `<p>标签按出现顺序生效。点击标签可回到台词中直接修改。</p>
  <div id="inlineTags"></div><button class="wide border" id="baseStyle">调整本句默认设置</button>`,
  );
  matches.forEach((m, n) => {
    const row = el('div'),
      edit = el('button'),
      remove = el('button');
    row.className = 'entry';
    edit.className = 'editToken';
    edit.textContent = m[0];
    const context = el('small');
    context.textContent =
      cur()
        .text.slice(m.index + m[0].length, matches[n + 1]?.index)
        .slice(0, 30) || '—';
    edit.onclick = () => {
      modal.close();
      const t = $('.line.sel textarea');
      t.focus({ preventScroll: true });
      t.setSelectionRange(m.index, m.index + m[0].length);
      reveal();
    };
    remove.className = 'danger';
    remove.textContent = '移除';
    remove.onclick = () => {
      mark();
      const r = cur();
      r.text = r.text.slice(0, m.index) + r.text.slice(m.index + m[0].length);
      modal.close();
      refreshLine();
    };
    row.append(edit, context, remove);
    $('#inlineTags').append(row);
  });
  $('#baseStyle').onclick = () => {
    modal.close();
    settings(i);
  };
}
function settings(i) {
  select(i);
  if (innerWidth <= 940 && mode !== 'A') {
    show('配音设置', '<div id="portable">' + panel() + '</div>');
    paint();
  } else $('#inspector [aria-label=合成模型]').focus({ preventScroll: true });
}
function change(k, v) {
  mark();
  cur()[k] = v;
  if (k === 'model') {
    if (v === 'index') cur().strength = 50;
    if (baseVoice(cur())) {
      cur().style = '自然';
      cur().strength = 100;
    }
  }
  refreshLine();
}
function strength(t) {
  if (!t.dataset.started) {
    mark();
    t.dataset.started = 1;
  }
  reset();
  cur().strength = +t.value;
  $$('.value').forEach((n) => (n.textContent = cur().strength + '%'));
  if (mode !== 'A') $('.line.sel .tag').outerHTML = tag(cur(), state.sel);
  $$('[aria-label=情感强度]').forEach((n) => (n.value = t.value));
  paint();
  save();
}
function resize(t) {
  t.style.height = 'auto';
  t.style.height = Math.max(mode === 'A' ? (innerWidth <= 650 ? 50 : 84) : 34, t.scrollHeight) + 'px';
}
function typing(t, i) {
  if (!t.dataset.started) {
    mark();
    t.dataset.started = 1;
  }
  rows()[i].text = t.value;
  resize(t);
  reset();
  if (mode !== 'A') $('.line.sel .tag').outerHTML = tag(cur(), i);
  paint();
  save();
}
function focusLine(i) {
  const t = $('.line[data-i="' + i + '"] textarea');
  t.focus({ preventScroll: true });
  t.setSelectionRange(t.value.length, t.value.length);
  reveal();
}
function add(i, text = '') {
  if (rows().length >= 80) return note('最多 80 句');
  mark();
  const row = {
    ...cur(),
    text,
    id: crypto.randomUUID(),
    start: state.mode === 'mix' ? cur().start + 2 : 0,
  };
  if (!text) {
    delete row.take;
    delete row.signature;
  }
  rows().splice(i, 0, row);
  state.sel = i;
  draw();
  focusLine(i);
}
function splitLine(e, i) {
  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey) && !e.isComposing) {
    e.preventDefault();
    make(false);
    return;
  }
  if (e.key !== 'Enter' || e.shiftKey || e.isComposing || mode === 'A') return;
  e.preventDefault();
  if (rows().length >= 80) return note('最多 80 句');
  mark();
  let t = e.target;
  rows()[i].text = t.value.slice(0, t.selectionStart);
  rows().splice(i + 1, 0, {
    ...cur(),
    id: crypto.randomUUID(),
    text: t.value.slice(t.selectionEnd),
    take: null,
    signature: null,
  });
  state.sel = i + 1;
  draw();
  focusLine(i + 1);
}
function insert(word, highlight) {
  if (modal.open) modal.close();
  let t = $('.line.sel textarea'),
    at = t.selectionStart;
  t.setRangeText(word, at, at, 'end');
  t.focus({ preventScroll: true });
  if (highlight) {
    let i = at + word.indexOf(highlight);
    t.setSelectionRange(i, i + highlight.length);
  }
  typing(t, state.sel);
  reveal();
}
function insertPicker() {
  show(
    '插入情感标签',
    `<p>标签作用到下一个情绪或本句结束。可直接改为 [愤怒:80] 指定强度。</p><div class="taglist">${styles.map((n) => `<button onclick="insert('[${n}]')">${n}</button>`).join('')}</div><p></p>${getVoice(cur().voice)?.clone ? '' : '<button id="custom" class="border">自定义情感描述</button>'}`,
  );
  if ($('#custom')) $('#custom').onclick = () => insert('[情感:压低声音，克制怒火]', '压低声音，克制怒火');
}

function number(k, label, v, min, max, step) {
  return `<label>${label}<input name="${k}" type="number" required value="${v}" min="${min}" max="${max}" step="${step}"></label>`;
}
function advanced() {
  const x = cur();
  show(
    '本句声音与时间',
    `<form id="timing"><div class="fields">
 ${number('speed', '语速 / 倍', x.speed, 0.65, 1.6, 0.01)}
 ${number('pitch', '音高 / 半音', x.pitch, -6, 6, 0.1)}
 ${number('gain', '音量 / dB', x.gain, -24, 9, 0.5)}
 ${number('pan', '左右声像', x.pan, -100, 100, 1)}
 ${number('gap', '对白句后 / 秒', x.gap, 0, 15, 0.01)}
 ${number('start', '混音起点 / 秒', x.start, 0, 1800, 0.01)}</div>
 <p>在「合成设置」中切换顺序对白或多轨混音。仅调整起点和句后间隔可复用已生成的录音。</p>
 <button class="primary wide">应用到本句</button></form>`,
  );
  $('#timing').onsubmit = (e) => {
    e.preventDefault();
    mark();
    for (const [k, v] of new FormData(e.target)) cur()[k] = +v;
    modal.close();
    refreshLine();
  };
}
function settingsDialog() {
  show(
    '合成设置',
    `<form id="mix"><label>全篇编排<select name="mode">${options(
      [
        ['dialog', '顺序对白 · 依次朗读'],
        ['mix', '多轨混音 · 允许重叠'],
      ],
      state.mode,
    )}</select></label>
 <p>多轨模式按每句的「混音起点」对齐，起点相同即齐读。可在每行 ··· 中调整。</p><div class="fields">${number('temp', '采样温度', state.temp, 0.45, 0.95, 0.01)}${number('pause', '段内停顿 / 毫秒', state.pause, 0, 3000, 50)}</div>
 <label>文件格式<select name="fmt">${options(
   [
     ['wav', 'WAV 无损'],
     ['mp3', 'MP3 压缩'],
   ],
   state.fmt,
 )}</select></label>
 <label><input name="norm" type="checkbox" ${state.norm ? 'checked' : ''}> 均衡音量</label><button class="primary wide">保存设置</button></form>`,
  );
  if (singlePage) {
    $('#mix label').hidden = true;
    $('#mix p').hidden = true;
  }
  $('#mix').onsubmit = (e) => {
    e.preventDefault();
    mark();
    let f = new FormData(e.target);
    Object.assign(state, {
      mode: f.get('mode'),
      fmt: f.get('fmt'),
      temp: +f.get('temp'),
      pause: +f.get('pause'),
      norm: f.has('norm'),
    });
    modal.close();
    draw();
  };
}
function menu(i) {
  select(i);
  show(
    '第 ' + num(i) + ' 句',
    ['声音与时间', '下方插入一句', '复制本句', '向上移', '向下移', '删除本句', '插入情感标签', '配音设置']
      .map(
        (s, k) =>
          `<button class="menu ${k === 5 ? 'danger' : ''}" ${(k === 3 && !i) || (k === 4 && i === rows().length - 1) ? 'disabled' : ''} onclick="act(${k})">${s}</button>`,
      )
      .join(''),
  );
}
function act(k) {
  const i = state.sel;
  if (k === 0) return advanced();
  if (k === 6) return insertPicker();
  if (k === 7) {
    show('配音设置', '<div id="portable">' + panel() + '</div>');
    paint();
    return;
  }
  modal.close();
  if (k === 1 || k === 2) return add(i + 1, k === 2 ? cur().text : '');
  mark();
  if (k === 5) {
    if (rows().length === 1) cur().text = '';
    else rows().splice(i, 1);
    state.sel = Math.min(i, rows().length - 1);
  } else {
    let t = i + (k === 3 ? -1 : 1);
    rows().splice(t, 0, rows().splice(i, 1)[0]);
    state.sel = t;
  }
  draw();
  reveal();
}
function append(items) {
  const blank = rows().length === 1 && !cur().text.trim();
  if (rows().length + items.length - Number(blank) > 80) return note('剧本最多 80 句，长篇请用「有声书」');
  mark();
  if (blank) state.list = [];
  state.sel = rows().length;
  rows().push(...items);
  modal.close();
  draw();
  reveal();
}
function clearScript() {
  if (!podcastPage || (rows().length === 1 && !cur().text)) return;
  if (!confirm(`清空当前剧本的全部 ${rows().length} 句台词？\n已生成的音频和版本记录会保留。刷新前可撤销。`))
    return;
  mark();
  state.list = [lineDefaults()];
  state.sel = 0;
  delete state.master;
  draw();
  note('台词已清空，可点「撤销」恢复');
}
function example() {
  append(
    ['等了这么久，结果终于出来了。', '[愤怒:100]你自己看看吧。'].map((text) => ({
      ...cur(),
      text,
      id: crypto.randomUUID(),
      take: null,
      signature: null,
    })),
  );
}
function paste() {
  show(
    '粘贴多句台词',
    `<p>每行一句，可用 Vivian：或 Serena：等声线名开头。行内情感标签原样保留。长篇 TXT 请用「有声书」。</p><textarea id="raw" placeholder="Serena：[冷漠:80]你来了。&#10;Vivian：[自然]我来晚了。"></textarea><button class="primary wide" id="append">加入剧本</button>`,
  );
  $('#append').onclick = () => {
    const items = $('#raw')
      .value.split(/\r?\n/)
      .map((s) => s.trim())
      .filter(Boolean)
      .map((text) => {
        let v = book.find((v) =>
          [name(v.id), v.name].some((n) => text.startsWith(n + '：') || text.startsWith(n + ':')),
        );
        let row = { ...cur(), id: crypto.randomUUID(), take: null, signature: null };
        if (v) {
          row.voice = v.id;
          row.model = defaultModel(v.id);
          text = text.replace(/^[^：:]+[：:]/, '').trim();
        }
        row.text = text;
        return row;
      });
    if (items.length) append(items);
  };
}
function bookSettings(item) {
  const config = item.settings || {};
  const fields = [
    ['旁白声线', item.voice],
    ['合成模型', config.model],
    ['情感来源', config.source],
    ['情绪', config.style],
    ['强度', config.strength == null ? null : config.strength + '%'],
    ['输出格式', item.fmt?.toUpperCase()],
  ];
  return (
    '<dl class="bookSettings">' +
    fields
      .map(([label, value]) => `<div><dt>${label}</dt><dd>${esc(value ?? '未记录')}</dd></div>`)
      .join('') +
    '</dl>'
  );
}
function historyView() {
  show(
    singlePage ? '试听记录' : '版本记录',
    `<p>恢复时会切回当时的完整剧本，可撤销。</p><input type="search" id="historySearch" placeholder="搜索剧本、台词、声线或日期" aria-label="搜索版本记录"><small id="historyCount"></small><div class="list" id="vers"></div><button class="menu" id="newScript">＋ 新建空白剧本</button>`,
  );
  const list = $('#vers');
  function filterHistory() {
    const q = $('#historySearch').value.trim().toLowerCase();
    let count = 0;
    for (const entry of list.children) {
      entry.hidden = !entry.textContent.toLowerCase().includes(q);
      if (!entry.hidden) count++;
    }
    $('#historyCount').textContent = count ? count + ' 条记录' : '没有匹配的记录';
  }
  $('#historySearch').oninput = filterHistory;
  function addRecord(f, v) {
    let el = document.createElement('div');
    el.className = 'version';
    let x = v?.doc.list[v.doc.sel];
    let title = v
      ? v.doc.title +
        ' · ' +
        (v.full ? '全篇 ' + v.doc.list.length + ' 句' : name(x.voice) + ' · ' + emotionSummary(x))
      : '历史音频';
    const stamp = f
      .replace(
        /^[a-zA-Z0-9_-]+-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})-.*\.(wav|mp3)$/,
        '$1-$2-$3  $4:$5:$6 · $7',
      )
      .toUpperCase();
    el.innerHTML = `<b>${esc(title)}</b><p>${
      v
        ? esc(
            v.full
              ? v.doc.list
                  .map((r) => r.text)
                  .join(' ')
                  .slice(0, 100)
              : x.text.slice(0, 100),
          )
        : ''
    }</p><small title="${esc(f)}">${esc(stamp)}</small><div class="flex"><button class="border">试听</button><a href="${fileURL(f)}" download>下载</a></div>`;
    el.querySelector('button').onclick = () => {
      list.querySelectorAll('.activeRecord').forEach((n) => n.classList.remove('activeRecord'));
      el.classList.add('activeRecord');
      reset();
      $('#oldPlayer').src = fileURL(f);
      $('#oldPlayer')
        .play()
        .catch(() => note('找不到此音频'));
    };
    if (v) {
      let b = document.createElement('button');
      b.textContent = '恢复版本';
      b.onclick = () => {
        mark();
        state = clone(v.doc);
        modal.close();
        draw();
        reveal();
      };
      el.querySelector('.flex').append(b);
    }
    if (!v) el.dataset.file = f;
    list.append(el);
  }
  list.insertAdjacentHTML('beforebegin', '<audio controls id="oldPlayer"></audio>');
  versions.forEach((v) => addRecord(v.job, v));
  if (!singlePage) files.filter((f) => !versions.some((v) => v.job === f)).forEach((f) => addRecord(f));
  filterHistory();
  api('/books')
    .then(({ books }) => {
      if (!list.isConnected) return;
      const byFile = new Map(books.filter((b) => b.complete).map((b) => [b.file, b]));
      for (const entry of list.querySelectorAll('[data-file]')) {
        const item = byFile.get(entry.dataset.file);
        if (!item) continue;
        entry.querySelector('b').textContent = '有声书 · ' + item.name;
        entry.querySelector('p').outerHTML = bookSettings(item);
      }
      filterHistory();
    })
    .catch((e) => note(e.message));
  $('#newScript').hidden = singlePage;
  $('#newScript').onclick = () => {
    if (rows().some((x) => x.text) && !confirm('新建空白剧本？未生成的内容请先导出，当前操作可撤销。'))
      return;
    mark();
    state = fresh();
    modal.close();
    draw();
  };
}
async function loadVoices() {
  const data = await api('/voices');
  book = data.voices;
  baseReady = data.base ?? baseReady;
  document.body.classList.toggle('noCloud', data.icloud === false);
  styles = data.styles;
  $('#refStyle').replaceChildren(...styles.map((n) => new Option(n, n)));
}

async function api(path, data) {
  let res = await fetch(
    path,
    data
      ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) }
      : {},
  );
  let d = await res.json();
  if (!res.ok) throw Error(d.msg || '请求失败');
  return d;
}
let syncBookSources;
async function reloadBank() {
  const data = await api('/references');
  records = data.records;
  indexReady = data.available;
  updateSetup();
  $('#sources').replaceChildren(...[...new Set(records.map((e) => e.source))].map((n) => new Option(n, n)));
  $('#recordList').replaceChildren();
  const preview = $('#listen');
  for (const item of records) {
    const row = el('div');
    row.className = 'entry';
    const name = el('span');
    name.textContent = item.source + ' · ' + item.style;
    row.append(name);
    const button = el('button');
    button.textContent = '试听';
    button.onclick = () => {
      reset();
      playUI();
      $('#previewName').textContent = name.textContent;
      preview.src = '/references/' + item.id;
      preview.play().catch(() => ($('#bankMsg').textContent = '请点击播放器播放'));
    };
    row.append(button);
    const apply = el('button');
    apply.className = 'applyRef';
    apply.textContent = shelfPage ? '用于旁白' : '用于本句';
    apply.onclick = () => {
      const voice = shelfPage ? $('#nvoice').value : cur().voice;
      const model = shelfPage ? $('#nmodel').value : cur().model;
      if (!indexReady || !getVoice(voice)?.clone) {
        $('#bankMsg').textContent = '使用参考录音需要 IndexTTS-2 和克隆声线，请先在声线库选择克隆声线。';
        return;
      }
      if (model !== 'index' && !confirm('使用这条参考录音需要切换到 IndexTTS-2，是否切换？')) return;
      if (shelfPage) {
        syncBookSources(item);
      } else {
        mark();
        Object.assign(cur(), { model: 'index', source: item.source, style: item.style });
        refreshLine();
      }
      $('#bank').close();
      note('已应用 ' + item.source + ' · ' + item.style + '，保留当前强度');
    };
    if (indexReady) row.append(apply);
    if (item.builtin) {
      const badge = el('small');
      badge.textContent = '内置';
      row.append(badge);
    } else {
      const remove = el('button');
      remove.textContent = '移除';
      remove.className = 'err';
      remove.onclick = async () => {
        if (!confirm('移除「' + name.textContent + '」？该情绪会改用模型预设或原声。')) return;
        try {
          await api('/references/remove', { id: item.id });
          preview.pause();
          preview.removeAttribute('src');
          $('#previewName').textContent = '选一条录音试听';
          await reloadBank();
          $('#bankMsg').textContent = '已移除参考录音';
        } catch (e) {
          $('#bankMsg').textContent = e.message;
        }
      };
      row.append(remove);
    }
    $('#recordList').append(row);
  }
  filterBank();
  $('#bankBtn').hidden = !indexReady;
  if (shelfPage) syncBookSources?.();
  if (state && !shelfPage) {
    for (const r of rows())
      if (r.model === 'index' && r.source && !sources().includes(r.source)) r.source = '';
    reset();
    refreshPanel();
    paint();
    save();
  }
}
function filterBank() {
  const q = $('#bankSearch').value.trim().toLowerCase();
  let n = 0;
  for (const row of $('#recordList').children) {
    row.hidden = !row.querySelector('span').textContent.toLowerCase().includes(q);
    if (!row.hidden) n++;
  }
  $('#bankCount').textContent = n ? n + ' 条参考录音' : '未找到匹配的参考录音';
}
$('#bankSearch').oninput = filterBank;
$('#bankBtn').onclick = () => {
  $('#bankSearch').value = '';
  $('#bankMsg').textContent = '';
  $('#bank').showModal();
  reloadBank().catch((e) => ($('#bankMsg').textContent = e.message));
};
$('#closeBank').onclick = () => $('#bank').close();
$('#bank').onclose = () => $('#listen').pause();
$('#upload').onsubmit = async (event) => {
  event.preventDefault();
  const msg = $('#bankMsg');
  $('#uploadBtn').disabled = true;
  try {
    const source = $('#sourceName').value.trim(),
      style = $('#refStyle').value;
    if (!source) throw Error('请填写来源名称');
    const data = await audioData($('#refFile').files[0]);
    msg.textContent = '正在导入…';
    await api('/references', { source, style, data });
    await reloadBank();
    $('#refFile').value = '';
    msg.textContent = '已保存「' + source + ' · ' + style + '」，可在列表中直接应用。';
  } catch (e) {
    msg.textContent = e.message;
  } finally {
    $('#uploadBtn').disabled = false;
  }
};
function audioData(file) {
  if (!file || file.size > 25 * 1024 ** 2) throw Error('请选择不超过 25 MB 的录音');
  return new Promise((ok, no) => {
    let rd = new FileReader();
    rd.onload = () => ok(rd.result.split(',')[1]);
    rd.onerror = () => no(Error('无法读取音频'));
    rd.readAsDataURL(file);
  });
}
$('#file').onchange = () => {
  let f = $('#file').files[0];
  if (refUrl) URL.revokeObjectURL(refUrl);
  $('#ref').hidden = !f;
  if (f) $('#ref').src = refUrl = URL.createObjectURL(f);
};
$('#import').onsubmit = async (e) => {
  e.preventDefault();
  $('#saveVoice').disabled = true;
  $('#error').textContent = '正在导入…';
  try {
    const data = await audioData($('#file').files[0]);
    let { id } = await api('/voices', { name: $('#name').value, transcript: $('#transcript').value, data });
    await loadVoices();
    if (shelfPage) {
      $('#nvoice').innerHTML = voiceOpts(id);
      $('#nvoice').dispatchEvent(new Event('change'));
    } else setVoice(id);
    $('#voiceImport').close();
    $('#import').reset();
    $('#ref').pause();
    $('#ref').hidden = true;
    URL.revokeObjectURL(refUrl);
    $('#error').textContent = '';
    note(shelfPage ? '已设为本书旁白' : '声线已保存并应用到当前句');
  } catch (e) {
    $('#error').textContent = e.message;
  } finally {
    $('#saveVoice').disabled = false;
  }
};

function displayProgress(items) {
  const panel = $('#bookProgress'),
    item = items.find((x) => x.id === status.book);
  if (!panel) return;
  panel.hidden = !item;
  if (!item) return;
  const batch = status.msg.match(/^有声书 (\d+)\/(\d+)/);
  const segment = status.msg.match(/正在合成(?: Fish | IndexTTS-2 |第 )(\d+)\s*\/\s*(\d+)/);
  const current = batch ? Number(batch[1]) : Math.min(item.done + 1, item.total);
  const active = busy && current === item.done + 1;
  const finished = segment && active ? Number(segment[1]) - 1 : 0;
  const size = segment ? Number(segment[2]) : 0;
  const merged = item.complete || status.phase === 'done';
  const fraction = item.segments
    ? (item.saved + finished) / item.segments
    : (item.done + (size ? finished / size : 0)) / item.total;
  const pct = merged ? 100 : Math.min(99.9, Math.floor(1000 * fraction) / 10);
  const label = merged
    ? '已完成'
    : status.phase === 'paused'
      ? '已暂停'
      : status.phase === 'error'
        ? '合成中断'
        : status.pausing
          ? '本批结束后暂停'
          : item.done === item.total
            ? '合并中'
            : '合成中';
  panel.querySelector('b').textContent = item.name + ' · ' + label;
  panel.querySelector('output').textContent = pct + '%';
  panel.querySelector('progress').value = pct;
  panel.querySelector('small').textContent =
    '已保存 ' +
    item.done +
    ' / ' +
    item.total +
    ' 批' +
    (item.segments
      ? '　已合成 ' + (item.saved + finished) + ' / ' + item.segments + ' 段'
      : merged
        ? ''
        : '　按批次估算');
  panel.querySelector('span').textContent = status.msg;
  const cloud = panel.querySelector('.autoPublish');
  cloud.hidden = !item.autoPublish;
  cloud.textContent = item.autoPublish ? '完成后自动发布到 iCloud 私人书架' : '';
}
async function refreshBooks() {
  const box = $('#bookList');
  if (!box) return;
  const { books } = await api('/books');
  if (!box.isConnected) return;
  displayProgress(books);
  if (status.book && !busy && $('#bookMsg')?.textContent.startsWith('已开始合成')) {
    $('#bookMsg').textContent = status.phase === 'done' ? '合成完成，可在下方试听或下载。' : '';
  }
  if (!box.isConnected) return;
  const fingerprint = JSON.stringify([books, status.book, status.phase, status.pausing]);
  if (box.dataset.last === fingerprint) return;
  box.dataset.last = fingerprint;
  $('#bookCount').textContent = books.length + ' 本';
  const old = new Map([...box.children].map((node) => [node.dataset.id, node]));
  const keep = new Set(books.map((item) => item.id));
  for (const [id, node] of old) if (!keep.has(id)) node.remove();
  for (const [pos, item] of books.entries()) {
    const active = busy && status.book === item.id;
    const stamp = JSON.stringify([item, !item.complete && busy, active, active && status.pausing]);
    let b = old.get(item.id);
    if (b && b.dataset.stamp === stamp) continue;
    if (!b) {
      b = document.createElement('div');
      b.dataset.id = item.id;
      box.insertBefore(b, box.children[pos] || null);
    }
    const player = b.querySelector('audio');
    b.dataset.stamp = stamp;
    b.className = 'version bookCard';
    b.innerHTML = `<div class="between"><strong>${esc(item.name)}</strong><small class="bookState">${active ? '合成中' : item.complete ? (item.published ? '已提交 iCloud' : '已完成') : '待继续'}</small></div><p>${item.count.toLocaleString()} 字符 · ${item.done}/${item.total} 批</p>${bookSettings(item)}`;
    if (item.autoPublish && !item.complete)
      b.insertAdjacentHTML('beforeend', '<p>完成后自动发布到 iCloud</p>');
    if (item.complete) {
      const link = fileURL(item.file);
      b.insertAdjacentHTML(
        'beforeend',
        `<audio controls preload="none" src="${link}"></audio><a href="${link}" download="${esc(item.name)}.${item.fmt}">下载整本 ${item.fmt.toUpperCase()}</a>`,
      );
      if (player) b.querySelector('audio').replaceWith(player);
      else
        b.querySelector('audio').onplay = () =>
          box.querySelectorAll('audio').forEach((a) => {
            if (a !== b.querySelector('audio')) a.pause();
          });
      const publish = document.createElement('button');
      publish.className = 'border cloudAction';
      publish.textContent = item.published ? '管理 iCloud' : '发布到 iCloud';
      publish.onclick = () => publishBook(item);
      b.append(publish);
    } else {
      let btn = document.createElement('button');
      btn.className = 'border';
      btn.disabled = busy && (!active || status.pausing);
      btn.textContent = active ? (status.pausing ? '等待本批完成' : '本批结束后暂停') : '继续生成';
      btn.onclick = async () => {
        btn.disabled = true;
        try {
          await api(active ? '/books/pause' : '/books/resume', { id: item.id });
          $('#bookMsg').textContent = active ? '已请求暂停，本批完成后生效。' : '已继续合成';
          poll();
        } catch (e) {
          $('#bookMsg').textContent = e.message;
          btn.disabled = false;
        }
      };
      b.append(btn);
    }
    const remove = document.createElement('button');
    remove.className = 'danger deleteBook';
    remove.textContent = active ? '暂停后可删除' : '删除';
    remove.disabled = active;
    remove.onclick = () => confirmBookDelete(item);
    if ('published' in item) b.append(remove);
    b.dataset.name = item.name.toLowerCase();
  }
  filterBooks();
}
function filterBooks() {
  const query = $('#bookSearch').value.trim().toLowerCase();
  let count = 0;
  for (const card of $('#bookList').children) {
    card.hidden = !card.dataset.name.includes(query);
    if (!card.hidden) count++;
  }
  $('#emptyBooks').textContent = count ? '' : query ? '没有匹配的书籍' : '导入 TXT，制作第一本有声书。';
}
function confirmBookDelete(item) {
  const dialog = document.createElement('dialog');
  dialog.className = 'bookDelete';
  dialog.innerHTML = `<h3>删除《${esc(item.name)}》？</h3>
    <p>${item.complete ? '本地书架记录和音频将移入工作台回收目录。' : '将移除任务和已生成的批次，无法继续合成。'}原始 TXT 不受影响。</p>
    <label><input type="checkbox" ${item.published ? '' : 'disabled'}> 同时删除 iCloud 云盘中的音频</label>
    <p role="status"></p><div class="flex"><button class="border">取消</button><button class="primary">删除本地</button></div>`;
  document.body.append(dialog);
  const [cancel, ok] = dialog.querySelectorAll('button');
  const check = dialog.querySelector('input'),
    msg = dialog.querySelector('[role=status]');
  check.onchange = () => {
    msg.textContent = check.checked
      ? '所有同步设备均会移除此音频，已另存的副本不受影响。'
      : item.published
        ? '保留 iCloud 副本。删除本地后，需在「文件」中管理该副本。'
        : '此书没有 iCloud 发布记录。';
    ok.textContent = check.checked ? '删除本地和 iCloud' : '删除本地';
  };
  check.onchange();
  cancel.onclick = () => dialog.close();
  dialog.onclose = () => dialog.remove();
  ok.onclick = async () => {
    check.disabled = cancel.disabled = ok.disabled = true;
    dialog.oncancel = (e) => e.preventDefault();
    try {
      const result = await api('/books/delete', { id: item.id, cloud: check.checked });
      dialog.close();
      files = files.filter((f) => f !== item.file);
      $('#bookMsg').textContent = result.cloud
        ? '已移除本地和同步目录副本，其他设备待 iCloud 同步。'
        : '已从本地书架移除，未更改 iCloud。';
      await poll();
    } catch (e) {
      msg.textContent = e.message;
      cancel.disabled = ok.disabled = false;
      check.disabled = !item.published;
      dialog.oncancel = null;
    }
  };
  dialog.showModal();
}
// Prevent the browser from opening a dropped file over the current draft.
for (const event of ['dragover', 'drop']) {
  window.addEventListener(event, (e) => {
    if (!e.dataTransfer?.types.includes('Files') || !$('#novel')) return;
    e.preventDefault();
    if (!e.target.closest('#txtDrop')) e.dataTransfer.dropEffect = 'none';
    if (event === 'drop') $('#txtDrop')?.classList.remove('dragging');
  });
}
function renderBooksPage() {
  document.title = '有声书 · 声线工作台';
  document.body.classList.add('booksPage');
  $('main').insertAdjacentHTML(
    'afterend',
    `
  <div id="bookPage">
    <div class="shelfTitle between"><h1>有声书</h1><small>本机制作 · 关闭标签页后继续合成</small></div>
    <div class="bookColumns">
    <section class="newBook"><div class="between"><h2>制作有声书</h2><button class="border" onclick="showVoices(true)">试听与选声</button></div>
    <p>拖入小说，选好旁白，分批合成整本音频。</p>
 <form id="novel">
 <label id="txtDrop" for="txtFile">
   <input id="txtFile" required type="file" accept=".txt,text/plain" aria-label="选择 TXT 文件">
   <span>拖放 TXT 到这里，或 <b>选择文件</b></span>
   <small id="txtName" role="status">单个文件 · 1 MiB 以内 · 最多 20 万字符</small>
 </label>
 <div class="fields"><label>旁白声线<select id="nvoice">${voiceOpts(cur().voice)}</select></label><label>合成模型<select id="nmodel"></select></label>
 <label>情感来源<select id="nsource"></select></label><label>情绪<select id="nstyle">${options(
   [...popular.map((s) => [s, s]), ['more', '展开全部情绪…']],
   '自然',
 )}</select></label>
 ${number('nstrength', '强度 / %', 100, 0, 100, 1)}<label>输出格式<select id="nfmt"><option value="mp3">MP3</option><option value="wav">WAV</option></select></label></div>
 <p id="bookVoiceInfo"></p><details class="bookGuide"><summary>文本格式与合成说明</summary><p>支持 UTF-8、GB18030 和带 BOM 的 UTF-16。方括号按正文处理。长文自动分批，合成时请保持 Mac 和服务运行。</p></details>
 <div id="novelPreview"></div>
 <label class="autoCloud"><input id="autoCloud" type="checkbox" ${prefs.autoPublishBooks ? 'checked' : ''} autocomplete="off">
 <span>生成完成后自动发布到 iCloud<small>仅本书生效 · 只同步成品音频到私人书架</small></span></label>
 <button class="primary wide" id="nstart">检查文本</button></form>
 <p role="status" id="bookMsg"></p></section>
 <section class="shelfPane">
 <div id="bookProgress" hidden><div class="between"><b></b><output></output></div>
 <progress max="100" value="0" aria-label="整本合成进度"></progress><small></small><span></span><small class="autoPublish" hidden></small></div>
 <div class="between shelfHead"><h2>本地书架 <small id="bookCount"></small></h2>
 <input type="search" placeholder="搜索书名" aria-label="搜索书名" id="bookSearch"><button class="border" id="backBooks">刷新</button></div>
 <div id="bookList"></div><p id="emptyBooks"></p></section></div></div>`,
  );
  $('#bookSearch').oninput = filterBooks;
  let form = $('#novel'),
    btn = $('#nstart'),
    msg = $('#bookMsg'),
    preview = $('#novelPreview'),
    file = $('#txtFile'),
    request = null;
  let narrator = { ...cur() };
  function sync() {
    narrator.voice = $('#nvoice').value;
    reconcileVoice(narrator);
    if (narrator.source && !sources().includes(narrator.source)) narrator.source = '';

    $('#nmodel').innerHTML = modelOpts(narrator);
    $('#nsource').innerHTML = sourceOpts(narrator);
    $('#nsource').disabled = narrator.model !== 'index';
    $('#nsource').closest('label').hidden = narrator.model !== 'index';
    for (const f of [$('#nstyle'), form.elements.nstrength]) f.closest('label').hidden = baseVoice(narrator);
    if (baseVoice(narrator)) {
      bookStyle = '自然';
      $('#nstyle').value = '自然';
      form.elements.nstrength.value = 100;
      delete form.dataset.strengthChosen;
    }
    if (narrator.model === 'index' && form.elements.nstrength.value === '100' && !form.dataset.strengthChosen)
      form.elements.nstrength.value = 50;

    $('#bookVoiceInfo').textContent =
      narrator.model === 'fish'
        ? 'Fish S2 Pro · 情绪通过语气标签近似，不使用外部情感录音。'
        : narrator.model === 'index'
          ? 'IndexTTS-2 · 可独立控制情感，适合表演性朗读。'
          : getVoice(narrator.voice)?.clone
            ? 'Qwen3-TTS Base · 保留原声特征，适合长篇旁白。'
            : 'Qwen3-TTS CustomVoice · 内置角色，按情绪指令朗读。';
  }
  form.elements.nstrength.oninput = () => {
    form.dataset.strengthChosen = '1';
  };
  let bookStyle = '自然';
  syncBookSources = (item) => {
    if (item) {
      narrator.model = 'index';
      narrator.source = item.source;
      bookStyle = item.style;
      $('#nstyle').innerHTML = options(
        [...new Set([...popular, item.style])].map((s) => [s, s]).concat([['more', '更多情绪…']]),
        item.style,
      );
    }
    sync();
  };
  sync();
  $('#nstyle').onchange = () => {
    if ($('#nstyle').value === 'more') {
      show('选择旁白情绪', '<div class="taglist"></div>');
      $('#nstyle').value = bookStyle;
      for (const style of styles) {
        const button = el('button');
        button.textContent = style;
        button.onclick = () => {
          bookStyle = style;
          $('#nstyle').innerHTML = options(
            [...new Set([...popular, style])].map((s) => [s, s]).concat([['more', '更多情绪…']]),
            style,
          );
          modal.close();
        };
        $('.taglist').append(button);
      }
    } else bookStyle = $('#nstyle').value;
  };
  $('#nsource').onchange = () => {
    narrator.source = $('#nsource').value;
  };
  $('#nvoice').onchange = () => {
    if ($('#nvoice').value === 'more') {
      $('#nvoice').value = narrator.voice;
      showVoices(true);
      return;
    }
    narrator.model = defaultModel($('#nvoice').value);
    sync();
  };
  $('#nmodel').onchange = (e) => {
    narrator.model = e.target.value;
    sync();
  };
  const drop = $('#txtDrop'),
    filename = $('#txtName');
  const clearSelection = () => {
    request = null;
    btn.textContent = '检查文本';
    preview.textContent = '';
    msg.textContent = '';
    filename.classList.remove('err');
    filename.textContent = '单个文件 · 1 MiB 以内 · 最多 20 万字符';
    filename.title = '';
  };
  file.onchange = () => {
    clearSelection();
    if (!file.files.length) return;
    filename.textContent = filename.title = file.files[0].name;
    form.requestSubmit();
  };
  drop.ondragenter = drop.ondragover = (e) => {
    if (!e.dataTransfer.types.includes('Files')) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = file.disabled ? 'none' : 'copy';
    drop.classList.toggle('dragging', !file.disabled);
  };
  drop.ondragleave = (e) => {
    if (!drop.contains(e.relatedTarget)) drop.classList.remove('dragging');
  };
  drop.ondrop = (e) => {
    e.preventDefault();
    drop.classList.remove('dragging');
    if (file.disabled) return;
    const { files, items } = e.dataTransfer;
    if (files.length !== 1 || items?.[0]?.webkitGetAsEntry?.()?.isDirectory) {
      file.value = '';
      clearSelection();
      filename.classList.add('err');
      filename.textContent = '请只拖入一个 TXT 文件，不支持文件夹';
      return;
    }
    file.files = files;
    file.dispatchEvent(new Event('change', { bubbles: true }));
  };
  form.onsubmit = async (e) => {
    e.preventDefault();
    btn.disabled = true;
    msg.textContent = '';
    for (const input of form.querySelectorAll('input,select')) input.disabled = true;
    try {
      if (!narrator.voice) throw Error('请先添加或选择旁白人物');
      if (request) {
        Object.assign(request.row, {
          voice: narrator.voice,
          model: narrator.model,
          source: $('#nsource').value,
          style: $('#nstyle').value,
          strength: +form.elements.nstrength.value,
        });
        request.fmt = $('#nfmt').value;
        request.autoPublish = form.querySelector('#autoCloud').checked;
        const task = await api('/books/start', request);
        if (form.isConnected) {
          clearSelection();
          form.querySelector('#autoCloud').checked = !!prefs.autoPublishBooks;
          file.value = '';
          msg.textContent = '已开始合成「' + task.name + '」，可关闭此窗口。';
        }
        poll();
        return;
      }
      const f = file.files[0];
      if (!f || !/\.txt$/i.test(f.name)) throw Error('仅支持 .txt 文件，请将 Word 或 PDF 另存为纯文本。');
      if (!f.size) throw Error('所选 TXT 文件为空。');
      if (f.size > 1024 * 1024) throw Error(`文件大小 ${f.size.toLocaleString()} 字节，超过 1 MiB 上限。`);
      const data = await audioData(f);
      const payload = {
        name: f.name,
        data,
        fmt: $('#nfmt').value,
        row: {
          voice: narrator.voice,
          model: narrator.model,
          source: $('#nsource').value,
          style: $('#nstyle').value,
          strength: +form.elements.nstrength.value,
        },
      };
      const info = await api('/books/preview', payload);
      request = payload;
      const duration =
        info.minutes >= 60
          ? Math.floor(info.minutes / 60) + ' 小时 ' + (info.minutes % 60) + ' 分钟'
          : info.minutes + ' 分钟';
      preview.innerHTML = `<b>${info.count.toLocaleString()} 字符 · ${info.total} 批 · 预计音频${info.count < 240 ? '不足 1 分钟' : '约 ' + duration}</b>${info.minutes >= 60 ? '<p>这是成品播放时长。长篇合成可能需要数小时甚至数天，建议选择 MP3，可在本批结束后暂停。</p>' : ''}<p class="excerpt">${esc(info.preview)}</p>`;
      btn.textContent = '生成整本有声书';
    } catch (e) {
      msg.textContent = e.message;
      if (!request) {
        filename.classList.add('err');
        filename.textContent = filename.title = e.message;
      }
    } finally {
      btn.disabled = false;
      for (const input of form.querySelectorAll('input,select')) input.disabled = false;
      form.querySelector('#nsource').disabled = narrator.model !== 'index';
    }
  };
  $('#backBooks').onclick = () => refreshBooks().catch((e) => note(e.message));
}
function variant(v) {
  if (!podcastPage || !['B', 'C'].includes(v)) return;
  mode = v;
  draw();
  window.scrollTo(0, 0);
}
$('#title').onclick = () => {
  show(
    '播客名称',
    `<input type="text" maxlength="40" value="${esc(state.title)}" id="newtitle"><button class="wide primary" id="rename">保存名称</button>`,
  );
  $('#rename').onclick = () => {
    mark();
    state.title = $('#newtitle').value.trim() || '未命名剧本';
    modal.close();
    draw();
  };
};
$('#help').onclick = () =>
  singlePage
    ? show(
        '单句试听',
        '<p>输入文字，选择人物，点击生成试听。默认使用 Qwen，在本机保存。可用模型取决于本机安装。</p>',
      )
    : shelfPage
      ? show(
          '有声书使用说明',
          '<p>在声线库试听并选择旁白，再导入 TXT 文件。使用克隆声线和 IndexTTS-2 时，可在情感参考库选择「用于旁白」。</p><p>检查预览和自动发布选项后开始生成。合成时可关闭页面，保持 Mac 和服务运行。进度和成品可在本地书架查看。</p>',
        )
      : show(
          '使用说明',
          `<p>直接写台词，点人物换声线，点情绪设置本句。按 Enter 拆句，Shift + Enter 换行。单句和播客各自保存草稿。有声书只接收 TXT 文件。</p>
<p>点击行尾星形按钮生成并试听。生成播客会复用未修改的录音。需要换一个版本时，使用「重新生成本句」。多轨混音在「合成设置」里。</p>
<p>[愤怒:90] 指定本段强度，[兴奋] 沿用滑块，[默认] 恢复本句设置，[停顿:0.5秒] 插入静音。内置角色可用 [情感:压低声音]。IndexTTS-2 优先用来源录音，没有相应录音时使用预设或原声。</p>
<p>每个剧本最多 80 句，一次生成最多 3000 字符和 150 段。长文请用「有声书」。本机浏览器保存当前草稿和最近 25 个生成版本，清理站点数据会清除这些记录。请勿在多个标签页同时编辑。</p>`,
        );
$('#save').onclick = () => {
  let a = document.createElement('a');
  a.href = URL.createObjectURL(
    new Blob(
      [
        rows()
          .map((r) => name(r.voice) + '：[' + r.style + ':' + r.strength + ']' + r.text)
          .join('\n'),
      ],
      { type: 'text/plain;charset=utf-8' },
    ),
  );
  a.download = state.title + '.txt';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
  note('已导出人物、情绪和台词文本');
};
$('#logo').innerHTML = icon('sound', 24);
for (let k of ['save', 'undo', 'redo', 'prev', 'next']) $('#' + k).innerHTML = icon(k) + $('#' + k).innerHTML;
$('#versions').onclick = historyView;
// Use native navigation even when the browser cannot focus the opening tab.
const currentTab = $(shelfPage ? '#books' : singlePage ? '#singleTab' : '#editorTab');
currentTab.setAttribute('aria-current', 'page');
currentTab.onclick = (event) => {
  if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  window.scrollTo(0, 0);
};
$('#voices').onclick = () => showVoices(shelfPage);
$('#close').onclick = () => $('#voiceImport').close();
$('#voiceImport').onclose = () => $('#ref').pause();
$('#options').onclick = settingsDialog;
$('#whole').onclick = () => make(true);
$('#undo').onclick = () => undo(true);
$('#redo').onclick = () => undo(false);
$('#all').onclick = all;
$('#play').onclick = toggle;
for (let k of ['prev', 'next'])
  $('#' + k).onclick = () => {
    const i = state.sel + (k === 'prev' ? -1 : 1);
    select(i);
    if (ready(cur())) playLine(i);
    reveal();
  };
$('#wave').onclick = (e) => {
  if (!Number.isFinite(audio.duration)) return;
  let r = $('#wave').getBoundingClientRect();
  audio.currentTime = ((e.clientX - r.left) / r.width) * audio.duration;
};
const cycle = () => variant(mode === 'B' ? 'C' : 'B');
$$('.switch button').forEach(
  (b) => (b.onclick = () => (b.dataset.v ? variant(b.dataset.v) : cycle(+b.dataset.step))),
);
document.addEventListener('keydown', (e) => {
  if (
    !state ||
    !podcastPage ||
    document.querySelector('dialog[open]') ||
    e.target.closest('input,textarea,select,[contenteditable]') ||
    e.metaKey ||
    e.altKey ||
    e.ctrlKey
  )
    return;
  if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
    e.preventDefault();
    cycle(e.key === 'ArrowLeft' ? -1 : 1);
  }
});
modal.onclose = () => {
  if (!modal.open) {
    stopDialogAudio();
    modal.replaceChildren();
  }
};
window.onresize = () => $$('.line textarea').forEach(resize);
const catalog = {
  base: ['Qwen3-TTS Base', '克隆自己的声音', '导入授权录音和原文，适合自然旁白与长篇朗读。', '3.10 GB'],
  custom: ['Qwen3-TTS CustomVoice', '使用内置人物', '提供 9 个角色和情绪指令，无需准备录音。', '4.52 GB'],
  index: [
    'IndexTTS-2',
    '为克隆人物增加情绪',
    '支持独立情感参考和强度。另需安装引擎及依赖，模型限非商业用途。',
    '4.69 GB',
  ],
  fish: [
    'Fish Audio S2 Pro',
    '克隆与语气标签',
    '适用于克隆人物。情绪按文字标签近似，商业用途需另行授权。',
    '6.73 GB',
  ],
  samples: ['人物试听', '生成 9 条试听', '仅在本机生成，完成后到人物管理试听。', '无需下载'],
};
let modelState = {},
  lastModels = '';
function paintModels(s) {
  if (!s.models) return;
  modelState = s.models;
  const active = s.installing ? s.model : null;
  $('#installStatus').textContent = active ? catalog[active][0] + ' · ' + s.msg : '';
  $('#models').textContent = active ? '安装中…' : '模型管理';
  if (!$('#modelCards')) return;
  for (const [id, [title]] of Object.entries(catalog)) {
    const card = $('#card-' + id);
    card.hidden = id === 'samples' && (!modelState.custom || modelState.samples);
    const action = card.querySelector('button'),
      ready = modelState[id],
      running = active === id,
      failed = s.model === id && s.phase === 'error';
    action.disabled = ready || busy;
    action.textContent = running
      ? id === 'samples'
        ? '生成中'
        : '安装中'
      : ready
        ? id === 'samples'
          ? '已生成'
          : '已安装'
        : failed
          ? '重试'
          : id === 'samples'
            ? '生成试听'
            : '一键安装';
    action.className = ready ? 'done' : 'primary';
    const meter = card.querySelector('progress');
    meter.hidden = !running;
    if (s.percent == null) meter.removeAttribute('value');
    else meter.value = s.percent;
    const msg = card.querySelector('small');
    msg.className = failed ? 'err' : '';
    msg.textContent =
      running || failed ? s.msg + (running && s.percent != null ? ' · ' + s.percent + '%' : '') : '';
  }
  $('#modelNote').textContent = active
    ? '安装由本机服务执行，关闭网页后仍会继续。'
    : busy
      ? '合成任务完成后即可安装。'
      : '可单独安装任意模型。已有模型会自动识别。';
}
function showModels() {
  show(
    '模型管理',
    '<p id="modelNote"></p><div id="modelCards"></div><small>下载量为模型文件大小。请保持服务运行，网络中断后可重试。不会上传录音。</small>',
  );
  for (const [id, [title, usage, desc, amount]] of Object.entries(catalog)) {
    let card = el('div');
    card.id = 'card-' + id;
    card.className = 'modelCard';
    card.innerHTML = `<div class="between"><div><b>${usage}</b><div class="modelName">${title} · ${amount}</div></div><button disabled>检查中</button></div><p>${desc}</p><progress hidden max="100"></progress><small role="status"></small>`;
    card.querySelector('button').onclick = async () => {
      if (busy) return;
      if (
        id !== 'samples' &&
        !confirm(
          `安装 ${title}？\n模型下载约 ${amount}。${id === 'index' ? '另需独立依赖，建议预留 10 GB。请遵守非商业许可。' : ''}\n只从固定公开来源下载，不会上传声音文件。`,
        )
      )
        return;
      card.querySelector('button').disabled = true;
      try {
        await api('/models/install', { model: id, confirm: true });
        installing = true;
        await poll();
      } catch (e) {
        card.querySelector('button').disabled = false;
        $('#modelNote').textContent = e.message;
      }
    };
    $('#modelCards').append(card);
  }
  api('/models')
    .then(({ paths }) => {
      for (const [id, info] of Object.entries(paths)) {
        const card = $('#card-' + id);
        if (!card) continue;
        const btn = el('button');
        btn.className = 'location';
        btn.textContent = (info.size ? (info.size / 1024 ** 3).toFixed(2) + ' GiB · ' : '') + info.path;
        btn.title = '在访达打开 ' + info.path;
        btn.disabled = !info.size;
        btn.onclick = () => api('/models/reveal', { model: id }).catch((e) => note(e.message));
        card.append(btn);
      }
    })
    .catch((e) => note(e.message));
  paintModels(status);
  poll();
}
$('#models').onclick = showModels;
async function reconcileModels(s) {
  if (!s.models) return;
  const stamp = JSON.stringify(s.models);
  const changed = stamp !== lastModels;
  lastModels = stamp;
  paintModels(s);
  if (s.installing) {
    installing = true;
    return;
  }
  if (!changed && !installing) return;
  installing = false;
  indexReady = s.models.index;
  await loadVoices();
  if (shelfPage) {
    const select = $('#nvoice');
    if (select) select.innerHTML = voiceOpts(select.value || preferredVoice());
  } else {
    for (const row of rows()) {
      if (!row.voice) row.voice = preferredVoice();
      reconcileVoice(row);
    }
  }
  await reloadBank();
  if (!shelfPage && changed && document.activeElement?.tagName !== 'TEXTAREA') draw();
  if (s.model && s.phase !== 'error' && !modal.open) note(s.msg);
}
async function boot() {
  const [info] = await Promise.all([api('/models'), loadVoices(), reloadBank()]);
  modelState = info.models;
  baseReady = info.models.base;
  lastModels = JSON.stringify(modelState);
  updateSetup();
  let saved;
  try {
    saved = JSON.parse(localStorage.getItem(key));
  } catch {}
  state = saved?.state || fresh();
  for (const row of rows()) {
    if (!row.voice) row.voice = preferredVoice();
    reconcileVoice(row);
  }
  if (singlePage && !getVoice(cur().voice)) state.list[0] = { ...lineDefaults(), text: cur().text };
  if (shelfPage) {
    state = fresh();
    renderBooksPage();
    await poll();
    return;
  }
  versions = saved?.versions || [];
  pending = saved?.pending || null;
  mode = singlePage ? 'A' : saved?.mode === 'C' ? 'C' : 'B';
  document.title = (singlePage ? '单句' : '播客') + ' · 声线工作台';
  document.body.classList.add(singlePage ? 'singlePage' : 'podcastPage');
  draw();
  warmLines();
  poll();
}
boot().catch((e) => {
  $('#canvas').textContent = '载入失败，请刷新重试。' + e.message;
  console.error(e);
});

async function publishBook(item) {
  const dialog = document.createElement('dialog');
  dialog.className = 'cloudDialog';
  dialog.innerHTML = `<div class="between"><h3>iCloud 私人书架</h3><button aria-label="关闭" class="ico">${icon('close')}</button></div>
    <p id="cloudPath"></p><strong id="cloudResult" role="status">正在检查 iCloud 云盘…</strong>
    <p>仅复制成品音频，不上传 TXT、音色和情感参考，也不创建共享链接。请保持书架文件夹为私有。</p>
    <p>在同一 Apple 账户的 iPhone 或 iPad 上，打开「文件」→「浏览」→「iCloud 云盘」→「声线工作台 · 私人书架」。</p>
    <div id="cloudActions" class="flex"></div>`;
  document.body.append(dialog);
  let timer;
  dialog.onclose = () => {
    clearTimeout(timer);
    dialog.remove();
    refreshBooks();
  };
  const find = (s) => dialog.querySelector(s),
    result = find('#cloudResult'),
    actions = find('#cloudActions');
  const close = find('.ico');
  close.onclick = () => dialog.close();
  dialog.showModal();
  const states = {
    absent: '尚未在此 Mac 的 iCloud 云盘检测到副本',
    local: '文件已复制，尚未确认同步',
    pending: '等待 iCloud 上传',
    uploading: 'iCloud 正在上传',
    uploaded: 'macOS 已确认上传 · 其他设备请在「文件」中查看',
    unknown: '无法确认上传状态，请检查访达',
    error: 'iCloud 同步异常，请检查空间和网络',
  };
  function action(label, op, cls = 'border') {
    const b = document.createElement('button');
    b.textContent = label;
    b.className = cls;
    b.onclick = () => run(op);
    actions.append(b);
  }
  async function run(op, auto = false) {
    if (
      op === 'withdraw' &&
      !confirm('撤回后，iCloud 云盘中的这份音频会从所有同步设备移除。Mac 工作台的本地原件保留。确定撤回？')
    )
      return;
    clearTimeout(timer);
    dialog.oncancel = (e) => e.preventDefault();
    close.disabled = true;
    actions.querySelectorAll('button').forEach((b) => (b.disabled = true));
    if (!auto) result.textContent = op === 'publish' ? '正在复制并校验成品…' : '正在检查…';
    try {
      const data = await api('/books/' + op, { id: item.id });
      if (op === 'reveal') return;
      find('#cloudPath').textContent =
        'iCloud 云盘 / ' + data.folder + ' / ' + data.name + ' · ' + (data.size / 1048576).toFixed(2) + ' MB';
      result.textContent =
        op === 'withdraw'
          ? '已移除本机同步目录副本，云端撤回以 iCloud 同步为准。'
          : states[data.state] || states.unknown;
      actions.replaceChildren();
      if (data.state === 'absent') action('确认发布到 iCloud', 'publish', 'primary wide');
      else {
        action('在访达中查看', 'reveal');
        action('刷新状态', 'icloud');
        if (data.managed) action('撤回', 'withdraw', 'danger');
        if (['pending', 'uploading', 'local'].includes(data.state))
          timer = setTimeout(() => run('icloud', true), 6000);
      }
    } catch (e) {
      result.textContent = e.message;
      actions.replaceChildren();
      action('重新检查', 'icloud');
    } finally {
      close.disabled = false;
      dialog.oncancel = null;
      actions.querySelectorAll('button').forEach((b) => (b.disabled = false));
    }
  }
  await run('icloud');
}

// Coordinate playback across the script, the shelf and preview players.
document.addEventListener(
  'play',
  (e) => {
    if (e.target.tagName !== 'AUDIO') return;
    clearTimeout(playTimer);
    if (pendingPreview && e.target !== audio) {
      reset();
      paint();
    }
    for (const other of document.querySelectorAll('audio')) if (other !== e.target) other.pause();
  },
  true,
);
document.addEventListener(
  'close',
  (e) => {
    if (e.target.tagName === 'DIALOG') e.target.querySelectorAll('audio').forEach((a) => a.pause());
  },
  true,
);
$('#wave').onkeydown = (e) => {
  if (!['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
  e.stopPropagation();
  e.preventDefault();
  if (Number.isFinite(audio.duration))
    audio.currentTime = Math.max(
      0,
      Math.min(audio.duration, audio.currentTime + (e.key === 'ArrowRight' ? 5 : -5)),
    );
};
