// The howto template's timeline (templates/howto/src/howto/timeline.ts): an episode with no link.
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
const HOWTO = path.join(ROOT, 'templates/howto');

const entry = `
import { EPISODES } from './src/episode';
import { timeline } from './src/howto/timeline';
export { EPISODES, timeline };
`;
const r = await esbuild.build({
  stdin: { contents: entry, resolveDir: HOWTO, loader: 'ts' },
  bundle: true, format: 'esm', platform: 'node', write: false, logLevel: 'silent',
  loader: { '.json': 'json' },
});
const file = path.join(mkdtempSync(path.join(tmpdir(), 'howto-timeline-')), 'timeline.mjs');
writeFileSync(file, r.outputFiles[0].text);
const { EPISODES, timeline } = await import(pathToFileURL(file).href);
const total = (ep, short) => timeline(ep, short).reduce((n, s) => n + s.frames, 0);

test('an episode with no link holds a beat on its last word, not the time a link takes to read', () => {
  const ep = EPISODES[0];
  assert.ok(ep.link, 'the pilot has a link');
  const bare = { ...ep, link: undefined };
  const closes = (e) => timeline(e).filter((s) => s.kind === 'close')[0];
  assert.equal(closes(bare).hold, true);
  assert.equal(closes(ep).frames - closes(bare).frames, 45);
  assert.equal(total(ep) - total(bare), 45);
});

test('a Short is the same length with or without a link, and ends on the ident', () => {
  const ep = EPISODES[0];
  assert.equal(total(ep, 0), total({ ...ep, link: undefined }, 0));
  assert.equal(timeline(ep, 0).at(-1).kind, 'ident');
});

test('a clip on a light ground is marked, so what is laid over it can take dark ink', () => {
  const segs = timeline(EPISODES[0]).filter((s) => s.kind === 'ident');
  assert.equal(segs.length, 2);
  for (const s of segs) assert.equal(typeof s.light, 'boolean');
});
