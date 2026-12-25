// Driven by tests/python/test_blender_viewers.py with synthetic geometry and colour plates.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const playwright = require('playwright');

const [engine, mode, target] = process.argv.slice(2);
const folder = path.dirname(target);

async function setValue(page, selector, index) {
  await page.locator(selector).evaluate((range, value) => {
    range.value = value;
    range.dispatchEvent(new Event('input'));
  }, index);
}

async function buffers(page) {
  return page.locator('canvas').evaluate(canvas => {
    const gl = canvas.getContext('webgl2');
    const old = gl.getParameter(gl.ARRAY_BUFFER_BINDING);
    function read(target, buffer, Type) {
      gl.bindBuffer(target, buffer);
      const values = new Type(gl.getBufferParameter(target, gl.BUFFER_SIZE) / Type.BYTES_PER_ELEMENT);
      gl.getBufferSubData(target, 0, values);
      return Array.from(values);
    }
    const attribute = i => gl.getVertexAttrib(i, gl.VERTEX_ATTRIB_ARRAY_BUFFER_BINDING);
    const result = [
      read(gl.ARRAY_BUFFER, attribute(0), Int16Array),
      read(gl.ARRAY_BUFFER, attribute(1), Int8Array),
      read(gl.ELEMENT_ARRAY_BUFFER, gl.getParameter(gl.ELEMENT_ARRAY_BUFFER_BINDING), Uint32Array),
    ];
    gl.bindBuffer(gl.ARRAY_BUFFER, old);
    if (gl.getError() !== gl.NO_ERROR) throw new Error('Failed to read the WebGL buffers');
    return result;
  });
}

async function orbit(page) {
  const expected = JSON.parse(fs.readFileSync(path.join(folder, 'buffers.json'), 'utf8'));
  await page.waitForFunction(() => {
    const message = document.querySelector('#message');
    return message.hidden || message.textContent.startsWith('Cannot');
  });
  assert(await page.locator('#time').isVisible(), await page.locator('#message').textContent());
  for (const index of [0, 3, 1, 4, 2, 0]) {
    await setValue(page, '#frame', index);
    assert.equal(await page.locator('#counter').innerText(), (47 + index) + ' / 51');
    assert.deepEqual(await buffers(page), expected[index]);
  }
  // Save on the same tick as Play. The selected frame must stay put.
  await setValue(page, '#frame', 3);
  const download = page.waitForEvent('download');
  const angle = await page.evaluate(() => {
    document.querySelector('#play').click();
    document.querySelector('#still').click();
    return document.querySelector('output').value;
  });
  const image = await download;
  assert.equal(image.suggestedFilename(), 'pose-50.png');
  await image.saveAs(path.join(folder, 'pose.png'));
  assert.equal(await page.locator('#play').innerText(), 'Play');
  assert.equal(await page.locator('#counter').innerText(), '50 / 51');
  assert.equal(await page.locator('output').innerText(), angle);
  assert.deepEqual(await buffers(page), expected[3]);
  await page.locator('canvas').screenshot({path: path.join(folder, 'live.png')});
  await page.locator('#still').focus();
  const again = page.waitForEvent('download');
  await page.keyboard.press('Enter');
  const copy = await again;
  assert.equal(copy.suggestedFilename(), 'pose-50.png');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'still');
  await setValue(page, '#frame', 0);
  await page.click('#slow');
  assert.equal(await page.locator('#slow').getAttribute('aria-pressed'), 'true');
  // Simulate a callback timestamp earlier than the click that started playback.
  await page.evaluate(() => {
    const next = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = fn => next(t => fn(t - 1000));
  });
  for (let i = 0; i < 2; i++) {
    const start = await page.locator('#play').evaluate(button => {
      button.click();
      return [button.textContent, document.querySelector('#frame').value];
    });
    assert.deepEqual(start, ['Pause', '0']);
    await page.waitForFunction(() => document.querySelector('#play').textContent === 'Replay');
    assert.deepEqual(await buffers(page), expected[4]);
  }
  // Even a queued or synthetic click after context loss must preserve the error.
  const failed = await page.evaluate(() => {
    document.querySelector('canvas').dispatchEvent(new Event('webglcontextlost'));
    document.querySelector('#still').click();
    return !document.querySelector('#message').hidden && document.querySelector('canvas').hidden;
  });
  assert(failed);
}

async function still(page) {
  await page.waitForSelector('#parts:visible');
  assert(await page.locator('#time').isHidden());
  await page.getByRole('button', {name: 'Detail', exact: true}).click();
  // One failed encoding must leave the pose and the save button usable.
  await page.evaluate(() => {
    const proto = HTMLCanvasElement.prototype;
    const original = proto.toBlob;
    proto.toBlob = callback => {
      proto.toBlob = original;
      setTimeout(() => callback(null), 0);
    };
  });
  await page.click('#still');
  await page.waitForSelector('#message:visible');
  assert.match(await page.locator('#message').innerText(), /Could not save/);
  assert(await page.locator('canvas').isVisible());
  for (const name of ['detail', 'base']) {
    if (name === 'base') await page.getByRole('button', {name: 'Base', exact: true}).click();
    const download = page.waitForEvent('download');
    await page.click('#still');
    const image = await download;
    assert.equal(image.suggestedFilename(), name + '.png');
    await image.saveAs(path.join(folder, name + '.png'));
    assert(await page.locator('#message').isHidden());
  }
}

async function split(page) {
  await page.waitForFunction(() => !document.querySelector('#split').disabled);
  for (const frame of [2, 0, 1]) {
    await setValue(page, '#scrub', frame);
    await page.waitForFunction(index => {
      const video = document.querySelector('video');
      return !video.seeking && video.readyState >= 2 && Math.floor(video.currentTime * 24) === index;
    }, frame);
    for (const value of [0, 50, 100]) {
      await setValue(page, '#split', value);
      // A file URL can prevent reading a video canvas. Capture the displayed pixels.
      const file = path.join(folder, frame + '-' + value + '.png');
      await page.locator('canvas').screenshot({path: file});
    }
  }
}

async function loupe(page) {
  await page.waitForSelector('section[aria-busy="false"]');
  assert(await page.locator('#error').isHidden());
  for (const name of ['Crop A', 'Crop B']) {
    assert(await page.getByRole('img', {name, exact: true}).isVisible());
  }
  const frame = page.locator('#frame');
  async function check(x, y) {
    const pixels = await page.locator('canvas').evaluateAll(nodes =>
      nodes.map(c => Array.from(c.getContext('2d').getImageData(0, 0, c.width, c.height).data)));
    assert.equal(pixels.length, 2);
    for (const [i, actual] of pixels.entries()) {
      const expected = [];
      for (let v = y; v < y + 8; v++) {
        for (let u = x; u < x + 8; u++) {
          expected.push(u, v, i && u >= 41 && v >= 23 ? 255 : u ^ v, 255);
        }
      }
      assert.deepEqual(actual, expected);
    }
    const a = await frame.boundingBox();
    const b = await page.locator('#mark').boundingBox();
    assert(Math.abs((b.x - a.x) * 49 / a.width - x) < 0.1);
    assert(Math.abs((b.y - a.y) * 31 / a.height - y) < 0.1);
  }
  await check(41, 23);
  await page.locator('#choose button').last().click();
  assert(await page.locator('#frame img').last().isVisible());
  await frame.press('Shift+ArrowLeft');
  await frame.press('ArrowUp');
  await check(31, 22);
  await frame.tap({position: {x: 1, y: 1}});
  await check(0, 0);
  await page.setViewportSize({width: 1280, height: 800});
  await check(0, 0);
  const a = await frame.boundingBox();
  await page.mouse.move(a.x + 2, a.y + 2);
  await page.mouse.down();
  await page.mouse.move(a.x + a.width + 2, a.y + 3, {steps: 3});
  await page.mouse.up();
  await check(41, 0);
  await page.locator('#peak').click();
  await check(41, 23);
}

async function run() {
  assert(['chromium', 'firefox', 'webkit'].includes(engine));
  assert(['orbit', 'still', 'split', 'loupe'].includes(mode));
  // Some headless Chromium builds cannot create WebGL 2 with the default backend.
  const args = engine === 'chromium' && ['orbit', 'still'].includes(mode)
    ? ['--use-gl=angle', '--use-angle=swiftshader', '--enable-webgl'] : [];
  const browser = await playwright[engine].launch({headless: true, args});
  try {
    const page = await browser.newPage({viewport: {width: 390, height: 850}, hasTouch: mode === 'loupe'});
    page.setDefaultTimeout(15000);
    const errors = [];
    page.on('pageerror', err => errors.push(err.message));
    await page.goto(pathToFileURL(target).href);
    if (mode === 'orbit') await orbit(page);
    else if (mode === 'still') await still(page);
    else if (mode === 'loupe') await loupe(page);
    else await split(page);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}

run().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
