// Takes the screenshots used by the README, the website and the banners: the real web UI, running
// with DEMO_MODE=1 (made-up devices, no Google account), in headless Chrome.
//
//   node scripts/media/capture.mjs [base url, http://127.0.0.1:4321 by default] [output directory, build/media/raw]
//
// Start the app first, for example:
//   DEMO_MODE=1 GFMT_DATA_DIR=$(mktemp -d) uvicorn webui.main:app --port 4321
//   docker run --rm -p 4321:4321 -e DEMO_MODE=1 ghcr.io/p6g9yhk6/googlefindmytools:dev
import {mkdirSync} from 'node:fs';
import {openChrome, sleep} from './chrome.mjs';

const [base = 'http://127.0.0.1:4321', out = 'build/media/raw'] = process.argv.slice(2);
mkdirSync(out, {recursive: true});

// The demo's own badge and the "no admin password" banner are true for a demo, not for the product
const PREFS = {'gfmt-auth-banner-dismissed': '1'};
const HIDE = '.demo-badge{display:none!important}';

const health = await fetch(base + '/health').then(r => r.ok, () => false);
if (!health) throw new Error(`nothing answers at ${base}/health: start the app with DEMO_MODE=1 first`);
if (!(await fetch(base + '/').then(r => r.text())).includes('demo-badge'))
  throw new Error(`${base} isn't running with DEMO_MODE=1, and the pictures must never show real data`);

const browser = await openChrome();
const settled = `document.readyState==="complete"&&document.fonts.status==="loaded"&&!document.querySelector(".htmx-request")
  &&[...document.images].filter(i=>i.loading!=="lazy").every(i=>i.complete)`;
const tilesLoaded = `[...document.querySelectorAll(".leaflet-tile")].length>0&&[...document.querySelectorAll(".leaflet-tile")].every(t=>t.complete&&t.naturalWidth)`;

// One page, in the given theme, view and size; prefs go in before the page's own scripts read them
async function page(path, {theme = 'light', view = 'cards', layer = 'auto', width = 1200, height = 750, scale = 2} = {}) {
  const tab = await browser.open('about:blank', width, height, scale);
  const prefs = {...PREFS, 'gfmt-theme': theme, 'gfmt-map-layer': JSON.stringify(layer)};
  await tab.send('Page.addScriptToEvaluateOnNewDocument', {source: `
    try{for(const [k,v] of Object.entries(${JSON.stringify(prefs)}))localStorage.setItem(k,v);}catch(e){}
    document.cookie="devices_view=${view};path=/";
    addEventListener("DOMContentLoaded",()=>{const s=document.createElement("style");s.textContent=${JSON.stringify(HIDE)};document.head.append(s);});`});
  // The cookie is only sent from the second load on
  await tab.send('Page.navigate', {url: base + path});
  await tab.until(settled);
  await tab.send('Page.reload', {});
  await sleep(300);
  await tab.until(settled);
  // Nothing on the page may have failed to load
  const problems = await tab.js(`[...document.images].filter(i=>i.getAttribute("src")&&i.loading!=="lazy"&&!i.classList.contains("leaflet-tile")&&i.offsetParent&&!i.naturalWidth).map(i=>i.src)`);
  if (problems.length) throw new Error(`${path}: images that didn't load: ${problems.join(', ')}`);
  await sleep(400);
  return tab;
}

try {
  const shots = [];
  const shot = async (name, path, options, then) => {
    const tab = await page(path, options);
    if (then) await then(tab);
    await tab.save(`${out}/${name}`, options?.selector, options?.maxHeight);
    await tab.close();
    shots.push(name);
  };
  const onMap = async tab => {
    await tab.js('document.querySelector("#map").scrollIntoView({block:"center"});1');
    await tab.until(tilesLoaded, 30000);
    await sleep(800);
  };

  await shot('devices-cards.png', '/');
  await shot('devices-table.png', '/', {view: 'table'});
  await shot('devices-dark.png', '/', {theme: 'dark'});
  await shot('map.jpg', '/', {selector: '#map'}, onMap);
  await shot('map-popup.jpg', '/', {selector: '#map', layer: 'satellite'}, async tab => {
    await onMap(tab);
    // A pin near the middle, so its popup has room
    const [x, y] = await tab.js(`(()=>{const m=document.querySelector("#map").getBoundingClientRect();
      const pins=[...document.querySelectorAll(".leaflet-marker-icon")].map(p=>p.getBoundingClientRect())
        .filter(r=>r.top>m.top+180&&r.bottom<m.bottom-20&&r.left>m.left+160&&r.right<m.right-160);
      if(!pins.length)throw new Error("no pin away from the edges");
      const r=pins[0];return [r.left+r.width/2,r.top+r.height/2];})()`);
    await tab.click(x, y);
    await tab.until('!!document.querySelector(".leaflet-popup")');
    await sleep(600);
  });
  // The detail pages are cut to the part worth seeing, so they stay readable at half size
  await shot('endpoint.png', '/settings', {selector: '#device-demo-the-decoy-keys fieldset.endpoint-block', maxHeight: 830});
  await shot('config.png', '/auth', {selector: 'section.config-accounts'});
  await shot('tools.png', '/tools', {selector: 'section.tool-card'}, tab => tab.until('!document.body.innerText.includes("Loading your trackers")', 15000));
  await shot('firmware.png', '/firmware', {selector: '#fw-step-key'});
  await shot('phone.png', '/', {width: 390, height: 844, scale: 3});
  await shot('phone-dark.png', '/', {width: 390, height: 844, scale: 3, theme: 'dark'});
  console.log(`${shots.length} screenshots in ${out}`);
} finally {
  await browser.close();
}
