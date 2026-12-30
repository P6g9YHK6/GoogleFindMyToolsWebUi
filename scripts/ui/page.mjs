// What the tests do with a page: find, click, type, and read back.

export function equal(got, want, what) {
  if (JSON.stringify(got) !== JSON.stringify(want)) throw new Error(`${what}: got ${JSON.stringify(got)}, wanted ${JSON.stringify(want)}`);
}
export function truthy(got, what) {
  if (!got) throw new Error(what);
}

// Runs before the app's own scripts: keeps what goes wrong for errors(), and answers yes to
// confirm(), since a real dialog would stop the page.
const WATCH = `window.__errors=[];
  addEventListener("error",e=>{if(e.message)__errors.push(e.message)});
  addEventListener("unhandledrejection",e=>__errors.push("unhandled: "+e.reason));
  const log=console.error;console.error=(...a)=>{__errors.push(a.join(" "));log(...a)};
  window.confirm=()=>true;
  document.addEventListener("htmx:responseError",e=>__errors.push(e.detail.xhr.status+" "+e.detail.pathInfo.requestPath));
  document.addEventListener("htmx:sendError",e=>__errors.push("no answer "+e.detail.pathInfo.requestPath));
  document.addEventListener("htmx:targetError",e=>__errors.push("no such target "+e.detail.target));`;

export async function pageFor(browser, app, width, height) {
  const tab = await browser.open('about:blank', width, height);
  await tab.send('Page.addScriptToEvaluateOnNewDocument', {source: WATCH});
  const q = selector => `document.querySelector(${JSON.stringify(selector)})`;
  const all = selector => `[...document.querySelectorAll(${JSON.stringify(selector)})]`;

  const page = {
    js: tab.js,
    async until(expression, what = expression, ms = 8000) {
      await tab.until(expression, ms).catch(() => { throw new Error('gave up waiting for ' + what); });
    },
    // Runs this in every page before the app's own scripts
    before: source => tab.send('Page.addScriptToEvaluateOnNewDocument', {source}),
    // Talks to scripts/ui/fake_app.py: an object is posted, nothing reads
    async fake(route, body = route === 'reset' ? {} : undefined) {
      const answer = await fetch(`${app}/__fake/${route}`, body && {method: 'POST', body: JSON.stringify(body)});
      if (!answer.ok) throw new Error(`fake app, ${route}: ${await answer.text()}`);
      return answer.json();
    },
    async offline(offline) {
      await tab.send('Network.enable');
      await tab.send('Network.emulateNetworkConditions', {offline, latency: 0, downloadThroughput: -1, uploadThroughput: -1});
    },
    // This error was meant to happen: waits for it and takes it off the list, with what htmx logs about it
    async failed(part) {
      await page.until(`__errors.some(e=>e.includes(${JSON.stringify(part)}))`, 'the error ' + part);
      await tab.js(`__errors=__errors.filter(e=>!e.includes(${JSON.stringify(part)})&&!e.startsWith("htmx:"))`);
    },
    // ready: a selector to wait for, on "/" the devices when not given
    async goto(path, ready = new URL(path, app).pathname === '/' ? '#device-table [data-canonic-id]' : '') {
      await tab.send('Page.navigate', {url: new URL(path, app).href});
      await page.until(`location.href!=="about:blank"&&document.readyState==="complete"&&!!window.htmx`, path + ' to load');
      if (ready) await page.until(`!!${q(ready)}`, ready);
    },
    async reload() {
      await tab.js('window.__old=true');
      await tab.send('Page.reload');
      await page.until('!window.__old&&document.readyState==="complete"&&!!window.htmx', 'the reload');
      if (await tab.js('location.pathname==="/"')) await page.until(`!!${q('#device-table [data-canonic-id]')}`, 'the devices');
    },
    count: selector => tab.js(`${all(selector)}.length`),
    text: selector => tab.js(`${q(selector)}.textContent.trim().replace(/\\s+/g," ")`),
    texts: selector => tab.js(`${all(selector)}.map(e=>e.textContent.trim().replace(/\\s+/g," "))`),
    value: selector => tab.js(`${q(selector)}.value`),
    values: selector => tab.js(`${all(selector)}.map(e=>e.value)`),
    attr: (selector, name) => tab.js(`${q(selector)}.getAttribute(${JSON.stringify(name)})`),
    visible: selector => tab.js(`!!${q(selector)}&&${q(selector)}.checkVisibility({visibilityProperty:true})`),
    // The middle of an element, scrolled into view
    async at(selector) {
      const spot = await tab.js(`(()=>{const e=${q(selector)};if(!e)return "is not on the page";
        if(!e.checkVisibility({visibilityProperty:true}))return "is hidden";
        e.scrollIntoView({block:"center",behavior:"instant"});const r=e.getBoundingClientRect();
        const x=r.x+r.width/2,y=r.y+r.height/2,top=document.elementFromPoint(x,y);
        if(!top||!(e.contains(top)||top.contains(e)))return "is covered by "+(top?top.outerHTML.slice(0,80):"nothing");
        return [x,y];})()`);
      if (typeof spot === 'string') throw new Error(`${selector} ${spot}`);
      return spot;
    },
    // The same once a click will do something: htmx shows new content first and wires up its
    // buttons a moment later, and a late font or image moves them.
    async still(selector) {
      for (let last = '', n = 0; n < 100; n++) {
        const spot = await page.at(selector);
        const settled = await tab.js(`new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>
          r(document.fonts.status==="loaded"&&!document.querySelector(".htmx-added,.htmx-swapping,.htmx-settling")))))`);
        if (settled && last === String(spot)) return spot;
        last = String(spot);
      }
      throw new Error(selector + ' never stops moving');
    },
    // Presses the mouse on whatever is really there, so an icon on a button counts too
    async click(selector) { await tab.click(...await page.still(selector)); },
    async drag(from, to, side = 0.9) {
      const [x, y] = await page.still(from);
      const mouse = (type, px, py) => tab.send('Input.dispatchMouseEvent', {type, x: px, y: py, button: 'left', buttons: type === 'mouseReleased' ? 0 : 1, clickCount: 1});
      const box = await tab.js(`(()=>{const r=${q(to)}.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})()`);
      const end = [box[0] + box[2] * side, box[1] + Math.min(box[3] / 2, 40)];
      await mouse('mousePressed', x, y);
      for (const step of [0.5, 1, 1]) await mouse('mouseMoved', x + (end[0] - x) * step, y + (end[1] - y) * step);
      await mouse('mouseReleased', ...end);
    },
    // Replaces what's in a field by typing
    async type(selector, text) {
      await page.click(selector);
      await tab.js(`(()=>{const e=${q(selector)};e.focus();if(e.isContentEditable)getSelection().selectAllChildren(e);else e.select();})()`);
      await page.press('Backspace', 8);
      if (text) await tab.send('Input.insertText', {text});
    },
    async press(key, code) {
      const text = key === 'Enter' ? '\r' : undefined;
      await tab.send('Input.dispatchKeyEvent', {type: 'keyDown', key, code: key, windowsVirtualKeyCode: code, text});
      await tab.send('Input.dispatchKeyEvent', {type: 'keyUp', key, code: key, windowsVirtualKeyCode: code});
    },
    choose: (selector, value) => tab.js(`(()=>{const e=${q(selector)};e.value=${JSON.stringify(value)};
      if(e.value!==${JSON.stringify(value)})throw new Error("no such option");e.dispatchEvent(new Event("change",{bubbles:true}))})()`),
    errors: () => tab.js('window.__errors'),
    async close() {
      // Tabs share one profile: nothing a test left behind may help or break the next one
      await tab.js('localStorage.clear();document.cookie.split("; ").forEach(c=>document.cookie=c.split("=")[0]+"=; path=/; max-age=0");window.onbeforeunload=null').catch(() => {});
      await tab.close();
    },
  };
  return page;
}
