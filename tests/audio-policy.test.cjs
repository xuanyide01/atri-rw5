'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');

function loadModule(relPath) {
  const code = fs.readFileSync(path.join(ROOT, relPath), 'utf8').replace(/export /g, '');
  const mod = { exports: {} };
  const sandbox = {
    module: mod,
    exports: mod.exports,
    setTimeout,
    clearTimeout,
    console: { log() {}, error() {} },
  };
  const wrapped = code + '\nmodule.exports = { SCREEN_STATE, TRACKS, resolveScreenState, makeTitleMusic };';
  vm.runInNewContext(wrapped, sandbox);
  return mod.exports;
}

function makeFakeAudio() {
  const events = [];
  const audio = {
    autoplay: false,
    loop: false,
    src: '',
    currentTime: 0,
    playing: false,
    play() {
      this.playing = true;
      events.push({ op: 'play', src: this.src });
      if (this.onplay) this.onplay();
    },
    stop() {
      this.playing = false;
      events.push({ op: 'stop', src: this.src });
      if (this.onstop) this.onstop();
    },
    events,
  };
  return audio;
}

test('resolveScreenState maps TITLE, TITLE_SUB, OP, and GAME accurately', () => {
  const { SCREEN_STATE, resolveScreenState } = loadModule('src/common/title-music.js');
  assert.equal(resolveScreenState('title', 'title'), SCREEN_STATE.TITLE);
  assert.equal(resolveScreenState('extra', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('config', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('gallery', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('cg', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('slots', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('deleteSlot', 'title'), SCREEN_STATE.TITLE_SUB);
  assert.equal(resolveScreenState('slots', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('deleteSlot', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('overwrite', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('play', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('choice', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('menu', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('end', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('error', 'game'), SCREEN_STATE.GAME);
  assert.equal(resolveScreenState('op', 'title'), SCREEN_STATE.OP);
});

test('makeTitleMusic plays only in TITLE/TITLE_SUB and guarantees empty BGM in GAME', () => {
  const { SCREEN_STATE, makeTitleMusic } = loadModule('src/common/title-music.js');
  const audio = makeFakeAudio();
  const music = makeTitleMusic(audio);

  music.setScreenState(SCREEN_STATE.TITLE, true);
  assert.equal(music.getScreenState(), SCREEN_STATE.TITLE);
  assert.equal(music.getCurrentTrack(), 'title');
  assert.equal(audio.src, '/common/title-bgm.opus');
  assert.equal(audio.playing, true);

  music.setScreenState(SCREEN_STATE.TITLE_SUB, true);
  assert.equal(music.getCurrentTrack(), 'title');
  assert.equal(audio.playing, true);

  music.setScreenState(SCREEN_STATE.GAME, true);
  assert.equal(music.getScreenState(), SCREEN_STATE.GAME);
  assert.equal(music.getCurrentTrack(), '');
  assert.equal(audio.playing, false);

  music.playOpening(0);
  assert.equal(music.getScreenState(), SCREEN_STATE.OP);
  assert.equal(music.getCurrentTrack(), 'opening');
  assert.equal(audio.src, '/common/opening-bgm.opus');

  music.setScreenState(SCREEN_STATE.GAME, true);
  assert.equal(music.getCurrentTrack(), '');
  assert.equal(audio.playing, false);

  music.destroy();
});

test('actual page controller keeps BGM empty in GAME (play/menu/save/load) and plays on title/gallery', () => {
  const engine = require('../runtime/story-engine.cjs');
  const graph = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/common/graph.js'), 'utf8').replace(/^export const graph=/, '').trim().replace(/;$/, ''));
  const pageSrc = fs.readFileSync(path.join(ROOT, 'tools/ui-script.txt'), 'utf8').replace(/<\/?script>/g, '').replace(/^import .*;\r?\n/gm, '').replace('export default', 'globalThis.page =');
  const autoSrc = fs.readFileSync(path.join(ROOT, 'src/common/auto-reader.js'), 'utf8').replace(/export /g, '');
  const musicSrc = fs.readFileSync(path.join(ROOT, 'src/common/title-music.js'), 'utf8').replace(/export /g, '');
  const openingSrc = fs.readFileSync(path.join(ROOT, 'src/common/opening.js'), 'utf8').replace(/export /g, '');

  const audio = makeFakeAudio();
  const saved = new Map();
  const scheduled = new Map();
  let tid = 0;
  const mockSetTimeout = (fn) => { const k = ++tid; scheduled.set(k, fn); return k; };
  const mockClearTimeout = (k) => { scheduled.delete(k); };
  const storage = {
    get(args) { args.success(saved.get(args.key) || args.default || ''); if (args.complete) args.complete(); },
    set(args) { saved.set(args.key, args.value); if (args.success) args.success(); if (args.complete) args.complete(); },
  };
  const file = {
    readText(args) {
      args.success({ text: fs.readFileSync(path.join(ROOT, 'src', args.uri), 'utf8') });
    },
  };
  const sandbox = {
    ...engine,
    startTrue: undefined,
    enterTrue: engine.startTrue,
    graph,
    storage,
    file,
    audio,
    prompt: { showToast() {} },
    console: { log() {}, error() {} },
    setTimeout: mockSetTimeout,
    clearTimeout: mockClearTimeout,
  };
  vm.runInNewContext([autoSrc, musicSrc, openingSrc, pageSrc].join('\n'), sandbox);
  const ui = Object.assign({}, JSON.parse(JSON.stringify(sandbox.page.private)));
  for (const [k, v] of Object.entries(sandbox.page)) {
    if (typeof v === 'function') ui[k] = v.bind(ui);
  }
  ui.$element = () => ({ scrollTo() {} });
  ui.$app = { exit() { ui.onDestroy(); } };

  try {
    ui.onInit();
    assert.equal(ui.mode, 'title');
    assert.equal(ui._music.getCurrentTrack(), 'title');

    ui.continueGame();
    assert.equal(ui.mode, 'slots');
    assert.equal(ui._music.getCurrentTrack(), 'title');
    ui.closeSlots();

    ui.openExtra();
    assert.equal(ui.mode, 'extra');
    assert.equal(ui._music.getCurrentTrack(), 'title');

    ui.openConfig();
    assert.equal(ui.mode, 'config');
    assert.equal(ui._music.getCurrentTrack(), 'title');
    assert.equal(ui.soundEnabled, true);

    ui.toggleSound();
    assert.equal(ui.soundEnabled, false);
    assert.equal(ui._music.getCurrentTrack(), '');
    assert.equal(audio.playing, false);
    assert.equal(JSON.parse(saved.get('atri_rw5_settings_v1')).soundEnabled, false);

    ui.openExtra();
    ui.playExtraOpening();
    assert.equal(ui.mode, 'op');
    assert.equal(ui._music.getCurrentTrack(), '');
    assert.equal(audio.playing, false);
    ui.finishOpening();
    assert.equal(ui.mode, 'extra');
    assert.equal(ui._music.getCurrentTrack(), '');

    ui.openConfig();
    ui.toggleSound();
    assert.equal(ui.soundEnabled, true);
    assert.equal(JSON.parse(saved.get('atri_rw5_settings_v1')).soundEnabled, true);
    const pending = [...scheduled.entries()];
    scheduled.clear();
    for (const [, fn] of pending) fn();
    assert.equal(ui._music.getCurrentTrack(), 'title');
    assert.equal(audio.playing, true);

    ui.openGallery();
    assert.equal(ui.mode, 'gallery');
    assert.equal(ui._music.getCurrentTrack(), 'title');

    ui.startNew();
    assert.equal(ui.mode, 'play');
    assert.equal(ui._music.getCurrentTrack(), '');
    assert.equal(audio.playing, false);

    ui.showMenu();
    assert.equal(ui.mode, 'menu');
    assert.equal(ui._music.getCurrentTrack(), '');
    assert.equal(audio.playing, false);

    ui.saveGame();
    assert.equal(ui.mode, 'slots');
    assert.equal(ui._music.getCurrentTrack(), '');
    assert.equal(audio.playing, false);

    ui.toTitle();
    assert.equal(ui.mode, 'title');
    assert.equal(ui._music.getCurrentTrack(), 'title');
    assert.equal(audio.playing, true);
  } finally {
    ui.onDestroy();
  }
  assert.equal(ui._music.getCurrentTrack(), '');
  assert.equal(audio.playing, false);
});
