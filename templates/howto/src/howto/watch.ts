/**
 * The arithmetic of a watch scene, with no React in it, so a test can read it: where the window sits, and when the
 * clip starts so that its picture is in step with a word of its own sound.
 */
import type { Layout } from './theme';
import type { WatchProps } from './types';

/** In a Short nothing a scene draws goes below this: the burned captions sit under it (Episode.tsx, bottom 330). */
export const CAPTION_TOP = 1380;
/** In a Short, the room a watch scene keeps under its window for its lines. */
const LINES_ROOM = 300;

/** Where a watch scene puts its window: beside its lines in 16:9, across the frame and above them in a Short. */
export const watchBox = (L: Layout, aspect: number, opts: { title: boolean; lines: boolean }) => {
  const top = L.top + (opts.title ? L.size.title * 1.05 + (L.vertical ? 56 : 48) : 0);
  if (L.vertical) {
    // across the frame; a tall clip (a Short shown in a Short) is cut down in height to end above the captions,
    // and keeps the title edge
    const room = CAPTION_TOP - top - (opts.lines ? LINES_ROOM : 40);
    const width = Math.min(L.right - L.x, Math.floor(room * aspect));
    return { left: L.x, top, width, height: Math.floor(width / aspect) };
  }
  const room = L.foot - L.size.note - 40 - top;
  // beside lines the window leaves them a column of 440 px and a gutter
  const width = Math.min(Math.round(room * aspect), L.right - L.x - (opts.lines ? 440 + 64 : 0));
  return { left: L.x, top, width, height: Math.round(width / aspect) };
};

/** The clip's start frame in the scene, and the seconds into the clip it starts from. */
export const watchStart = (p: Pick<WatchProps, 'at' | 'sync' | 'from'>, fps: number) => {
  if (!p.sync) return { frame: p.at ?? 0, from: p.from ?? 0 };
  const frame = p.sync.at - Math.round(p.sync.clip * fps);
  // a sync that would start the clip before the scene starts it part of the way in instead
  return frame >= 0 ? { frame, from: 0 } : { frame: 0, from: -frame / fps };
};
