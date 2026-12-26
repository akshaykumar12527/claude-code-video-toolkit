/**
 * Music heard on its own, with no React in it, so a test can read it. A narration phrase with no words (a music
 * take, a sound: its `.captions.json` is `[]`) is found by its file name, and the bed is out while it plays.
 */
/** A word as timing.json holds it (the cue matcher's shape). */
type Word = { text: string; startMs: number; endMs: number };

/** A phrase's words for cue(): its own, or for a phrase with none its file name spanning the whole phrase, so
 * `cue('03b_takes')` is its start and `cue('03b_takes', { edge: 'end' })` its end. */
export const cueWords = (p: { file: string; frames: number; words: Word[] }, fps = 30): Word[] =>
  p.words.length ? p.words : [{ text: p.file, startMs: 0, endMs: (p.frames * 1000) / fps }];

/** Frames the bed takes to go out before a wordless phrase and to come back after it. */
export const DUCK = 12;

/** The bed's gain at frame t (0 to 1): out over each [start, end] range, ramping over `duck` frames either side. */
export const bedGate = (quiet: [number, number][], t: number, duck = DUCK): number =>
  Math.min(1, ...quiet.map(([a, b]) => (t < a - duck || t > b + duck ? 1 : t < a ? (a - t) / duck : t > b ? (t - b) / duck : 0)));
