// A headless Chrome driven over a pipe, so nothing has to be installed from npm.
// From Miroir's scripts/media/chrome.mjs.
import {spawn, spawnSync} from 'node:child_process';
import {mkdtempSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

export const sleep = ms => new Promise(r => setTimeout(r, ms));

export async function openChrome(options = []) {
  const binary = process.env.CHROME || ['google-chrome', 'chromium', 'chromium-browser'].find(c => spawnSync(c, ['--version']).status === 0);
  if (!binary) throw new Error('no Chrome found, set CHROME=/path/to/chrome');
  const profile = mkdtempSync(join(tmpdir(), 'media-'));
  const browser = spawn(binary, ['--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--no-first-run',
    '--allow-file-access-from-files', '--remote-debugging-pipe', '--user-data-dir=' + profile, ...options, 'about:blank'],
    {stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe']});
  let last = 0, rest = '', turn = Promise.resolve();
  const waiting = {};
  browser.stdio[4].setEncoding('utf8').on('data', chunk => {
    const parts = (rest + chunk).split('\0'); rest = parts.pop();
    for (const part of parts) {
      const m = JSON.parse(part);
      if (waiting[m.id]) { waiting[m.id](m); delete waiting[m.id]; }
    }
  });
  const send = (method, params = {}, sessionId) => new Promise((ok, bad) => {
    const id = ++last;
    waiting[id] = m => m.error ? bad(new Error(method + ': ' + m.error.message)) : ok(m.result);
    browser.stdio[3].write(JSON.stringify({id, method, params, sessionId}) + '\0');
  });

  return {
    // A tab of the given size; scale 2 gives pictures for high-density screens
    async open(url, width, height, scale = 1) {
      const {targetId} = await send('Target.createTarget', {url: 'about:blank'});
      const {sessionId: tab} = await send('Target.attachToTarget', {targetId, flatten: true});
      const resize = (w, h, s = scale) => send('Emulation.setDeviceMetricsOverride', {width: w, height: h, deviceScaleFactor: s, mobile: false}, tab);
      await resize(width, height);
      await send('Page.enable', {}, tab);
      await send('Page.navigate', {url}, tab);
      const js = async expression => {
        const r = await send('Runtime.evaluate', {expression, awaitPromise: true, returnByValue: true}, tab);
        if (r.exceptionDetails) throw new Error(expression + ': ' + r.exceptionDetails.exception?.description);
        return r.result.value;
      };
      return {
        js, resize, send: (method, params = {}) => send(method, params, tab),
        async until(expression, ms = 20000) {
          for (const end = Date.now() + ms; Date.now() < end; await sleep(100)) if (await js(expression).catch(() => false)) return;
          throw new Error('gave up waiting for ' + expression);
        },
        hover: (x, y) => send('Input.dispatchMouseEvent', {type: 'mouseMoved', x, y}, tab),
        click: async (x, y) => {
          for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', {type, x, y, button: 'left', clickCount: 1}, tab);
        },
        // The whole tab, or the box around every element a CSS selector picks, with some room around
        // it, cut at maxHeight CSS pixels when given
        save: (file, selector, maxHeight) => turn = turn.then(async () => {
          // Chrome may never paint a tab that isn't in front, so they take turns
          await send('Target.activateTarget', {targetId});
          const options = file.endsWith('.webp') ? {format: 'webp', quality: 86} : file.endsWith('.jpg') ? {format: 'jpeg', quality: 88} : {format: 'png'};
          if (selector) {
            const r = await js(`(()=>{const all=[...document.querySelectorAll(${JSON.stringify(selector)})];
              if(!all.length)throw new Error("nothing matches ${selector.replace(/"/g, "'")}");
              all[0].scrollIntoView({block:"start"});
              const bs=all.map(e=>e.getBoundingClientRect()),pad=${selector === '#map' ? 0 : 16};
              const x=Math.max(0,Math.min(...bs.map(b=>b.left+scrollX))-pad),y=Math.max(0,Math.min(...bs.map(b=>b.top+scrollY))-pad);
              const w=Math.min(document.documentElement.scrollWidth-x,Math.max(...bs.map(b=>b.right+scrollX))+pad-x),h=Math.max(...bs.map(b=>b.bottom+scrollY))+pad-y;
              return {x,y,width:w,height:h};})()`);
            if (maxHeight) r.height = Math.min(r.height, maxHeight);
            options.clip = {...r, scale: 1};
            options.captureBeyondViewport = true;
          }
          const {data} = await send('Page.captureScreenshot', options, tab);
          writeFileSync(file, Buffer.from(data, 'base64'));
          console.log('     ' + file);
        }),
        close: () => send('Target.closeTarget', {targetId}),
      };
    },
    async close() {
      const closed = new Promise(r => browser.on('exit', r));
      browser.kill();
      await closed;
      // Chrome's helpers can still be writing to the profile for a moment; a leftover temp folder is harmless
      try { rmSync(profile, {recursive: true, force: true, maxRetries: 5, retryDelay: 200}); } catch {}
    },
  };
}
