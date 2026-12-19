'use strict';
// Pre-build policy check for ATRI RW5 0.2.0 HD edition.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const SRC = path.join(ROOT, 'src');

const bgFiles = new Set();
const spriteFiles = new Set();
let passages = 0;

function walkStory(dir) {
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, ent.name);
    if (ent.isDirectory()) walkStory(p);
    else if (ent.name.endsWith('.txt')) {
      const frames = JSON.parse(fs.readFileSync(p, 'utf8'));
      for (const f of frames) {
        passages++;
        bgFiles.add(f.art.background.replace(/^\//, ''));
        for (const s of f.art.sprites) spriteFiles.add(s.src.replace(/^\//, ''));
      }
    }
  }
}

walkStory(path.join(SRC, 'common/story'));
assert.equal(passages, 12172, 'Passages must remain 12,172');

for (const rel of [...bgFiles, ...spriteFiles]) {
  assert.ok(fs.existsSync(path.join(SRC, rel)), `Missing asset: ${rel}`);
}

const assetRep = JSON.parse(fs.readFileSync(path.join(ROOT, 'reports/hd-assets-report.json'), 'utf8'));
assert.equal(assetRep.portraitCombinations, 773);
assert.equal(Object.keys(assetRep.portraitPerCharacterFiles).length, 7);
assert.ok(assetRep.omittedPresentationReferences.includes('waku'));

for (const opus of ['common/title-bgm.opus', 'common/opening-bgm.opus']) {
  const raw = fs.readFileSync(path.join(SRC, opus));
  assert.equal(raw.subarray(0, 4).toString('ascii'), 'OggS', opus);
  assert.ok(raw.subarray(0, 64).includes(Buffer.from('OpusHead')), opus);
}

console.log('HD_POLICY_OK', JSON.stringify({ passages, backgrounds: bgFiles.size, sprites: spriteFiles.size }));
