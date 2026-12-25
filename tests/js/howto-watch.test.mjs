// The howto template's watch scene (templates/howto/src/howto/watch.ts): a clip in step with its own sound.
//
//   node --test 'tests/js/*.test.mjs'   (needs `npm install` in templates/ds-release-notes for esbuild)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const require = createRequire(path.join(ROOT, 'templates/ds-release-notes/package.json'));
const esbuild = require('esbuild');
const r = await esbuild.build({
  entryPoints: [path.join(ROOT, 'templates/howto/src/howto/watch.ts')],
  bundle: true, format: 'esm', platform: 'node', write: false, logLevel: 'silent',
});
const file = path.join(mkdtempSync(path.join(tmpdir(), 'howto-watch-')), 'watch.mjs');
writeFileSync(file, r.outputFiles[0].text);
const { watchBox, watchStart } = await import(pathToFileURL(file).href);

const wide = { W: 1920, H: 1080, vertical: false, x: 120, right: 1800, top: 120, foot: 1008, size: { title: 72, note: 28 } };
const tall = { W: 1080, H: 1920, vertical: true, x: 80, right: 1000, top: 300, foot: 1800, size: { title: 64, note: 30 } };

test('a synced clip starts early enough that its word is on screen when the word is said', () => {
  // the word is 0.5 s into the clip and is said at frame 45 of the scene: the clip starts at frame 30
  assert.deepEqual(watchStart({ sync: { at: 45, clip: 0.5 } }, 30), { frame: 30, from: 0 });
});

test('a sync that would start before the scene starts the clip part of the way in instead', () => {
  assert.deepEqual(watchStart({ sync: { at: 6, clip: 0.5 } }, 30), { frame: 0, from: 0.3 });
});

test('without a sync the clip starts when its window opens, from where it is told to', () => {
  assert.deepEqual(watchStart({ at: 20, from: 2 }, 30), { frame: 20, from: 2 });
  assert.deepEqual(watchStart({}, 30), { frame: 0, from: 0 });
});

test('the window keeps the clip\'s shape, on the title edge, clear of the note', () => {
  for (const opts of [{ title: true, lines: true }, { title: false, lines: false }, { title: true, lines: false }]) {
    const box = watchBox(wide, 16 / 9, opts);
    assert.equal(box.left, 120);
    assert.ok(Math.abs(box.width / box.height - 16 / 9) < 0.01);
    assert.ok(box.top + box.height <= wide.foot - wide.size.note - 40, JSON.stringify(box));
    assert.ok(box.left + box.width <= wide.right);
  }
  assert.ok(wide.right - (120 + watchBox(wide, 16 / 9, { title: false, lines: true }).width) >= 440 + 64, 'room is left for the lines');
});

test('in a Short the window spans the frame and ends above the captions', () => {
  const box = watchBox(tall, 16 / 9, { title: true, lines: true });
  assert.equal(box.width, 920);
  assert.ok(box.top + box.height < 1380 - 200, 'lines fit between the window and the caption band');
});

test('in a Short a tall clip (a Short shown in a Short) is cut down to end above the captions, on the title edge', () => {
  for (const lines of [true, false]) {
    const box = watchBox(tall, 9 / 16, { title: true, lines });
    assert.equal(box.left, 80);
    assert.ok(Math.abs(box.width / box.height - 9 / 16) < 0.01, JSON.stringify(box));
    assert.ok(box.top + box.height <= 1380 - (lines ? 300 : 40), JSON.stringify(box));
  }
});
