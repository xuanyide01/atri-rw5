'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const engine = require('../runtime/story-engine.cjs');

test('83 nodes and 12,172 passages match converted/story verbatim when present', () => {
  const graph = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/common/graph.js'), 'utf8').replace(/^export const graph=/, '').trim().replace(/;$/, ''));
  assert.equal(Object.keys(graph.nodes).length, 83);
  let passages = 0;
  for (const [nodeId, node] of Object.entries(graph.nodes)) {
    let seen = 0;
    for (const chunk of node.chunks) {
      const pubFrames = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/common/story', chunk.file), 'utf8'));
      const refPath = path.join(ROOT, 'converted/story', chunk.file.replace(/\.txt$/, '.json'));
      if (fs.existsSync(refPath)) {
        const refFrames = JSON.parse(fs.readFileSync(refPath, 'utf8'));
        assert.equal(pubFrames.length, refFrames.length, nodeId);
        for (let i = 0; i < pubFrames.length; i++) {
          assert.equal(pubFrames[i].text, refFrames[i].text);
          assert.equal(pubFrames[i].speaker, refFrames[i].speaker);
        }
      } else {
        assert.equal(pubFrames.length, chunk.count, nodeId);
      }
      seen += pubFrames.length;
      passages += pubFrames.length;
    }
    assert.equal(seen, node.count, nodeId);
  }
  assert.equal(passages, 12172);
});

test('0.1.7 unlocked third choice and 0.1.9 save format:1 compatibility preserved', () => {
  const graph = JSON.parse(fs.readFileSync(path.join(ROOT, 'converted/graph.json'), 'utf8'));
  assert.equal(graph.format, 1);
  const shoeChoices = graph.nodes['b402:*dummyselect1'].choices;
  assert.equal(shoeChoices.length, 2);
  assert.ok(shoeChoices.every((c) => !c.disabled && c.to));

  // Restore a 0.1.9 format save fixture (format: 1 inside state)
  const oldSave = {
    version: 1,
    state: {
      format: 1,
      node: 'b102:*start',
      index: 12,
      flag: 1,
      progress: { b501: true },
      progression: 'story',
    },
  };
  const restored = engine.restore(graph, oldSave.state);
  assert.equal(restored.node, 'b102:*start');
  assert.equal(restored.index, 12);
  assert.equal(restored.flag, 1);
  assert.equal(engine.locate(graph, restored).chapter, 'b102');
});

test('full 7-character portraits restored, 0 waku baked frames, 31 CG groups / 71 variants, 10 CN item maps', () => {
  const assetRep = JSON.parse(fs.readFileSync(path.join(ROOT, 'reports/hd-assets-report.json'), 'utf8'));
  const expectedChars = ['アトリ.stand', 'キャサリン.stand', 'ヤスダ.stand', '凜々花.stand', '夏生.stand', '水菜萌.stand', '竜司.stand'];
  for (const ch of expectedChars) {
    assert.ok(assetRep.portraitPerCharacterFiles[ch] > 0, `Missing character: ${ch}`);
  }
  assert.equal(assetRep.portraitCombinations, 773);
  assert.equal(assetRep.galleryGroups, 31);
  assert.equal(assetRep.galleryVariants, 71);
  assert.equal(Object.keys(assetRep.cnMappedImages).length, 10);
  assert.ok(assetRep.omittedPresentationReferences.includes('waku'));
  assert.ok(fs.existsSync(path.join(ROOT, 'src/common/title_bg.jpg')));
  assert.ok(fs.existsSync(path.join(ROOT, 'src/common/title_bg_clear.jpg')));
});

test('title_bg.jpg and title_bg_clear.jpg have zero-pixel shift on static background', () => {
  const { execFileSync } = require('node:child_process');
  const script = [
    'import json, numpy as np',
    'from PIL import Image',
    `a = np.asarray(Image.open(${JSON.stringify(path.join(ROOT, 'src/common/title_bg.jpg'))}).convert("RGB"), dtype=np.float32)`,
    `b = np.asarray(Image.open(${JSON.stringify(path.join(ROOT, 'src/common/title_bg_clear.jpg'))}).convert("RGB"), dtype=np.float32)`,
    'mae0 = float(np.mean(np.abs(a[100:240, 20:180] - b[100:240, 20:180])))',
    'mae10 = float(np.mean(np.abs(a[100:240, 20:180] - b[100:240, 30:190])))',
    'print(json.dumps({"mae0": mae0, "mae10": mae10}))',
  ].join('\n');
  const out = JSON.parse(execFileSync('python', ['-c', script], { encoding: 'utf8' }).trim());
  assert.ok(out.mae0 < 4.5, `Expected zero-shift MAE < 4.5, got ${out.mae0}`);
  assert.ok(out.mae0 < out.mae10, `Expected zero-shift MAE (${out.mae0}) < 10px-shifted MAE (${out.mae10})`);
});

test('dialogue_bg.jpg is 432x271, stage .art is 243px without black bars, and Kinsoku wrapping holds', () => {
  const { execFileSync } = require('node:child_process');
  const vm = require('node:vm');
  const size = JSON.parse(
    execFileSync(
      'python',
      ['-c', `import json; from PIL import Image; print(json.dumps(list(Image.open(${JSON.stringify(path.join(ROOT, 'src/common/dialogue_bg.jpg'))}).size)))`],
      { encoding: 'utf8' }
    ).trim()
  );
  assert.deepEqual(size, [432, 271]);

  const ux = fs.readFileSync(path.join(ROOT, 'src/pages/index/index.ux'), 'utf8');
  assert.match(ux, /\.art\{[^}]*height:243px;[^}]*overflow:hidden;/);
  assert.match(ux, /\.dialogue-backdrop\{[^}]*top:243px;[^}]*height:271px;/);
  assert.match(ux, /\.dialogue-panel\{[^}]*top:243px;[^}]*height:271px;/);

  const scriptSrc = fs.readFileSync(path.join(ROOT, 'tools/ui-script.txt'), 'utf8')
    .replace(/<\/?script>/g, '')
    .replace(/^import .*;\r?\n/gm, '')
    .replace('export default', 'globalThis.page =');
  const sandbox = {};
  vm.runInNewContext(scriptSrc + '\nglobalThis.wrapDialogueLayout = wrapDialogueLayout;', sandbox);

  const sample1 = '它们是名为燕雀的鸟哦，名字就是Atri。这就是我起的名字。';
  const rows1 = sandbox.wrapDialogueLayout(sample1, 24).map((r) => r.text);
  assert.ok(rows1.length >= 2);
  for (let i = 1; i < rows1.length; i++) {
    assert.ok(!/^[。，、！？：；」』”）’…—·～.,!?:;)]/.test(rows1[i]), `Forbidden line-start punctuation in: ${JSON.stringify(rows1)}`);
  }
  assert.ok(rows1.some((line) => line.includes('Atri')), `Expected unbroken word 'Atri' in: ${JSON.stringify(rows1)}`);

  const sample2 = '一二三四五六七八九十十一十"测试。"';
  const rows2 = sandbox.wrapDialogueLayout(sample2, 24).map((r) => r.text);
  for (let i = 1; i < rows2.length; i++) {
    assert.ok(!/^"/.test(rows2[i]) || rows2[i].startsWith('"测试'), `Closing quote should not start a line: ${JSON.stringify(rows2)}`);
  }
});

test('0.2.1 UI removes chapter label and OP skip hint, splits EXTRA into CG and OP submenus', () => {
  const ux = fs.readFileSync(path.join(ROOT, 'src/pages/index/index.ux'), 'utf8');
  assert.ok(!ux.includes('{{chapterLabel}}'), 'chapterLabel should be removed from dialogue speaker row');
  assert.ok(!ux.includes('点击跳过 OP'), 'OP skip hint text should be removed');
  assert.ok(ux.includes("mode === 'extra'"), 'EXTRA submenu should exist');
  assert.ok(ux.includes('onclick="openExtra"'), 'Title EXTRA button should open EXTRA submenu');
  assert.ok(ux.includes('onclick="openGallery"') && ux.includes('onclick="playExtraOpening"'), 'EXTRA should contain CG and OP entries');
  assert.ok(ux.includes("mode === 'config'"), 'System settings submenu should exist');
  assert.ok(ux.includes('onclick="openConfig"') && ux.includes('onclick="toggleSound"'), 'EXTRA should link to system settings with sound toggle');
  assert.ok(ux.includes('系统设置'), 'System settings label should exist');
  assert.ok(!ux.includes('class="op-pill"'), 'OP pill should be moved out of CG gallery header');
});

test('portrait switching uses double-buffering in QuickApp and persistent stage + immutable caching in preview', () => {
  const vm = require('node:vm');
  const engine = require('../runtime/story-engine.cjs');
  const graph = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/common/graph.js'), 'utf8').replace(/^export const graph=/, '').trim().replace(/;$/, ''));
  const ux = fs.readFileSync(path.join(ROOT, 'src/pages/index/index.ux'), 'utf8');
  assert.ok(ux.includes('prevBodySrc') && ux.includes('oncomplete="portraitLoaded0"'), 'QuickApp template must include double-buffered portrait layers');

  const pageSrc = fs.readFileSync(path.join(ROOT, 'tools/ui-script.txt'), 'utf8').replace(/<\/?script>/g, '').replace(/^import .*;\r?\n/gm, '').replace('export default', 'globalThis.page =');
  const autoSrc = fs.readFileSync(path.join(ROOT, 'src/common/auto-reader.js'), 'utf8').replace(/export /g, '');
  const musicSrc = fs.readFileSync(path.join(ROOT, 'src/common/title-music.js'), 'utf8').replace(/export /g, '');
  const openingSrc = fs.readFileSync(path.join(ROOT, 'src/common/opening.js'), 'utf8').replace(/export /g, '');
  const sandbox = {
    ...engine, startTrue: undefined, enterTrue: engine.startTrue, graph,
    audio: { autoplay: false, loop: false, src: '', currentTime: 0, play() {}, stop() {} },
    storage: { get(a) { a.success(a.default || ''); }, set(a) { if (a.success) a.success(); } },
    file: { readText(a) { a.success({ text: '[]' }); } },
    prompt: { showToast() {} }, console: { log() {}, error() {} },
    setTimeout: () => 1, clearTimeout: () => {},
  };
  vm.runInNewContext([autoSrc, musicSrc, openingSrc, pageSrc].join('\n'), sandbox);
  const ui = Object.assign({}, JSON.parse(JSON.stringify(sandbox.page.private)));
  for (const [k, v] of Object.entries(sandbox.page)) if (typeof v === 'function') ui[k] = v.bind(ui);
  ui.$element = () => ({ scrollTo() {} });
  ui.$app = { exit() {} };
  ui.onInit();
  ui.mode = 'play';

  // 1. Initial portrait A
  ui.showFrame({ speaker: '亚托莉', text: '一', art: { background: '/common/images/bg.jpg', sprites: [{ src: '/common/images/a.png', width: 182, height: 310, left: 125, top: 0, opacity: 1 }] } });
  assert.equal(ui.bodySrc, '/common/images/a.png');
  assert.equal(ui.prevBodySrc, '');

  // 2. Identical src skips back-buffer and preserves bodySrc
  ui.showFrame({ speaker: '亚托莉', text: '二', art: { background: '/common/images/bg.jpg', sprites: [{ src: '/common/images/a.png', width: 182, height: 310, left: 125, top: 0, opacity: 1 }] } });
  assert.equal(ui.prevBodySrc, '');

  // 3. Same-box expression change keeps A in prevBodySrc until portraitLoaded0() fires
  ui.showFrame({ speaker: '亚托莉', text: '三', art: { background: '/common/images/bg.jpg', sprites: [{ src: '/common/images/b.png', width: 182, height: 310, left: 125, top: 0, opacity: 1 }] } });
  assert.equal(ui.bodySrc, '/common/images/b.png');
  assert.equal(ui.prevBodySrc, '/common/images/a.png');
  ui.portraitLoaded0();
  assert.equal(ui.prevBodySrc, '');

  // 4. Wide <-> narrow pose change clears back-buffer (no ghosting)
  ui.showFrame({ speaker: '亚托莉', text: '四', art: { background: '/common/images/bg.jpg', sprites: [{ src: '/common/images/wide.png', width: 355, height: 310, left: 38, top: 0, opacity: 1 }] } });
  assert.equal(ui.bodySrc, '/common/images/wide.png');
  assert.equal(ui.prevBodySrc, '');

  // 5. Removing sprite clears back-buffer
  ui.showFrame({ speaker: '亚托莉', text: '五', art: { background: '/common/images/bg.jpg', sprites: [] } });
  assert.equal(ui.bodySrc, '');
  assert.equal(ui.prevBodySrc, '');
  ui.onDestroy();

  const preview = fs.readFileSync(path.join(ROOT, 'tools/preview-server.cjs'), 'utf8');
  assert.ok(preview.includes('playStage') && preview.includes('updateSpriteSlot') && preview.includes('preloadUpcoming'), 'Preview server must use persistent stage + decode-before-swap + preload');
  assert.ok(preview.includes('public, max-age=86400, immutable'), 'Preview server must cache content-hashed images immutably');
});

test('typewriter mode updates dialogueLines tid id per character and keeps completed rows stable', () => {
  const vm = require('node:vm');
  const engine = require('../runtime/story-engine.cjs');
  const graph = JSON.parse(fs.readFileSync(path.join(ROOT, 'src/common/graph.js'), 'utf8').replace(/^export const graph=/, '').trim().replace(/;$/, ''));
  const pageSrc = fs.readFileSync(path.join(ROOT, 'tools/ui-script.txt'), 'utf8').replace(/<\/?script>/g, '').replace(/^import .*;\r?\n/gm, '').replace('export default', 'globalThis.page =');
  const autoSrc = fs.readFileSync(path.join(ROOT, 'src/common/auto-reader.js'), 'utf8').replace(/export /g, '');
  const musicSrc = fs.readFileSync(path.join(ROOT, 'src/common/title-music.js'), 'utf8').replace(/export /g, '');
  const openingSrc = fs.readFileSync(path.join(ROOT, 'src/common/opening.js'), 'utf8').replace(/export /g, '');
  const timers = new Map();
  let tid = 0;
  const sandbox = {
    ...engine, startTrue: undefined, enterTrue: engine.startTrue, graph,
    audio: { autoplay: false, loop: false, src: '', currentTime: 0, play() {}, stop() {} },
    storage: { get(a) { a.success(a.default || ''); }, set(a) { if (a.success) a.success(); } },
    file: { readText(a) { a.success({ text: '[]' }); } },
    prompt: { showToast() {} }, console: { log() {}, error() {} },
    setTimeout(fn) { const k = ++tid; timers.set(k, fn); return k; },
    clearTimeout(k) { timers.delete(k); },
  };
  vm.runInNewContext([autoSrc, musicSrc, openingSrc, pageSrc].join('\n'), sandbox);
  const ui = Object.assign({}, JSON.parse(JSON.stringify(sandbox.page.private)));
  for (const [k, v] of Object.entries(sandbox.page)) if (typeof v === 'function') ui[k] = v.bind(ui);
  ui.$element = () => ({ scrollTo() {} });
  ui.$app = { exit() {} };
  ui.onInit();
  ui.mode = 'play';
  ui.textSpeed = 30;

  const text = '一二三四五六七八九十十一十二十三四五六七八';
  ui.showFrame({ speaker: '亚托莉', text, art: { background: '/common/images/bg.jpg', sprites: [] } });
  const stepOne = () => {
    assert.ok(ui.timer !== null, 'Expected pending typewriter timer');
    const k = ui.timer;
    const fn = timers.get(k);
    assert.ok(fn, 'Expected pending typewriter timer callback');
    timers.delete(k);
    ui.timer = null;
    fn();
  };

  let prevId = ui.dialogueLines[0].id;
  assert.equal(ui.dialogueLines[0].text, '一');
  for (let i = 2; i <= 5; i++) {
    stepOne();
    assert.equal(ui.dialogueLines[0].text, text.slice(0, i));
    assert.notEqual(ui.dialogueLines[0].id, prevId, `Expected row 0 id to change at length ${i}`);
    prevId = ui.dialogueLines[0].id;
  }

  // Advance until row 0 completes and row 1 begins typing
  while (ui.dialogueLines.length >= 2 && ui.dialogueLines[1].text.length === 0) {
    stepOne();
  }
  assert.ok(ui.dialogueLines.length >= 2 && ui.dialogueLines[1].text.length === 1);
  const completedRow0Id = ui.dialogueLines[0].id;
  const row1FirstId = ui.dialogueLines[1].id;
  stepOne();
  assert.equal(ui.dialogueLines[0].id, completedRow0Id, 'Completed row 0 id should remain stable while row 1 types');
  assert.notEqual(ui.dialogueLines[1].id, row1FirstId, 'Row 1 id should change as it reveals more characters');
  ui.onDestroy();
});
