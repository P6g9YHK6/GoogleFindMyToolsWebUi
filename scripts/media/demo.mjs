// Saves the web UI, running in demo mode, as static files under build/site/demo: every page, every
// fragment a page asks for with hx-get (followed two levels deep), and the static files. demo-shim.js
// answers the pages' requests from those files in the browser. Run after compose.mjs.
//
//   node scripts/media/demo.mjs [app, http://127.0.0.1:4321]
import {cpSync, mkdirSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';

const base = process.argv[2] || 'http://127.0.0.1:4321';
const root = fileURLToPath(new URL('../../', import.meta.url));
const out = root + 'build/site/demo';

if (!(await fetch(base + '/').then(r => r.text(), () => '')).includes('demo-badge'))
  throw new Error(`${base} isn't the app running with DEMO_MODE=1, and the demo must never hold real data`);

// The pages, and the folder each one is saved in
const PAGES = {'/': '', '/settings': 'settings/', '/firmware': 'firmware/', '/tools': 'tools/', '/logs': 'logs/', '/auth': 'auth/'};
// Fragments the server renders by a cookie: each variant is saved, the shim picks by the cookie
const BY_COOKIE = {'/devices/table': {cookie: 'devices_view', values: ['cards', 'table'], fallback: 'cards'}};

rmSync(out, {recursive: true, force: true});
mkdirSync(out + '/_', {recursive: true});
cpSync(root + 'webui/static', out + '/static', {recursive: true});

const unescape = s => s.replace(/&amp;/g, '&').replace(/&quot;/g, '"').replace(/&#39;/g, "'");
const reads = html => [...html.matchAll(/hx-get="([^"]+)"/g)].map(m => unescape(m[1]))
  .filter(u => u.startsWith('/') && !u.startsWith('//') && !u.includes('{') && !(u.split('?')[0] in PAGES));
const get = async (path, cookie) => {
  const r = await fetch(base + path, {headers: {'HX-Request': 'true', ...(cookie ? {Cookie: cookie} : {})}});
  return r.ok ? r.text() : null;
};
const fileFor = (key, variant = '') => '_/' + (key.replace(/[^a-z0-9]+/gi, '-').replace(/^-|-$/g, '') || 'root') + (variant && '-' + variant)
  + '-' + createHash('sha1').update(key + variant).digest('hex').slice(0, 6) + '.html';

// Fragments: what the pages ask for, then what those ask for
const saved = {};
let queue = [];
for (const path of Object.keys(PAGES)) queue.push(...reads(await fetch(base + path).then(r => r.text())));
for (let depth = 0; depth < 2 && queue.length; depth++) {
  const next = [];
  for (const key of new Set(queue)) {
    if (key in saved) continue;
    const variants = BY_COOKIE[key.split('?')[0]];
    if (variants) {
      const entry = {cookie: variants.cookie, fallback: variants.fallback};
      for (const value of variants.values) {
        const html = await get(key, `${variants.cookie}=${value}`);
        if (html === null) continue;
        entry[value] = fileFor(key, value);
        writeFileSync(`${out}/${entry[value]}`, html);
        next.push(...reads(html));
      }
      saved[key] = entry;
      continue;
    }
    const html = await get(key);
    if (html === null) { console.log(`     skipped ${key}: the app doesn't answer it in demo mode`); continue; }
    saved[key] = fileFor(key);
    writeFileSync(`${out}/${saved[key]}`, html);
    next.push(...reads(html));
  }
  queue = next;
}

const shim = readFileSync(new URL('demo-shim.js', import.meta.url), 'utf8')
  .replace('{{SAVED}}', JSON.stringify(saved)).replace('{{PAGES}}', JSON.stringify(PAGES)).replace('{{BUILT}}', String(Date.now()));
writeFileSync(out + '/demo.js', shim);

// The pages: links to pages and static files made relative to the demo's folder, the shim first
const local = (url, up) => {
  const [path, hash] = url.split('#');
  const tail = hash === undefined ? '' : '#' + hash;
  if (path in PAGES) return (up + PAGES[path] || './') + tail;
  if (path.startsWith('/static/')) return up + path.slice(1) + tail;
  return null;
};
for (const [path, folder] of Object.entries(PAGES)) {
  let html = await fetch(base + path).then(r => r.text());
  // No <base>: it would send every "#..." link and icon reference to the demo's first page
  const up = folder ? '../' : '';
  html = html.replace(/\b(href|src|action)="(\/(?!\/)[^"]*)"/g, (all, attr, url) => {
    const to = local(unescape(url), up);
    return to === null ? all : `${attr}="${to.replace(/&/g, '&amp;')}"`;
  }).replace(/url\((['"]?)\/static\//g, `url($1${up}static/`);
  html = html.replace(/<head([^>]*)>/, `<head$1>\n  <meta name="robots" content="noindex">\n  <script src="${up}demo.js"></script>`);
  mkdirSync(`${out}/${folder}`, {recursive: true});
  writeFileSync(`${out}/${folder}index.html`, html);
}
console.log(`Demo: ${Object.keys(PAGES).length} pages and ${Object.keys(saved).length} fragments in ${out}`);
