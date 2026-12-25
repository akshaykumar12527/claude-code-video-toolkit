/**
 * Browser Stage for Synthetic UI Demos
 *
 * A browser window holding a fixed-size app canvas, a camera that zooms and pans over
 * it, and a scripted cursor on top. The screens inside are static React rebuilt from
 * the product's source (see the synthetic-ui-demo skill), laid out absolutely on the
 * canvas so click targets are known coordinates.
 *
 * Camera keyframes are in canvas pixels: `x`/`y` is the point to centre, `z` the zoom
 * (1 = the whole window, at `fit` of the frame width). Each keyframe is clamped so it never
 * shows past the window's edges. Two keyframes with the same values are a hold; the camera
 * eases into and out of holds and keeps moving through a keyframe between two moves that go
 * the same way. The cursor renders at zIndex 100 inside the canvas.
 *
 * `url` can change inside a scene (a click that leads to another site): pass
 * `[{ at: 0, url: 'example.com' }, { at: 96, url: 'app.example.com/call' }]`.
 *
 * In a narrow frame (a 9:16 Short) the whole window is too small to read. Put the Stage
 * in a box (a positioned parent with `overflow: hidden`), give it the box's size as
 * `viewWidth`/`viewHeight`, and let `followCamera(path, 3)` keep the cursor in view.
 *
 * @example
 * ```tsx
 * import { Stage } from '../../../../lib/components';
 *
 * <Stage
 *   url="app.example.com/settings"
 *   camera={[
 *     { f: 0, z: 1, x: 720, y: 405 },
 *     { f: 30, z: 1, x: 720, y: 405 },
 *     { f: 55, z: 1.6, x: 420, y: 300 },
 *   ]}
 *   path={[{ f: 0, x: 900, y: 600 }, { f: 40, x: 412, y: 318 }]}
 *   clicks={[46]}
 *   aiNote
 * >
 *   <SettingsScreen />
 * </Stage>
 * ```
 */

import React from 'react';
import { AbsoluteFill, Easing, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { Cursor, CursorPoint, cursorAt } from './Cursor';

export type CameraKeyframe = { f: number; z: number; x: number; y: number };

const ease = Easing.bezier(0.65, 0, 0.35, 1);

/** Camera at a frame, eased between keyframes */
// How much a zoom weighs against a pan when two moves are compared: 1 -> 2 counts like a 500px pan
const ZOOM_WEIGHT = 1000;
const camVec = (k: CameraKeyframe) => [k.x, k.y, ZOOM_WEIGHT / k.z];
const camDelta = (a: CameraKeyframe, b: CameraKeyframe) => camVec(b).map((v, j) => v - camVec(a)[j]);

/**
 * The speed the camera carries through keyframe `i` (0 = it comes to rest there). It rests at the first and
 * last keyframe, before and after a hold, and where the next move turns back on the last one. Between two
 * moves that go the same way it keeps moving, so a slow push that leads into a pan reads as one move.
 */
const throughSpeed = (keys: CameraKeyframe[], i: number) => {
  if (i <= 0 || i >= keys.length - 1) return 0;
  const d1 = camDelta(keys[i - 1], keys[i]);
  const d2 = camDelta(keys[i], keys[i + 1]);
  const l1 = Math.hypot(...d1);
  const l2 = Math.hypot(...d2);
  if (l1 < 1e-6 || l2 < 1e-6) return 0;
  const cos = d1.reduce((n, v, j) => n + v * d2[j], 0) / (l1 * l2);
  if (cos <= 0) return 0;
  const s1 = l1 / (keys[i].f - keys[i - 1].f);
  const s2 = l2 / (keys[i + 1].f - keys[i].f);
  return (cos * 2 * s1 * s2) / (s1 + s2);
};

/**
 * The camera at a frame. Between two keyframes the view rectangle's edges move in straight lines: the centre and
 * 1/zoom are interpolated together, so a zoom towards a point keeps that point still on screen (interpolating the
 * zoom itself makes the picture swim sideways as it scales). A move between two holds eases in and out; a move
 * that follows or leads into another move in the same direction keeps its speed through the shared keyframe.
 */
export const cameraAt = (frame: number, keys: CameraKeyframe[]): CameraKeyframe => {
  if (frame <= keys[0].f) return keys[0];
  for (let i = 1; i < keys.length; i++) {
    const a = keys[i - 1];
    const b = keys[i];
    if (frame <= b.f) {
      const len = Math.hypot(...camDelta(a, b));
      if (len < 1e-6) return { ...a, f: frame };
      const span = b.f - a.f;
      const t = (frame - a.f) / span;
      const m0 = throughSpeed(keys, i - 1) / (len / span);
      const m1 = throughSpeed(keys, i) / (len / span);
      // Cubic Hermite on progress with the end speeds above (each at most 2, so progress never runs backwards)
      const p = m0 === 0 && m1 === 0 ? ease(t) : (t ** 3 - 2 * t ** 2 + t) * m0 + (3 * t ** 2 - 2 * t ** 3) + (t ** 3 - t ** 2) * m1;
      const u = 1 / a.z + (1 / b.z - 1 / a.z) * p;
      return { f: frame, z: 1 / u, x: a.x + (b.x - a.x) * p, y: a.y + (b.y - a.y) * p };
    }
  }
  return keys[keys.length - 1];
};

/** Text revealed one character per `perChar` frames from `start`, for typing into fields */
export const typed = (frame: number, text: string, start: number, perChar = 3) =>
  text.slice(0, Math.max(0, Math.min(text.length, Math.floor((frame - start) / perChar) + 1)));

/** The address bar's text: one address, or the address from each frame on. */
export type StageUrl = string | { at: number; url: string }[];

/** The address showing at a frame: the last entry whose `at` has come (the first one before that). */
export const urlAt = (url: StageUrl, frame: number): string => {
  if (typeof url === 'string') return url;
  let shown = url[0]?.url ?? '';
  for (const u of url) if (frame >= u.at) shown = u.url;
  return shown;
};

/**
 * A camera that keeps the cursor in view at one zoom, for a frame too narrow to show the whole window. It holds
 * still while the cursor stays within `dead` canvas pixels of where the camera last settled (small moves inside a
 * form don't swing the picture) and travels with the cursor when it goes further. `ahead` puts the cursor left of
 * centre by that many canvas pixels, so what is typed or opens to its right is in the picture.
 */
export const followCamera = (
  path: CursorPoint[],
  z: number,
  { dead = { x: 90, y: 70 }, ahead = 0 }: { dead?: { x: number; y: number }; ahead?: number } = {},
): CameraKeyframe[] => {
  if (!path.length) return [{ f: 0, z, x: 0, y: 0 }];
  let at = { x: path[0].x + ahead, y: path[0].y };
  return path.map((p) => {
    if (Math.abs(p.x + ahead - at.x) > dead.x || Math.abs(p.y - at.y) > dead.y) at = { x: p.x + ahead, y: p.y };
    return { f: p.f, z, x: at.x, y: at.y };
  });
};

const clampCentre = (c: number, half: number, size: number) =>
  size <= half * 2 ? size / 2 : Math.min(Math.max(c, half), size - half);

const SYSTEM_FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';

const BrowserChrome: React.FC<{ url: string; height: number; fontFamily: string }> = ({ url, height, fontFamily }) => {
  const [host, ...rest] = url.split('/');
  return (
    <div
      style={{
        height,
        background: '#f1f3f6',
        borderBottom: '1px solid #dfe3ea',
        display: 'flex',
        alignItems: 'center',
        padding: '0 16px',
        gap: 8,
      }}
    >
      {['#ff5f57', '#febc2e', '#28c840'].map((c) => (
        <div key={c} style={{ width: 12, height: 12, borderRadius: 6, background: c }} />
      ))}
      <div
        style={{
          marginLeft: 120,
          flex: 1,
          maxWidth: 760,
          height: 26,
          borderRadius: 13,
          background: '#fff',
          display: 'flex',
          alignItems: 'center',
          padding: '0 14px',
          fontFamily,
          fontSize: 13,
          color: '#5f6368',
        }}
      >
        {host}
        <span style={{ color: '#9aa0a6' }}>{rest.length ? '/' + rest.join('/') : ''}</span>
      </div>
    </div>
  );
};

export interface StageProps {
  /** Address bar text, e.g. "app.example.com/settings" (host shown darker than the path), or the address from each frame on */
  url: StageUrl;
  /** Camera keyframes in canvas pixels */
  camera: CameraKeyframe[];
  /** Cursor keyframes in canvas pixels; omit for no cursor */
  path?: CursorPoint[];
  /** Frames at which the cursor clicks */
  clicks?: number[];
  hideCursor?: boolean;
  /** Bottom-left disclosure. `true` shows "People shown are AI-generated"; a string replaces the text */
  aiNote?: boolean | string;
  /** App canvas size in px (default 1440x810) */
  canvasWidth?: number;
  canvasHeight?: number;
  /** Browser chrome height in px (default 40); 0 hides the chrome */
  chromeHeight?: number;
  /** Window width as a fraction of the frame width at zoom 1 (default 0.8625) */
  fit?: number;
  /** Backdrop behind the window */
  background?: string;
  /** Font for the address bar and AI note */
  fontFamily?: string;
  /** Click ripple colour */
  rippleColor?: string;
  /** Fade the stage in over its first frames (default true) */
  fadeIn?: boolean;
  /**
   * The window's edge (default: a soft drop shadow). video-design has no shadows at rest, so a designed video
   * passes a hairline instead, e.g. `0 0 0 1px rgba(17,17,17,0.12)`.
   */
  windowShadow?: string;
  /**
   * The size of the area the stage is drawn in, when that is not the whole frame: a box in a 9:16 layout. The
   * parent is that box (positioned, `overflow: hidden`); zoom 1 is then the window at `fit` of the box's width.
   */
  viewWidth?: number;
  viewHeight?: number;
  children: React.ReactNode;
}

export const Stage: React.FC<StageProps> = ({
  url,
  camera,
  path,
  clicks = [],
  hideCursor,
  aiNote,
  canvasWidth = 1440,
  canvasHeight = 810,
  chromeHeight = 40,
  fit = 0.8625,
  background = 'linear-gradient(135deg, #f8fafe 0%, #EBF1FC 100%)',
  fontFamily = SYSTEM_FONT,
  rippleColor,
  fadeIn = true,
  windowShadow = '0 30px 80px rgba(50,63,102,0.25), 0 0 0 1px rgba(50,63,102,0.08)',
  viewWidth,
  viewHeight,
  children,
}) => {
  const frame = useCurrentFrame();
  const video = useVideoConfig();
  const { fps } = video;
  const width = viewWidth ?? video.width;
  const height = viewHeight ?? video.height;
  const intro = fadeIn ? spring({ frame, fps, config: { damping: 200 }, durationInFrames: 14 }) : 1;
  const winH = canvasHeight + chromeHeight;
  const base = (width * fit) / canvasWidth;
  // Keep each keyframe inside the window's edges, then interpolate. Clamping the interpolated camera instead cuts
  // a move short at full speed when it reaches an edge, and holds a pan back until the zoom has made room for it.
  const settled = camera.map((k) => ({
    ...k,
    x: clampCentre(k.x, width / 2 / (base * k.z), canvasWidth),
    y: clampCentre(k.y + chromeHeight, height / 2 / (base * k.z), winH) - chromeHeight,
  }));
  const cam = cameraAt(frame, settled);
  const s = base * cam.z;
  const cx = cam.x;
  const cy = cam.y + chromeHeight;
  const cur = path ? cursorAt(frame, path) : null;

  return (
    <AbsoluteFill style={{ background, overflow: 'hidden', opacity: intro }}>
      {/* data-qc: qc.py --layout reports the browser and the product's own UI apart from the video's text */}
      <div
        data-qc="product"
        style={{
          position: 'absolute',
          width: canvasWidth,
          height: winH,
          transformOrigin: '0 0',
          transform: `translate(${width / 2 - cx * s}px, ${height / 2 - cy * s}px) scale(${s})`,
          borderRadius: 10,
          overflow: 'hidden',
          boxShadow: windowShadow,
        }}
      >
        {chromeHeight > 0 && <BrowserChrome url={urlAt(url, frame)} height={chromeHeight} fontFamily={fontFamily} />}
        <div style={{ position: 'relative', width: canvasWidth, height: canvasHeight, overflow: 'hidden' }}>
          {children}
          {cur && !hideCursor && (
            <div style={{ position: 'absolute', inset: 0, zIndex: 100 }}>
              <Cursor x={cur.x} y={cur.y} clicks={clicks} frame={frame} rippleColor={rippleColor} />
            </div>
          )}
        </div>
      </div>
      {aiNote && (
        <div style={{ position: 'absolute', left: 24, bottom: 16, fontFamily, fontSize: 18, color: 'rgba(50,63,102,0.8)' }}>
          {typeof aiNote === 'string' ? aiNote : 'People shown are AI-generated'}
        </div>
      )}
    </AbsoluteFill>
  );
};
