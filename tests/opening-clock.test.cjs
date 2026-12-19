'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');

function loadOpening() {
  const code = fs.readFileSync(path.join(ROOT, 'src/common/opening.js'), 'utf8').replace(/export /g, '');
  const mod = { exports: {} };
  vm.runInNewContext(
    code + '\nmodule.exports = { OPENING_DURATION, OPENING_FRAMES, OPENING_FPS, OPENING_CUES, framePath, cueIndexAt, makeOpeningClock };',
    { module: mod }
  );
  return mod.exports;
}

test('opening.js cues are monotonic and every keyframe JPEG exists on disk', () => {
  const op = loadOpening();
  assert.equal(op.OPENING_FPS, 5);
  assert.ok(op.OPENING_FRAMES > 400);
  assert.equal(op.OPENING_CUES.length, op.OPENING_FRAMES);

  for (let i = 0; i < op.OPENING_CUES.length; i++) {
    const [ms, kf] = op.OPENING_CUES[i];
    if (i > 0) assert.ok(ms > op.OPENING_CUES[i - 1][0]);
    assert.equal(kf, i);
    const p = path.join(ROOT, 'src', op.framePath(kf));
    assert.ok(fs.existsSync(p), `Missing OP frame: ${p}`);
  }
  assert.equal(op.cueIndexAt(0), 0);
  assert.equal(op.cueIndexAt(op.OPENING_DURATION), op.OPENING_FRAMES - 1);
});

test('makeOpeningClock drives cue-synced frame progression and finishes cleanly', () => {
  const op = loadOpening();
  let nowMs = 0;
  let id = 0;
  const timers = new Map();
  const drawn = [];
  let finished = 0;

  const clock = op.makeOpeningClock(
    (fn, delay) => { const k = ++id; timers.set(k, { fn, at: nowMs + delay }); return k; },
    (k) => timers.delete(k),
    () => nowMs,
    (src, _x, _y, kf) => drawn.push({ src, kf, at: nowMs }),
    () => { finished++; }
  );

  clock.reset();
  assert.equal(drawn.length, 1);
  assert.equal(drawn[0].kf, 0);

  clock.resume();
  while (timers.size > 0 && nowMs <= op.OPENING_DURATION + 1000) {
    const next = [...timers.entries()].sort((a, b) => a[1].at - b[1].at)[0];
    timers.delete(next[0]);
    nowMs = next[1].at;
    next[1].fn();
  }
  assert.equal(finished, 1);
  assert.equal(drawn.length, op.OPENING_FRAMES);
  clock.stop();
});

test('story triggers OP at b103:*start end or skip, never on b999 skip; EXTRA OP returns to extra', () => {
  const engine = require('../runtime/story-engine.cjs');
  const graph = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/common/graph.js'), 'utf8').replace(/^export const graph=/, '').trim().replace(/;$/, ''));
  const pageSrc = fs.readFileSync(path.join(ROOT, 'tools/ui-script.txt'), 'utf8').replace(/<\/?script>/g, '').replace(/^import .*;\r?\n/gm, '').replace('export default', 'globalThis.page =');
  const autoSrc = fs.readFileSync(path.join(ROOT, 'src/common/auto-reader.js'), 'utf8').replace(/export /g, '');
  const musicSrc = fs.readFileSync(path.join(ROOT, 'src/common/title-music.js'), 'utf8').replace(/export /g, '');
  const openingSrc = fs.readFileSync(path.join(ROOT, 'src/common/opening.js'), 'utf8').replace(/export /g, '');

  const scheduled = new Map();
  let tid = 0;
  const mockSetTimeout = (fn) => { const k = ++tid; scheduled.set(k, fn); return k; };
  const mockClearTimeout = (k) => { scheduled.delete(k); };
  const audio = { autoplay: false, loop: false, src: '', currentTime: 0, play() {}, stop() {} };
  const sandbox = {
    ...engine, startTrue: undefined, enterTrue: engine.startTrue, graph, audio,
    storage: { get(a) { a.success(a.default || ''); }, set(a) { if (a.success) a.success(); } },
    file: { readText(a) { a.success({ text: fs.readFileSync(path.join(ROOT, 'src', a.uri), 'utf8') }); } },
    prompt: { showToast() {} }, console: { log() {}, error() {} }, setTimeout: mockSetTimeout, clearTimeout: mockClearTimeout,
  };
  vm.runInNewContext([autoSrc, musicSrc, openingSrc, pageSrc].join('\n'), sandbox);
  const ui = Object.assign({}, JSON.parse(JSON.stringify(sandbox.page.private)));
  for (const [k, v] of Object.entries(sandbox.page)) if (typeof v === 'function') ui[k] = v.bind(ui);
  ui.$element = () => ({ scrollTo() {} });
  ui.$app = { exit() { ui.onDestroy(); } };

  try {
    ui.onInit();
    ui.startNew();
    assert.equal(ui.mode, 'play');
    assert.equal(ui.session.node, 'b999:*start');

    // (c) Skipping b999:*start does NOT trigger OP
    ui.showMenu();
    ui.goNextChapter();
    assert.equal(ui.mode, 'play');
    assert.notEqual(ui.session.node, 'b999:*start');
    assert.equal(ui._music.getCurrentTrack(), '');

    // (a) Place at final line of b103:*start and advance -> OP plays
    const b103 = graph.nodes['b103:*start'];
    ui.session.node = 'b103:*start';
    ui.session.index = b103.count - 1;
    ui.renderFrame();
    assert.equal(ui.mode, 'play');
    ui.advance();
    assert.equal(ui.mode, 'op');
    assert.equal(ui._music.getCurrentTrack(), 'opening');

    // Skip/finish OP resumes directly into b111:*start with BGM silent
    ui.finishOpening();
    assert.equal(ui.mode, 'play');
    assert.equal(ui.session.node, 'b111:*start');
    assert.equal(ui._music.getCurrentTrack(), '');

    // (b) goNextChapter inside b103:*start stops at OP instead of jumping past it
    ui.session.node = 'b103:*start';
    ui.session.index = 0;
    ui.renderFrame();
    ui.showMenu();
    ui.goNextChapter();
    assert.equal(ui.mode, 'op');
    assert.equal(ui._music.getCurrentTrack(), 'opening');
    ui.finishOpening();
    assert.equal(ui.mode, 'play');
    assert.equal(ui.session.node, 'b111:*start');
    assert.equal(ui._music.getCurrentTrack(), '');

    // (d) playExtraOpening returns to EXTRA submenu on finishOpening; flush SWITCH_GAP_MS timer
    ui.toTitle();
    ui.openExtra();
    assert.equal(ui.mode, 'extra');
    ui.playExtraOpening();
    assert.equal(ui.mode, 'op');
    assert.equal(ui._music.getCurrentTrack(), 'opening');
    ui.finishOpening();
    assert.equal(ui.mode, 'extra');
    assert.equal(ui._music.getScreenState(), 'TITLE_SUB');
    const pending = [...scheduled.entries()];
    scheduled.clear();
    for (const [, fn] of pending) fn();
    assert.equal(ui._music.getCurrentTrack(), 'title');
  } finally {
    ui.onDestroy();
  }
});
