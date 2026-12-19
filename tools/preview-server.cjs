// Interactive REDMI Watch 5 (432x514) web preview server for ATRI RW5 v0.2.0.
// Binds http://127.0.0.1:43150/ (auto-increments port if occupied); read-only workspace static serve.
const http = require('http');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const SRC = path.join(ROOT, 'src');
const START_PORT = Number(process.env.ATRI_PREVIEW_PORT || 43150);

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.txt': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.otf': 'font/ttf',
  '.ttf': 'font/ttf',
  '.opus': 'audio/ogg; codecs=opus',
};

const HTML = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>ATRI · REDMI Watch 5 预览 (0.2.1 正式版)</title>
<style>
  @font-face { font-family: atrifont; src: url('/common/atri-text.otf'); }
  * { box-sizing: border-box; user-select: none; -webkit-user-select: none; }
  body {
    margin: 0; min-height: 100vh; background: #0f1724; color: #e2eeff;
    font-family: atrifont, system-ui, sans-serif;
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px; padding: 20px;
  }
  .header { font-size: 15px; color: #9fc5f5; display: flex; gap: 14px; align-items: center; }
  .bezel {
    width: 472px; height: 554px; padding: 20px; border-radius: 46px;
    background: linear-gradient(145deg, #242d3d, #111622);
    box-shadow: 0 24px 60px rgba(0,0,0,0.65), inset 0 0 0 2px rgba(140,196,255,0.22);
  }
  .watch {
    width: 432px; height: 514px; border-radius: 34px; overflow: hidden;
    position: relative; background: #edf7fc; color: #173f5b;
    font-family: atrifont, sans-serif;
  }
  .title-art { position: absolute; inset: 0; }
  .title-background { width: 432px; height: 514px; display: block; }
  .title-logo { position: absolute; top: 10px; left: 10px; width: 224px; height: 98px; object-fit: contain; }
  .title-panel { position: absolute; top: 262px; left: 0; width: 432px; height: 225px; padding: 0 50px; display: flex; flex-direction: column; }
  .title-slot { width: 332px; height: 45px; flex-shrink: 0; }
  .title-button { width: 332px; height: 45px; flex-shrink: 0; display: flex; align-items: center; cursor: pointer; }
  .title-button img { height: 28px; object-fit: contain; display: block; }
  .art { position: absolute; top: 0; left: 0; width: 432px; height: 243px; background: #000; overflow: hidden; cursor: pointer; }
  .art img.bg { position: absolute; top: 0; left: 0; width: 432px; height: 243px; object-fit: fill; display: block; }
  .sp-slot { position: absolute; inset: 0; pointer-events: none; }
  .art img.body { position: absolute; pointer-events: none; object-fit: contain; }
  .dialogue-backdrop { position: absolute; top: 243px; left: 0; width: 432px; height: 271px; display: block; }
  .dialogue-panel { position: absolute; top: 243px; left: 0; width: 432px; height: 271px; padding: 0; }
  .speaker-row { position: absolute; top: 0; left: 0; width: 432px; height: 36px; padding: 4px 22px 0; display: flex; justify-content: space-between; align-items: center; }
  .speaker { font-size: 23px; color: #167eae; width: 388px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
  .chapter { font-size: 16px; color: #6d91aa; width: 170px; text-align: right; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
  .dialogue-scroll {
    position: absolute; top: 40px; left: 24px; width: 384px; height: 162px;
    overflow-y: auto; scrollbar-width: none; -ms-overflow-style: none;
    touch-action: pan-y; cursor: grab;
  }
  .dialogue-scroll::-webkit-scrollbar,
  .overlay::-webkit-scrollbar,
  .menu-overlay::-webkit-scrollbar,
  .full-panel::-webkit-scrollbar,
  .choice-list::-webkit-scrollbar { display: none; }
  .dialogue-scroll.dragging { cursor: grabbing; }
  .dialogue-text { width: 384px; color: #173f5b; }
  .dialogue-line { display: block; width: 384px; white-space: nowrap; overflow: hidden; color: #173f5b; }
  .auto-badge {
    position: absolute; left: 184px; top: 198px; width: 64px; height: 16px; line-height: 16px;
    text-align: center; font-size: 11px; color: #fff; background: #176690;
    border-radius: 8px; cursor: pointer; z-index: 5;
  }
  .toolbar { position: absolute; top: 214px; left: 0; width: 432px; height: 44px; padding: 0 34px; display: flex; justify-content: space-between; align-items: center; }
  .tool { font-size: 20px; color: #185979; padding: 8px; cursor: pointer; }
  .overlay, .full-panel { position: absolute; inset: 0; background: #edf7fc; padding: 18px 24px; display: flex; flex-direction: column; overflow-y: auto; scrollbar-width: none; -ms-overflow-style: none; }
  .menu-overlay { position: absolute; inset: 0; background: #edf7fc; padding: 18px 32px; display: flex; flex-direction: column; overflow-y: auto; scrollbar-width: none; -ms-overflow-style: none; }
  .menu-title, .panel-title { font-size: 26px; color: #176690; margin-bottom: 6px; line-height: 34px; }
  .panel-subtitle { font-size: 16px; color: #6d91aa; margin-bottom: 6px; line-height: 22px; }
  .menu-action { height: 46px; line-height: 46px; font-size: 21px; color: #176690; background: #dfedf6; border-radius: 8px; margin-bottom: 8px; padding-left: 16px; cursor: pointer; flex-shrink: 0; }
  .reading-action { height: 39px; line-height: 39px; font-size: 20px; margin-bottom: 6px; }
  .menu-action.muted { color: #6d91aa; }
  .menu-action.disabled { color: #8eaac0; }
  .confirm-text { font-size: 22px; color: #176690; margin: 24px 0; line-height: 30px; word-break: break-word; }
  .error-text { font-size: 20px; color: #ac5966; margin: 16px 0 24px; line-height: 28px; word-break: break-word; }
  .choice-panel { position: absolute; inset: 0; background: #edf7fc; padding: 18px; display: flex; flex-direction: column; }
  .choice-title { font-size: 23px; color: #176690; margin-bottom: 8px; text-align: center; }
  .choice-list { flex: 1; display: flex; flex-direction: column; gap: 8px; justify-content: center; overflow-y: auto; scrollbar-width: none; -ms-overflow-style: none; }
  .choice { padding: 14px; background: #d8eaf5; border-radius: 12px; font-size: 21px; line-height: 25px; color: #176690; text-align: center; cursor: pointer; }
  .choice.disabled { color: #8eaac0; }
  .small-action { font-size: 18px; color: #6d91aa; text-align: center; padding: 8px; cursor: pointer; }
  .slot-list { flex: 1; display: flex; flex-direction: column; gap: 8px; }
  .slot-card { height: 84px; padding: 7px 12px; border-radius: 12px; display: flex; flex-direction: column; justify-content: center; cursor: pointer; background: #e5f1f8; flex-shrink: 0; }
  .slot-card.occupied { background: #d8eaf5; }
  .slot-title { font-size: 21px; color: #175d85; line-height: 26px; }
  .slot-meta { font-size: 15px; color: #6d91aa; line-height: 19px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
  .slot-preview { font-size: 17px; color: #3b769b; line-height: 22px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
  .pager { height: 44px; display: flex; justify-content: space-between; align-items: center; flex-shrink: 0; }
  .pager-action { font-size: 19px; color: #2075a4; padding: 6px; cursor: pointer; }
  .gallery-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
  .op-pill { padding: 4px 12px; font-size: 18px; color: #fff; background: #176690; border-radius: 10px; cursor: pointer; }
  .gallery-grid { flex: 1; display: grid; grid-template-columns: 1fr 1fr; gap: 10px; align-content: start; }
  .gallery-card { height: 172px; padding: 6px; background: #e2eff7; border-radius: 12px; display: flex; flex-direction: column; align-items: center; cursor: pointer; }
  .gallery-card img { width: 174px; height: 112px; object-fit: contain; background: #000; }
  .gallery-card span { font-size: 16px; color: #176690; text-align: center; margin-top: 6px; line-height: 20px; }
  .cg-panel { position: absolute; inset: 0; background: #edf7fc; display: flex; flex-direction: column; }
  .cg-image { width: 432px; height: 432px; object-fit: contain; cursor: pointer; }
  .cg-caption { width: 432px; height: 28px; font-size: 18px; color: #176690; text-align: center; line-height: 28px; }
  .cg-controls { width: 432px; height: 54px; padding: 0 12px; display: flex; justify-content: space-between; align-items: center; }
  .end-panel { position: absolute; inset: 0; background: #edf7fc; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 24px; gap: 12px; }
  .game-title { font-size: 26px; color: #173f5b; text-align: center; }
  .subtitle { font-size: 18px; color: #6d91aa; text-align: center; margin-bottom: 10px; }
  .action { height: 52px; line-height: 52px; width: 340px; color: #176690; background: #d8eaf5; border-radius: 14px; text-align: center; font-size: 22px; cursor: pointer; }
  .opening-screen { position: absolute; inset: 0; background: #000; display: flex; flex-direction: column; align-items: center; justify-content: center; cursor: pointer; }
  .opening-frame { width: 432px; height: 243px; object-fit: contain; }
  .opening-hint { margin-top: 24px; font-size: 18px; color: #8eaac0; }
  .toast {
    position: absolute; left: 50%; bottom: 24px; transform: translateX(-50%);
    background: rgba(23, 63, 91, 0.92); color: #edf7fc;
    font-size: 17px; padding: 8px 16px; border-radius: 12px;
    pointer-events: none; white-space: nowrap; z-index: 50;
  }
  .controls-bar { display: flex; gap: 10px; font-size: 13px; }
  .controls-bar button { background: #1e2a3d; color: #cde2ff; border: 1px solid #3c5478; padding: 5px 10px; border-radius: 6px; cursor: pointer; }
  .status-bar { font-size: 12px; color: #8fb8eb; }
</style>
</head>
<body>
  <div class="header">
    <span>《ATRI》REDMI Watch 5 预览 (v0.2.1 正式版 · 432×514)</span>
    <span id="audioBadge">screenState=TITLE | track=title</span>
  </div>
  <div class="bezel"><div class="watch" id="app"></div></div>
  <div class="controls-bar">
    <button id="btnToggleTrue">切换标题状态 (初始/TRUE END/allClear)</button>
    <button id="btnJumpB103">跳至 b103 结尾触发剧情 OP</button>
    <button id="btnUnmute">激活音频播放</button>
  </div>
  <div class="status-bar">432×243 背景/CG · 亚托莉 310px / 全 7 角色 · 标题曲 BGM20 · 432×243@5fps OP</div>
<script type="module">
import { graph } from '/common/graph.js';
import { create, checkpoint, restore, locate, advance, choose, skipChapter, previous, trueAvailable, startTrue } from '/common/engine.js';
import { autoSpeeds, autoWait } from '/common/auto-reader.js';
import { framePath, OPENING_FRAMES, makeOpeningClock } from '/common/opening.js';
import { SCREEN_STATE, resolveScreenState } from '/common/title-music.js';

const PREFIX = 'atri_rw5_';
const SETTINGS_KEY = PREFIX + 'settings_v1';
const PROGRESS_KEY = PREFIX + 'progress_v1';
const slotKey = (n) => PREFIX + 'slot_v1_' + n;
const KINSOKU_NO_START = '。，、！？：；」』”）’…—·～.,!?:;)';
const KINSOKU_NO_END = '「『（“‘';

function isOpeningStraightQuote(chars, index) {
  if (!chars[index] || chars[index].c !== '"') return false;
  if (index === 0) return true;
  const prev = chars[index - 1].c;
  return prev === '\\n' || prev === ' ' || prev === '\\u3000' || KINSOKU_NO_END.indexOf(prev) >= 0;
}
function isClosingStraightQuote(chars, index) {
  return !!chars[index] && chars[index].c === '"' && !isOpeningStraightQuote(chars, index);
}
function wrapDialogueLayout(text, fs) {
  const src = String(text || '');
  if (!src) return [{ start: 0, end: 0, text: '' }];
  const chars = [];
  for (let i = 0; i < src.length; ) {
    const cp = src.codePointAt(i);
    const c = String.fromCodePoint(cp);
    const cw = c === '\\n' ? 0 : cp >= 128 ? 1 : /[A-ZMW@%&]/.test(c) ? 0.70 : /[a-z0-9]/.test(c) ? 0.58 : 0.42;
    chars.push({ c, cw, start: i, end: i + c.length });
    i += c.length;
  }
  const out = [];
  const max = 368 / fs;
  const isAlnum = (ch) => /^[A-Za-z0-9\\uFF10-\\uFF19\\uFF21-\\uFF3A\\uFF41-\\uFF5A]$/.test(ch);
  let idx = 0;
  while (idx < chars.length) {
    if (chars[idx].c === '\\n') {
      out.push({ start: chars[idx].start, end: chars[idx].start, text: '' });
      idx++;
      continue;
    }
    let line = '';
    let width = 0;
    const lStart = chars[idx].start;
    let lEnd = chars[idx].start;
    let count = 0;
    while (idx < chars.length && chars[idx].c !== '\\n') {
      const item = chars[idx];
      if (count > 0 && width + item.cw > max) break;
      line += item.c;
      width += item.cw;
      lEnd = item.end;
      idx++;
      count++;
    }
    if (idx < chars.length && chars[idx].c !== '\\n' && count > 1) {
      if (isAlnum(chars[idx].c) && isAlnum(chars[idx - 1].c)) {
        let back = 0;
        while (back < count - 1 && back < 12 && isAlnum(chars[idx - 1 - back].c)) back++;
        if (back > 0 && back < count - 1) {
          idx -= back;
          const cutPos = chars[idx].start;
          line = src.slice(lStart, cutPos);
          lEnd = cutPos;
          count -= back;
        }
      }
      if (count > 1 && idx < chars.length && chars[idx].c !== '\\n') {
        const lastCh = chars[idx - 1];
        const nextCh = chars[idx];
        const noEnd = KINSOKU_NO_END.indexOf(lastCh.c) >= 0 || isOpeningStraightQuote(chars, idx - 1);
        const noStart = KINSOKU_NO_START.indexOf(nextCh.c) >= 0 || isClosingStraightQuote(chars, idx);
        if (noEnd) {
          idx--;
          line = line.slice(0, line.length - lastCh.c.length);
          lEnd = lastCh.start;
        } else if (noStart && count > 2) {
          idx--;
          line = line.slice(0, line.length - lastCh.c.length);
          lEnd = lastCh.start;
        }
      }
    }
    out.push({ start: lStart, end: lEnd, text: line });
    if (idx < chars.length && chars[idx].c === '\\n') idx++;
  }
  return out.length ? out : [{ start: 0, end: 0, text: '' }];
}
let curLayout = [];
let layoutTextKey = null;
let layoutFontKey = null;

function esc(v) {
  return String(v == null ? '' : v)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function readJson(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' ? parsed : fallback;
  } catch (e) {
    return fallback;
  }
}

let progress = readJson(PROGRESS_KEY, {});
const savedSettings = readJson(SETTINGS_KEY, {});
let fontSize = savedSettings.fontSize === 28 ? 28 : 24;
let textSpeed = savedSettings.textSpeed === 30 ? 30 : 0;
let autoSpeed = (savedSettings.autoSpeed === 0 || savedSettings.autoSpeed === 2) ? savedSettings.autoSpeed : 1;
let soundEnabled = savedSettings.soundEnabled !== false;
let autoEnabled = false;

let mode = 'title';
let subOrigin = 'title';
let resumeMode = 'play';
let session = create(graph, progress);
let frames = [];
let cachedFile = '';
let currentFrame = null;
let fullText = '';
let displayText = '';
let chapterLabel = '';
let endingLabel = '阅读完毕';
let errorText = '';
let options = [];

let typingTimer = null;
let typingGen = 0;
let autoTimer = null;
let autoGeneration = 0;
let touchReading = false;
let dialogueDragged = false;
let dialogueTouch = null;

let gallery = [];
let galleryPage = 0;
let cgIndex = 0;
let cgVariant = 0;

let slotRole = 'load';
let slotPage = 0;
let slotsReturn = 'title';
let slotData = [];
let pendingSlot = null;
let pendingSave = null;
let pendingDeleteSlot = null;
let slotLongPressed = false;
let slotHoldTimer = null;
let slotTouch = null;

let opClock = null;
let opFrameSrc = '/common/opening/00/00.jpg';
let afterOp = 'gallery';

let toastText = '';
let toastTimer = null;
let loadSeq = 0;

let playMounted = false;
let bgSwapGen = 0;
let currentBgSrc = '';
const spriteSlots = [
  { src: '', gen: 0 },
  { src: '', gen: 0 },
  { src: '', gen: 0 },
];
const preloadedUrls = new Set();

function resetPlayStage() {
  playMounted = false;
  bgSwapGen++;
  currentBgSrc = '';
  for (let i = 0; i < 3; i++) {
    spriteSlots[i].src = '';
    spriteSlots[i].gen++;
  }
}

function preloadUrl(url) {
  if (!url || preloadedUrls.has(url)) return;
  if (preloadedUrls.size >= 200) {
    const first = preloadedUrls.values().next().value;
    if (first !== undefined) preloadedUrls.delete(first);
  }
  preloadedUrls.add(url);
  const im = new Image();
  im.src = url;
  if (typeof im.decode === 'function') im.decode().catch(() => {});
}

function preloadUpcoming(idx) {
  for (let k = 1; k <= 5; k++) {
    const fr = frames[idx + k];
    if (!fr || !fr.art) continue;
    preloadUrl(fr.art.background);
    const sps = fr.art.sprites || [];
    for (let i = 0; i < sps.length; i++) {
      if (sps[i] && sps[i].src) preloadUrl(sps[i].src);
    }
  }
}

function updatePlayBackground(bgSrc) {
  const layer = document.getElementById('bgLayer');
  if (!layer || !bgSrc) return;
  if (currentBgSrc === bgSrc && layer.firstElementChild) return;
  const gen = ++bgSwapGen;
  currentBgSrc = bgSrc;
  const img = new Image();
  img.className = 'bg';
  img.src = bgSrc;
  const commit = () => {
    if (gen !== bgSwapGen || !playMounted) return;
    layer.appendChild(img);
    while (layer.children.length > 1) layer.removeChild(layer.firstElementChild);
  };
  if (img.complete && img.naturalWidth > 0) {
    commit();
  } else if (typeof img.decode === 'function') {
    img.decode().then(commit, commit);
  } else {
    img.onload = commit;
    img.onerror = commit;
  }
}

function updateSpriteSlot(i, sprite) {
  const host = document.getElementById('spSlot' + i);
  const slot = spriteSlots[i];
  if (!host || !slot) return;
  if (!sprite || !sprite.src) {
    slot.gen++;
    slot.src = '';
    while (host.firstChild) host.removeChild(host.firstChild);
    return;
  }
  const op = sprite.opacity ?? 1;
  const applyGeom = (el) => {
    el.style.width = sprite.width + 'px';
    el.style.height = sprite.height + 'px';
    el.style.top = sprite.top + 'px';
    el.style.left = sprite.left + 'px';
    el.style.opacity = String(op);
  };
  if (slot.src === sprite.src && host.lastElementChild) {
    applyGeom(host.lastElementChild);
    return;
  }
  const gen = ++slot.gen;
  slot.src = sprite.src;
  const img = new Image();
  img.className = 'body';
  applyGeom(img);
  img.src = sprite.src;
  const commit = () => {
    if (gen !== slot.gen || !playMounted) return;
    host.appendChild(img);
    while (host.children.length > 1) host.removeChild(host.firstElementChild);
  };
  if (img.complete && img.naturalWidth > 0) {
    commit();
  } else if (typeof img.decode === 'function') {
    img.decode().then(commit, commit);
  } else {
    img.onload = commit;
    img.onerror = commit;
  }
}

function mountPlayStage(app) {
  resetPlayStage();
  app.innerHTML =
    '<div id="playStage" style="position:absolute;inset:0;">' +
    '<div class="art" id="artTap"><div id="bgLayer" style="position:absolute;inset:0;"></div>' +
    '<div class="sp-slot" id="spSlot0"></div><div class="sp-slot" id="spSlot1"></div><div class="sp-slot" id="spSlot2"></div></div>' +
    '<img class="dialogue-backdrop" src="/common/dialogue_bg.jpg"/>' +
    '<div class="dialogue-panel">' +
    '<div class="speaker-row"><span class="speaker" id="speakerText"></span></div>' +
    '<div class="dialogue-scroll" id="dlgTap"><div class="dialogue-text" id="dlgText"></div></div>' +
    '<div class="auto-badge" id="autoBadge" style="display:none;">AUTO</div>' +
    '<div class="toolbar"><span class="tool" id="tBack">上一句</span><span class="tool" id="tMenu">菜单</span><span class="tool" id="tNext">下一句 ›</span></div>' +
    '</div></div>';
  playMounted = true;
  app.querySelector('#artTap').onclick = doAdvance;
  app.querySelector('#autoBadge').onclick = () => {
    autoEnabled = !autoEnabled;
    clearAuto();
    const badge = document.getElementById('autoBadge');
    if (badge) badge.style.display = autoEnabled ? '' : 'none';
    armAuto();
  };
  app.querySelector('#tNext').onclick = doAdvance;
  app.querySelector('#tBack').onclick = () => {
    stopAuto();
    try { previous(graph, session); renderFrame(); } catch (e) { fail(e.message); }
  };
  app.querySelector('#tMenu').onclick = () => {
    clearTyping();
    displayText = fullText;
    resumeMode = mode;
    mode = 'menu';
    render();
  };
  attachDialogueDrag(app.querySelector('#dlgTap'));
}

const bgm = new Audio();
bgm.loop = true;
let curTrack = '';

function persistSettings() {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify({ fontSize, textSpeed, autoSpeed, soundEnabled }));
  } catch (e) {}
}

function persistProgress() {
  try {
    localStorage.setItem(PROGRESS_KEY, JSON.stringify(progress));
  } catch (e) {}
}

function syncProgress() {
  if (!session || session.progression === 'chapter') return;
  const p = session.progress || {};
  let changed = false;
  for (const k of Object.keys(p)) {
    if (p[k] && !progress[k]) {
      progress[k] = p[k];
      changed = true;
    }
  }
  if (changed) {
    persistProgress();
    updateDebugButtons();
  }
}

function updateDebugButtons() {
  const btn = document.getElementById('btnToggleTrue');
  if (!btn) return;
  const label = progress.allClear ? '全通(含亚托莉+TRUE END)' : (progress.b501 && progress.b601) ? 'TRUE END 已解锁' : '初始(无亚托莉)';
  btn.textContent = '切换标题状态：' + label;
}

function syncAudio() {
  const st = resolveScreenState(mode, subOrigin);
  if (!soundEnabled) {
    document.getElementById('audioBadge').textContent =
      'screenState=' + st + ' | track=' + (st === 'GAME' ? 'NONE(静音)' : 'NONE(声音已关闭)');
    if (curTrack) { bgm.pause(); bgm.removeAttribute('src'); curTrack = ''; }
    return;
  }
  document.getElementById('audioBadge').textContent =
    'screenState=' + st + ' | track=' + (st === 'GAME' ? 'NONE(静音)' : st === 'OP' ? 'opening-bgm.opus' : 'title-bgm.opus');
  if (st === SCREEN_STATE.GAME) {
    if (curTrack) { bgm.pause(); bgm.removeAttribute('src'); curTrack = ''; }
  } else if (st === SCREEN_STATE.OP) {
    if (curTrack !== 'op') { bgm.src = '/common/opening-bgm.opus'; bgm.loop = false; curTrack = 'op'; bgm.play().catch(()=>{}); }
  } else {
    if (curTrack !== 'title') { bgm.src = '/common/title-bgm.opus'; bgm.loop = true; curTrack = 'title'; bgm.play().catch(()=>{}); }
  }
}

function showToast(message) {
  toastText = String(message || '');
  if (toastTimer !== null) clearTimeout(toastTimer);
  const existing = document.getElementById('toastEl');
  if (existing) existing.remove();
  const app = document.getElementById('app');
  if (app && toastText) {
    const el = document.createElement('div');
    el.id = 'toastEl';
    el.className = 'toast';
    el.textContent = toastText;
    app.appendChild(el);
  }
  toastTimer = setTimeout(() => {
    toastTimer = null;
    toastText = '';
    const node = document.getElementById('toastEl');
    if (node) node.remove();
  }, 1500);
}

function mountToastIfActive() {
  if (!toastText) return;
  const app = document.getElementById('app');
  if (!app || document.getElementById('toastEl')) return;
  const el = document.createElement('div');
  el.id = 'toastEl';
  el.className = 'toast';
  el.textContent = toastText;
  app.appendChild(el);
}

function clearAuto() {
  if (autoTimer !== null) { clearTimeout(autoTimer); autoTimer = null; }
  autoGeneration++;
}

function clearTyping() {
  clearAuto();
  typingGen++;
  if (typingTimer !== null) { clearTimeout(typingTimer); typingTimer = null; }
}

function stopAuto() {
  autoEnabled = false;
  clearAuto();
}

function canAuto() {
  return autoEnabled && !touchReading && mode === 'play' && typingTimer === null && displayText === fullText;
}

function armAuto() {
  clearAuto();
  if (!canAuto()) return;
  const gen = autoGeneration;
  const curNode = session.node;
  const curIndex = session.index;
  autoTimer = setTimeout(() => {
    if (gen !== autoGeneration) return;
    autoTimer = null;
    if (!canAuto() || session.node !== curNode || session.index !== curIndex) return;
    doAdvance();
  }, autoWait(autoSpeed, fullText.length));
}

function clearSlotHold() {
  if (slotHoldTimer !== null) { clearTimeout(slotHoldTimer); slotHoldTimer = null; }
  slotTouch = null;
}

function readAllSlots() {
  slotData = [];
  for (let i = 0; i < 30; i++) {
    try {
      const raw = localStorage.getItem(slotKey(i + 1));
      slotData[i] = raw ? JSON.parse(raw) : null;
    } catch (e) {
      slotData[i] = { invalid: true };
    }
  }
}

function fail(message) {
  stopAuto();
  if (opClock) { opClock.stop(); opClock = null; }
  clearTyping();
  errorText = String(message || '未知错误');
  mode = 'error';
  render();
}

function mountDialogueRows() {
  const el = document.getElementById('dlgText');
  if (!el) return;
  const src = fullText && fullText.indexOf(displayText) === 0 ? fullText : displayText;
  if (layoutTextKey !== src || layoutFontKey !== fontSize) {
    curLayout = wrapDialogueLayout(src, fontSize);
    layoutTextKey = src;
    layoutFontKey = fontSize;
  }
  const lh = fontSize === 28 ? 40 : 38;
  el.style.minHeight = Math.max(162, curLayout.length * lh) + 'px';
  el.innerHTML = curLayout
    .map((_, i) => '<div class="dialogue-line" data-row="' + i + '" style="height:' + lh + 'px;line-height:' + lh + 'px;font-size:' + fontSize + 'px;"></div>')
    .join('');
  syncDialogueRows();
}

function syncDialogueRows() {
  const el = document.getElementById('dlgText');
  if (!el) return;
  if (!curLayout.length || el.children.length !== curLayout.length) {
    mountDialogueRows();
    return;
  }
  for (let i = 0; i < curLayout.length; i++) {
    const r = curLayout[i];
    const t = displayText.length >= r.end ? r.text : displayText.length > r.start ? displayText.slice(r.start) : '';
    const rowEl = el.children[i];
    if (rowEl) rowEl.textContent = t || '\\u00a0';
  }
}

function updateDialogueDom() {
  syncDialogueRows();
}

async function renderFrame() {
  clearTyping();
  let loc;
  try {
    loc = locate(graph, session);
    syncProgress();
  } catch (e) {
    fail(e.message);
    return;
  }
  if (loc.type === 'choice') {
    options = loc.items || [];
    mode = 'choice';
    render();
    return;
  }
  if (loc.type === 'end') {
    stopAuto();
    endingLabel = (chapterLabel || '故事') + ' · 阅读完毕';
    cachedFile = '';
    frames = [];
    currentFrame = null;
    mode = 'end';
    render();
    return;
  }
  chapterLabel = loc.title;
  if (cachedFile === loc.file && frames[loc.index]) {
    preloadUpcoming(loc.index);
    showFrame(frames[loc.index]);
    return;
  }
  const token = ++loadSeq;
  try {
    const res = await fetch('/common/story/' + loc.file);
    if (!res.ok) throw new Error('剧情读取失败：HTTP ' + res.status);
    const data = await res.json();
    if (token !== loadSeq) return;
    if (!Array.isArray(data) || !data[loc.index]) throw new Error('剧情数据格式错误');
    frames = data;
    cachedFile = loc.file;
    preloadUpcoming(loc.index);
    showFrame(data[loc.index]);
  } catch (e) {
    if (token === loadSeq) fail(e.message);
  }
}

function showFrame(frame) {
  if (!frame) { fail('剧情下标无效'); return; }
  clearTyping();
  currentFrame = frame;
  fullText = String(frame.text || '');
  session.preview = fullText.slice(0, 80);
  displayText = '';
  touchReading = false;
  dialogueDragged = false;
  dialogueTouch = null;
  mode = 'play';
  render();
  const scrollEl = document.getElementById('dlgTap');
  if (scrollEl) scrollEl.scrollTop = 0;

  const speed = autoEnabled ? 30 : textSpeed;
  if (speed === 0) {
    displayText = fullText;
    updateDialogueDom();
    armAuto();
    return;
  }
  const tgen = typingGen;
  const tick = () => {
    if (mode !== 'play' || tgen !== typingGen) return;
    const step = fullText.codePointAt(displayText.length) > 65535 ? 2 : 1;
    displayText = fullText.slice(0, displayText.length + step);
    updateDialogueDom();
    if (displayText.length < fullText.length) {
      typingTimer = setTimeout(tick, speed);
    } else {
      typingTimer = null;
      armAuto();
    }
  };
  tick();
}

function doAdvance() {
  if (mode !== 'play') return;
  clearAuto();
  if (typingTimer !== null) {
    clearTyping();
    displayText = fullText;
    updateDialogueDom();
    armAuto();
    return;
  }
  try {
    const b103 = graph.nodes['b103:*start'];
    const triggerStoryOp = session && session.node === 'b103:*start' && b103 && session.index === b103.count - 1;
    advance(graph, session);
    if (triggerStoryOp) {
      startOp('story');
      return;
    }
    renderFrame();
  } catch (e) {
    fail(e.message);
  }
}

function openSlots(role, returnTo, origin) {
  clearTyping();
  clearSlotHold();
  slotRole = role;
  slotsReturn = returnTo;
  subOrigin = origin;
  slotLongPressed = false;
  slotPage = 0;
  readAllSlots();
  mode = 'slots';
  render();
}

function startOp(after) {
  stopAuto();
  clearTyping();
  afterOp = after;
  mode = 'op';
  render();
  const opImg = document.getElementById('opImg');
  if (opClock) { opClock.stop(); opClock = null; }
  const startedAt = performance.now();
  opClock = makeOpeningClock(
    (fn, ms) => setTimeout(fn, ms),
    (id) => clearTimeout(id),
    () => (curTrack === 'op' && !bgm.paused && bgm.currentTime > 0 ? bgm.currentTime * 1000 : performance.now() - startedAt),
    (src, _x, _y, kf) => {
      opFrameSrc = src;
      if (opImg) opImg.src = src;
      for (let d = 1; d <= 2; d++) {
        if (kf + d < OPENING_FRAMES) { const p = new Image(); p.src = framePath(kf + d); }
      }
    },
    () => finishOp()
  );
  opClock.reset();
  opClock.resume();
}

function finishOp() {
  if (opClock) { opClock.stop(); opClock = null; }
  if (afterOp === 'story') { subOrigin = 'game'; renderFrame(); }
  else { subOrigin = 'title'; mode = afterOp === 'gallery' ? 'gallery' : 'extra'; render(); }
}

function toTitle() {
  stopAuto();
  clearTyping();
  clearSlotHold();
  if (opClock) { opClock.stop(); opClock = null; }
  loadSeq++;
  syncProgress();
  persistProgress();
  subOrigin = 'title';
  cachedFile = '';
  frames = [];
  currentFrame = null;
  mode = 'title';
  render();
}

function render() {
  syncAudio();
  const app = document.getElementById('app');

  if (mode !== 'play' && playMounted) resetPlayStage();

  if (mode === 'title') {
    const unlocked = trueAvailable(graph, { progress });
    const titleBg = progress.allClear ? '/common/title_bg_clear.jpg' : '/common/title_bg.jpg';
    app.innerHTML =
      '<div class="title-art"><img class="title-background" src="' + titleBg + '"/><img class="title-logo" src="/common/title_logo.png"/></div>' +
      '<div class="title-panel">' +
      '<div class="title-slot">' + (unlocked ? '<div class="title-button" id="bTrue"><img src="/common/title_true_end.png"/></div>' : '') + '</div>' +
      '<div class="title-button" id="bStart"><img src="/common/title_start.png"/></div>' +
      '<div class="title-button" id="bLoad"><img src="/common/title_load.png"/></div>' +
      '<div class="title-button" id="bGal"><img src="/common/title_gallery.png"/></div>' +
      '<div class="title-button" id="bExit"><img src="/common/title_exit.png"/></div>' +
      '</div>';
    if (unlocked) {
      app.querySelector('#bTrue').onclick = () => {
        const st = create(graph, progress);
        if (!startTrue(graph, st)) { showToast('完成好结局和坏结局后解锁'); return; }
        st.history = [];
        st.progression = 'story';
        session = st;
        subOrigin = 'game';
        cachedFile = '';
        renderFrame();
      };
    }
    app.querySelector('#bStart').onclick = () => {
      session = create(graph, progress);
      session.progression = 'story';
      subOrigin = 'game';
      cachedFile = '';
      renderFrame();
    };
    app.querySelector('#bLoad').onclick = () => openSlots('load', 'title', 'title');
    app.querySelector('#bGal').onclick = () => {
      subOrigin = 'title';
      mode = 'extra';
      render();
    };
    app.querySelector('#bExit').onclick = () => { bgm.pause(); showToast('预览中已暂停音乐'); };
    mountToastIfActive();
    return;
  }

  if (mode === 'play' && currentFrame) {
    if (!playMounted || !document.getElementById('playStage')) {
      mountPlayStage(app);
    }
    updatePlayBackground(currentFrame.art.background);
    const sps = currentFrame.art.sprites || [];
    for (let i = 0; i < 3; i++) {
      updateSpriteSlot(i, sps[i] || null);
    }
    const spEl = document.getElementById('speakerText');
    if (spEl) spEl.textContent = currentFrame.speaker || '';
    const badge = document.getElementById('autoBadge');
    if (badge) badge.style.display = autoEnabled ? '' : 'none';
    mountDialogueRows();
    const dlgTap = document.getElementById('dlgTap');
    if (dlgTap) dlgTap.scrollTop = 0;
    mountToastIfActive();
    return;
  }

  if (mode === 'choice') {
    app.innerHTML =
      '<div class="choice-panel"><div class="choice-title">选择下一步</div><div class="choice-list">' +
      options.map((c, i) => '<div class="choice' + (c.disabled ? ' disabled' : '') + '" data-i="' + i + '">' + esc(c.text) + '</div>').join('') +
      '</div><div class="small-action" id="cMenu">菜单</div></div>';
    app.querySelectorAll('.choice').forEach(el => {
      el.onclick = () => {
        try {
          choose(graph, session, Number(el.dataset.i));
          renderFrame();
        } catch (e) {
          fail(e.message);
        }
      };
    });
    app.querySelector('#cMenu').onclick = () => {
      clearTyping();
      resumeMode = 'choice';
      mode = 'menu';
      render();
    };
    mountToastIfActive();
    return;
  }

  if (mode === 'menu') {
    app.innerHTML =
      '<div class="menu-overlay"><div class="menu-title">阅读菜单</div>' +
      '<div class="menu-action reading-action" id="mSave">保存进度</div>' +
      '<div class="menu-action reading-action" id="mLoad">读取进度</div>' +
      '<div class="menu-action reading-action" id="mNextCh">下一章 ›</div>' +
      '<div class="menu-action reading-action" id="mAuto">自动播放：' + (autoEnabled ? '开启' : '关闭') + '</div>' +
      '<div class="menu-action reading-action" id="mAutoSpd">自动速度：' + esc(autoSpeeds[autoSpeed]) + '</div>' +
      '<div class="menu-action reading-action" id="mTextSpd">显示速度：' + (textSpeed === 0 ? '即时' : '逐字') + '</div>' +
      '<div class="menu-action reading-action" id="mFont">字号：' + (fontSize === 28 ? '大' : '标准') + '</div>' +
      '<div class="menu-action reading-action" id="mResume">返回游戏</div>' +
      '<div class="menu-action reading-action muted" id="mTitle">返回标题</div></div>';
    app.querySelector('#mSave').onclick = () => openSlots('save', resumeMode || 'play', 'game');
    app.querySelector('#mLoad').onclick = () => openSlots('load', resumeMode || 'play', 'game');
    app.querySelector('#mNextCh').onclick = () => {
      try {
        const triggerStoryOp = session && session.node === 'b103:*start';
        skipChapter(graph, session);
        if (triggerStoryOp) { startOp('story'); return; }
        renderFrame();
      } catch (e) { fail(e.message); }
    };
    app.querySelector('#mAuto').onclick = () => { autoEnabled = !autoEnabled; clearAuto(); render(); };
    app.querySelector('#mAutoSpd').onclick = () => { autoSpeed = (autoSpeed + 1) % 3; persistSettings(); render(); };
    app.querySelector('#mTextSpd').onclick = () => { textSpeed = textSpeed === 0 ? 30 : 0; persistSettings(); render(); };
    app.querySelector('#mFont').onclick = () => { fontSize = fontSize === 24 ? 28 : 24; persistSettings(); render(); };
    app.querySelector('#mResume').onclick = () => { mode = resumeMode || 'play'; render(); armAuto(); };
    app.querySelector('#mTitle').onclick = toTitle;
    mountToastIfActive();
    return;
  }

  if (mode === 'slots') {
    const start = slotPage * 4;
    const end = Math.min(30, start + 4);
    let rowsHtml = '';
    for (let i = start; i < end; i++) {
      const saved = slotData[i];
      const nd = saved && saved.state && graph.nodes[saved.state.node];
      const meta = !saved ? '空栏位' : nd ? nd.title : '存档无法读取';
      const preview = saved && saved.state ? String(saved.state.preview || '章节开头').slice(0, 20) : '';
      rowsHtml +=
        '<div class="slot-card' + (saved ? ' occupied' : '') + '" data-i="' + i + '">' +
        '<div class="slot-title">存档 ' + ('0' + (i + 1)).slice(-2) + '</div>' +
        '<div class="slot-meta">' + esc(meta) + '</div>' +
        '<div class="slot-preview">' + esc(preview) + '</div></div>';
    }
    app.innerHTML =
      '<div class="full-panel">' +
      '<div class="panel-title">' + (slotRole === 'save' ? '选择保存栏位' : '选择读取栏位') + '</div>' +
      '<div class="panel-subtitle">30 个栏位 · 第 ' + (slotPage + 1) + ' / 8 页 · 长按删除</div>' +
      '<div class="slot-list">' + rowsHtml + '</div>' +
      '<div class="pager"><span class="pager-action" id="sPrev">‹ 上一页</span><span class="pager-action" id="sBack">返回</span><span class="pager-action" id="sNext">下一页 ›</span></div>' +
      '</div>';

    app.querySelector('#sPrev').onclick = () => { clearSlotHold(); if (slotPage > 0) { slotPage--; render(); } };
    app.querySelector('#sNext').onclick = () => { clearSlotHold(); if (slotPage < 7) { slotPage++; render(); } };
    app.querySelector('#sBack').onclick = () => { clearSlotHold(); mode = slotsReturn; render(); armAuto(); };

    app.querySelectorAll('.slot-card').forEach(el => {
      const idx = Number(el.dataset.i);
      const startHold = (x, y) => {
        clearSlotHold();
        slotLongPressed = false;
        slotTouch = { x, y };
        slotHoldTimer = setTimeout(() => {
          clearSlotHold();
          slotLongPressed = true;
          if (!slotData[idx]) return;
          pendingDeleteSlot = idx;
          mode = 'deleteSlot';
          render();
        }, 650);
      };
      const moveHold = (x, y) => {
        if (!slotTouch) return;
        if (Math.abs(x - slotTouch.x) > 10 || Math.abs(y - slotTouch.y) > 10) {
          slotLongPressed = true;
          clearSlotHold();
        }
      };
      el.addEventListener('contextmenu', e => e.preventDefault());
      el.addEventListener('touchstart', e => { const t = e.touches && e.touches[0]; if (t) startHold(t.clientX, t.clientY); }, { passive: true });
      el.addEventListener('touchmove', e => { const t = e.touches && e.touches[0]; if (t) moveHold(t.clientX, t.clientY); }, { passive: true });
      el.addEventListener('touchend', clearSlotHold);
      el.addEventListener('touchcancel', clearSlotHold);
      el.addEventListener('mousedown', e => { if (e.button === 0) startHold(e.clientX, e.clientY); });
      el.addEventListener('mousemove', e => { if (slotTouch) moveHold(e.clientX, e.clientY); });
      el.addEventListener('mouseup', clearSlotHold);
      el.addEventListener('mouseleave', clearSlotHold);
      el.onclick = () => {
        clearSlotHold();
        if (slotLongPressed) { slotLongPressed = false; return; }
        const saved = slotData[idx];
        if (slotRole === 'load') {
          if (!saved) { showToast('此栏位尚未保存'); return; }
          try {
            session = restore(graph, saved.state);
            if (session.progression !== 'chapter') session.progress = Object.assign({}, session.progress, progress);
            subOrigin = 'game';
            cachedFile = '';
            renderFrame();
          } catch (e) {
            showToast('此存档无法读取');
          }
          return;
        }
        pendingSlot = idx;
        pendingSave = { version: 1, state: checkpoint(session), savedAt: Date.now() };
        if (saved) {
          mode = 'overwrite';
          render();
          return;
        }
        commitSlot();
      };
    });
    mountToastIfActive();
    return;
  }

  if (mode === 'overwrite') {
    const saved = slotData[pendingSlot];
    const detail = saved && saved.state ? String(saved.state.preview || '已有进度').slice(0, 45) : '已有进度';
    app.innerHTML =
      '<div class="menu-overlay"><div class="menu-title">覆盖存档 ' + ('0' + (pendingSlot + 1)).slice(-2) + '？</div>' +
      '<div class="confirm-text">' + esc(detail) + '</div>' +
      '<div class="menu-action" id="owOk">确认覆盖</div>' +
      '<div class="menu-action muted" id="owNo">取消</div></div>';
    app.querySelector('#owOk').onclick = commitSlot;
    app.querySelector('#owNo').onclick = () => { mode = 'slots'; render(); };
    mountToastIfActive();
    return;
  }

  if (mode === 'deleteSlot') {
    app.innerHTML =
      '<div class="menu-overlay"><div class="menu-title">删除存档 ' + ('0' + (pendingDeleteSlot + 1)).slice(-2) + '？</div>' +
      '<div class="panel-subtitle">删除后无法恢复</div>' +
      '<div style="height:24px"></div>' +
      '<div class="menu-action" id="delOk">确认删除</div>' +
      '<div class="menu-action muted" id="delNo">取消</div></div>';
    app.querySelector('#delOk').onclick = () => {
      try {
        localStorage.removeItem(slotKey(pendingDeleteSlot + 1));
        slotData[pendingDeleteSlot] = null;
        pendingDeleteSlot = null;
        mode = 'slots';
        render();
        showToast('存档已删除');
      } catch (e) {
        showToast('删除失败，请重试');
      }
    };
    app.querySelector('#delNo').onclick = () => { pendingDeleteSlot = null; mode = 'slots'; render(); };
    mountToastIfActive();
    return;
  }

  if (mode === 'extra') {
    app.innerHTML =
      '<div class="menu-overlay"><div class="menu-title">EXTRA</div>' +
      '<div class="menu-action" id="eCg">CG 鉴赏</div>' +
      '<div class="menu-action" id="eOp">OP 动画</div>' +
      '<div class="menu-action" id="eCfg">系统设置</div>' +
      '<div class="menu-action muted" id="eBack">返回标题</div></div>';
    app.querySelector('#eCg').onclick = async () => {
      subOrigin = 'title';
      if (!gallery.length) gallery = await (await fetch('/common/gallery.txt')).json();
      galleryPage = 0;
      mode = 'gallery';
      render();
    };
    app.querySelector('#eOp').onclick = () => startOp('extra');
    app.querySelector('#eCfg').onclick = () => { subOrigin = 'title'; mode = 'config'; render(); };
    app.querySelector('#eBack').onclick = toTitle;
    mountToastIfActive();
    return;
  }

  if (mode === 'config') {
    app.innerHTML =
      '<div class="menu-overlay"><div class="menu-title">系统设置</div>' +
      '<div class="menu-action" id="cSound">标题与 OP 声音：' + (soundEnabled ? '开启' : '关闭') + '</div>' +
      '<div class="menu-action" id="cFont">字号：' + (fontSize === 28 ? '大' : '标准') + '</div>' +
      '<div class="menu-action" id="cSpeed">显示速度：' + (textSpeed === 0 ? '即时' : '逐字') + '</div>' +
      '<div class="menu-action" id="cAutoSpd">自动速度：' + esc(autoSpeeds[autoSpeed]) + '</div>' +
      '<div class="menu-action muted" id="cBack">返回</div></div>';
    app.querySelector('#cSound').onclick = () => { soundEnabled = !soundEnabled; persistSettings(); render(); };
    app.querySelector('#cFont').onclick = () => { fontSize = fontSize === 24 ? 28 : 24; persistSettings(); render(); };
    app.querySelector('#cSpeed').onclick = () => { textSpeed = textSpeed === 0 ? 30 : 0; persistSettings(); render(); };
    app.querySelector('#cAutoSpd').onclick = () => { autoSpeed = (autoSpeed + 1) % 3; persistSettings(); render(); };
    app.querySelector('#cBack').onclick = () => { subOrigin = 'title'; mode = 'extra'; render(); };
    mountToastIfActive();
    return;
  }

  if (mode === 'gallery') {
    const slice = gallery.slice(galleryPage * 4, galleryPage * 4 + 4);
    app.innerHTML =
      '<div class="full-panel"><div class="gallery-header"><span class="panel-title">CG 鉴赏</span></div>' +
      '<div class="panel-subtitle">' + gallery.length + ' 组 · 第 ' + (galleryPage + 1) + ' / ' + Math.max(1, Math.ceil(gallery.length / 4)) + ' 页</div>' +
      '<div class="gallery-grid">' + slice.map((g, i) => '<div class="gallery-card" data-i="' + (galleryPage * 4 + i) + '"><img src="' + esc(g.variants[0]) + '"/><span>' + esc(g.label) + ' (' + g.variants.length + '张)</span></div>').join('') + '</div>' +
      '<div class="pager"><span class="pager-action" id="gPrev">‹ 上一页</span><span class="pager-action" id="gBack">返回</span><span class="pager-action" id="gNext">下一页 ›</span></div></div>';
    app.querySelector('#gBack').onclick = () => { subOrigin = 'title'; mode = 'extra'; render(); };
    app.querySelector('#gPrev').onclick = () => { if (galleryPage > 0) { galleryPage--; render(); } };
    app.querySelector('#gNext').onclick = () => { if (galleryPage < Math.ceil(gallery.length / 4) - 1) { galleryPage++; render(); } };
    app.querySelectorAll('.gallery-card').forEach(el => {
      el.onclick = () => { cgIndex = Number(el.dataset.i); cgVariant = 0; mode = 'cg'; render(); };
    });
    mountToastIfActive();
    return;
  }

  if (mode === 'cg') {
    const g = gallery[cgIndex];
    app.innerHTML =
      '<div class="cg-panel"><img class="cg-image" id="cgImg" src="' + esc(g.variants[cgVariant]) + '"/>' +
      '<div class="cg-caption">' + esc(g.label) + ' · ' + (cgVariant + 1) + ' / ' + g.variants.length + ' · 点击切换</div>' +
      '<div class="cg-controls"><span class="pager-action" id="cPrev">‹ 上一组</span><span class="pager-action" id="cBack">返回列表</span><span class="pager-action" id="cNext">下一组 ›</span></div></div>';
    app.querySelector('#cgImg').onclick = () => { cgVariant = (cgVariant + 1) % g.variants.length; render(); };
    app.querySelector('#cBack').onclick = () => { galleryPage = Math.floor(cgIndex / 4); mode = 'gallery'; render(); };
    app.querySelector('#cPrev').onclick = () => { if (cgIndex > 0) { cgIndex--; cgVariant = 0; render(); } };
    app.querySelector('#cNext').onclick = () => { if (cgIndex < gallery.length - 1) { cgIndex++; cgVariant = 0; render(); } };
    mountToastIfActive();
    return;
  }

  if (mode === 'end') {
    app.innerHTML =
      '<div class="end-panel"><div class="game-title">' + esc(endingLabel) + '</div>' +
      '<div class="subtitle">可返回标题重新开始游戏</div>' +
      '<div class="action" id="endTitle">返回标题</div></div>';
    app.querySelector('#endTitle').onclick = toTitle;
    mountToastIfActive();
    return;
  }

  if (mode === 'op') {
    app.innerHTML = '<div class="opening-screen" id="opTap"><img id="opImg" class="opening-frame" src="' + esc(opFrameSrc) + '"/></div>';
    app.querySelector('#opTap').onclick = () => finishOp();
    return;
  }

  app.innerHTML =
    '<div class="menu-overlay"><div class="menu-title">暂时无法继续</div>' +
    '<div class="error-text">' + esc(errorText) + '</div>' +
    '<div class="menu-action" id="errTitle">返回标题</div></div>';
  app.querySelector('#errTitle').onclick = toTitle;
}

function commitSlot() {
  try {
    localStorage.setItem(slotKey(pendingSlot + 1), JSON.stringify(pendingSave));
    slotData[pendingSlot] = pendingSave;
    const savedNum = ('0' + (pendingSlot + 1)).slice(-2);
    pendingSlot = null;
    pendingSave = null;
    mode = slotsReturn;
    render();
    showToast('已保存到存档 ' + savedNum);
    armAuto();
  } catch (e) {
    showToast('保存失败，请重试');
  }
}

function attachDialogueDrag(sc) {
  if (!sc) return;
  let down = false;
  let startY = 0;
  let startTop = 0;
  let moved = false;
  sc.addEventListener('pointerdown', (e) => {
    down = true;
    moved = false;
    touchReading = true;
    clearAuto();
    startY = e.clientY;
    startTop = sc.scrollTop;
    sc.classList.add('dragging');
    try { sc.setPointerCapture(e.pointerId); } catch (_) {}
  });
  sc.addEventListener('pointermove', (e) => {
    if (!down) return;
    const dy = e.clientY - startY;
    if (Math.abs(dy) > 6) moved = true;
    if (moved) sc.scrollTop = startTop - dy;
  });
  const endDrag = (isCancel) => {
    if (!down) return;
    down = false;
    touchReading = false;
    sc.classList.remove('dragging');
    if (!isCancel && !moved) {
      doAdvance();
    } else {
      armAuto();
    }
  };
  sc.addEventListener('pointerup', () => endDrag(false));
  sc.addEventListener('pointercancel', () => endDrag(true));
  sc.addEventListener('scroll', () => { if (mode === 'play' && !touchReading) armAuto(); });
}

document.getElementById('btnToggleTrue').onclick = () => {
  if (!progress.b501 || !progress.b601) progress = { b501: true, b601: true };
  else if (!progress.allClear) progress = { b501: true, b601: true, allClear: true };
  else progress = {};
  session = create(graph, progress);
  session.progression = 'story';
  persistProgress();
  updateDebugButtons();
  const label = progress.allClear ? '全通（含亚托莉 + TRUE END）' : progress.b501 ? 'TRUE END 已解锁（无亚托莉）' : '初始状态（无亚托莉）';
  stopAuto();
  clearTyping();
  clearSlotHold();
  if (opClock) { opClock.stop(); opClock = null; }
  loadSeq++;
  subOrigin = 'title';
  cachedFile = '';
  frames = [];
  currentFrame = null;
  mode = 'title';
  render();
  showToast('已切换：' + label);
};
document.getElementById('btnJumpB103').onclick = async () => {
  stopAuto();
  clearTyping();
  clearSlotHold();
  if (opClock) { opClock.stop(); opClock = null; }
  const b103 = graph.nodes['b103:*start'];
  if (!b103) { showToast('未找到 b103 节点'); return; }
  session = create(graph, progress);
  session.progression = 'story';
  session.node = 'b103:*start';
  session.index = b103.count - 1;
  subOrigin = 'game';
  cachedFile = '';
  frames = [];
  currentFrame = null;
  await renderFrame();
  showToast('已跳至 b103 结尾，点击画面/下一句触发 OP');
};
document.getElementById('btnUnmute').onclick = () => {
  const st = resolveScreenState(mode, subOrigin);
  if (st === SCREEN_STATE.GAME) {
    showToast('阅读中按规则静音（返回标题可播标题曲）');
    return;
  }
  if (!soundEnabled) {
    soundEnabled = true;
    persistSettings();
    if (mode === 'config') render();
    else syncAudio();
  }
  const wantedSrc = st === SCREEN_STATE.OP ? '/common/opening-bgm.opus' : '/common/title-bgm.opus';
  const wantedTrack = st === SCREEN_STATE.OP ? 'op' : 'title';
  if (curTrack !== wantedTrack || !bgm.src) {
    bgm.src = wantedSrc;
    bgm.loop = st !== SCREEN_STATE.OP;
    curTrack = wantedTrack;
  }
  bgm.play().then(() => {
    showToast('音频已激活播放');
  }).catch((e) => {
    showToast('音频播放失败：' + (e && e.message ? e.message : '未知错误'));
  });
};
updateDebugButtons();
render();
</script>
</body>
</html>`;

function startServer(port) {
  const server = http.createServer((req, res) => {
    const reqPath = decodeURIComponent((req.url || '/').split('?')[0]);
    if (reqPath === '/' || reqPath === '/index.html') {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' });
      res.end(HTML);
      return;
    }
    const target = path.resolve(SRC, reqPath.replace(/^\/+/, ''));
    if (!target.startsWith(SRC + path.sep) || !fs.existsSync(target) || fs.statSync(target).isDirectory()) {
      res.writeHead(404);
      res.end('Not found');
      return;
    }
    const ext = path.extname(target).toLowerCase();
    const stat = fs.statSync(target);
    const total = stat.size;
    const isImmutableMedia = reqPath.startsWith('/common/images/') || reqPath.startsWith('/common/opening/');
    const headers = {
      'Content-Type': MIME[ext] || 'application/octet-stream',
      'Cache-Control': isImmutableMedia ? 'public, max-age=86400, immutable' : 'no-store',
      'Accept-Ranges': 'bytes',
    };
    const range = req.headers.range;
    if (range) {
      const m = /^bytes=(\d*)-(\d*)$/.exec(range);
      if (m) {
        let start = m[1] === '' ? 0 : Number(m[1]);
        let end = m[2] === '' ? total - 1 : Number(m[2]);
        if (m[1] === '' && m[2] !== '') {
          start = Math.max(0, total - Number(m[2]));
          end = total - 1;
        }
        if (start >= total || end >= total || start > end) {
          res.writeHead(416, { 'Content-Range': 'bytes */' + total });
          res.end();
          return;
        }
        headers['Content-Range'] = 'bytes ' + start + '-' + end + '/' + total;
        headers['Content-Length'] = end - start + 1;
        res.writeHead(206, headers);
        fs.createReadStream(target, { start, end }).pipe(res);
        return;
      }
    }
    headers['Content-Length'] = total;
    res.writeHead(200, headers);
    fs.createReadStream(target).pipe(res);
  });
  server.on('error', (err) => {
    if (err.code === 'EADDRINUSE') startServer(port + 1);
    else throw err;
  });
  server.listen(port, '127.0.0.1', () => {
    console.log('ATRI_PREVIEW_URL=http://127.0.0.1:' + port + '/');
  });
}

startServer(START_PORT);
