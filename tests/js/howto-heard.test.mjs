// The howto template's music heard on its own (templates/howto/src/howto/heard.ts): a phrase with no words is
// found by its file name, and the bed goes out while it plays.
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
const bundle = async (entry, name) => {
  const r = await esbuild.build({ entryPoints: [entry], bundle: true, format: 'esm', platform: 'node', write: false, logLevel: 'silent' });
  const file = path.join(mkdtempSync(path.join(tmpdir(), 'howto-heard-')), name);
  writeFileSync(file, r.outputFiles[0].text);
  return import(pathToFileURL(file).href);
};
const { cueWords, bedGate } = await bundle(path.join(ROOT, 'templates/howto/src/howto/heard.ts'), 'heard.mjs');
const { voice } = await bundle(path.join(ROOT, 'lib/components/cues.ts'), 'cues.mjs');

test('a phrase with words keeps them', () => {
  const words = [{ text: 'Take', startMs: 0, endMs: 300 }];
  assert.deepEqual(cueWords({ file: '03a_takes', frames: 30, words }), words);
});

test('a phrase with no words is found by its file name, from its first frame to its last', () => {
  const phrases = [
    { file: '03a_takes', at: 0, frames: 60, words: [{ text: 'Four', startMs: 0, endMs: 400 }, { text: 'takes.', startMs: 400, endMs: 900 }] },
    { file: '03b_takes', at: 72, frames: 135, words: [] },
  ];
  const { cue } = voice(phrases.map((p) => ({ file: p.file, at: p.at, captions: cueWords(p) })));
  assert.equal(cue('03b_takes'), 72);
  assert.equal(cue('03b_takes', { edge: 'end' }), 72 + 135);
  assert.equal(cue('takes'), 12); // the narrator's own words are still found as before
});

test('the bed is full away from music heard on its own, out under it, and ramps either side', () => {
  const quiet = [[100, 200]];
  assert.equal(bedGate(quiet, 50), 1);
  assert.equal(bedGate(quiet, 150), 0);
  assert.equal(bedGate(quiet, 100), 0);
  assert.equal(bedGate(quiet, 94), 0.5); // half way down, 12 frames of ramp
  assert.equal(bedGate(quiet, 206), 0.5);
  assert.equal(bedGate(quiet, 250), 1);
  assert.equal(bedGate([], 150), 1);
});
