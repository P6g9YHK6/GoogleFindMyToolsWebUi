// Turns the raw screenshots (capture.mjs) into everything that's published:
//
//   build/media/repo   README screenshots and banners, laid out like the repository: copy over it to
//                      refresh. When nothing really changed, these are the pictures the repository has
//   build/site         the website, with the newest release's number and changes, and its pictures
//
//   node scripts/media/compose.mjs [raw screenshots, build/media/raw by default]
//
// Needs the web UI's vendored fonts (npm ci && npm run build).
import {appendFileSync, copyFileSync, cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {resolve} from 'node:path';
import {execFileSync} from 'node:child_process';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {openChrome} from './chrome.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const raw = resolve(process.argv[2] || root + 'build/media/raw');
const repo = root + 'build/media/repo', site = root + 'build/site';
for (const dir of [repo, site]) rmSync(dir, {recursive: true, force: true});
mkdirSync(repo + '/docs/screenshots', {recursive: true});
mkdirSync(repo + '/graphics', {recursive: true});
if (!existsSync(root + 'webui/static/vendor/fonts.css')) throw new Error('no vendored fonts: run npm ci && npm run build first');

// The README's screenshots, as they were taken
const README = ['devices-cards.png', 'devices-table.png', 'devices-dark.png', 'map.jpg', 'map-popup.jpg',
  'endpoint.png', 'config.png', 'tools.png', 'firmware.png', 'phone.png'];
for (const name of README) copyFileSync(`${raw}/${name}`, `${repo}/docs/screenshots/${name}`);

// The site: its own files, the app's logo, fonts with their licences, and the egg
cpSync(root + 'site', site, {recursive: true});
writeFileSync(site + '/.nojekyll', '');
mkdirSync(site + '/media');
for (const f of ['logo.svg', 'apple-touch-icon.png', 'egg.js']) copyFileSync(root + 'webui/static/' + f, site + '/' + f);
copyFileSync(root + 'webui/static/vendor/fonts.css', site + '/fonts.css');
for (const family of ['sora', 'figtree', 'jetbrains-mono']) {
  cpSync(root + 'webui/static/vendor/fonts/' + family, site + '/fonts/' + family, {recursive: true});
  copyFileSync(root + 'node_modules/@fontsource/' + family + '/LICENSE', site + '/fonts/' + family + '/LICENSE');
}

const browser = await openChrome();
try {
  const ready = '[...document.images].every(i=>i.complete&&i.naturalWidth)&&document.fonts.status==="loaded"';
  const banner = async (kind, width, height, scale, file) => {
    const url = new URL('banner.html', import.meta.url);
    url.search = new URLSearchParams({kind, raw: pathToFileURL(raw).href});
    const tab = await browser.open(url.href, width, height, scale);
    await tab.until('document.images.length===3&&' + ready);
    await tab.save(file);
    await tab.close();
  };
  // The site's pictures, as webp at twice the width they are shown at; index.html gets their real size
  const sizes = {};
  const picture = async (name, width) => {
    const tab = await browser.open(pathToFileURL(`${raw}/${name}`).href, 400, 400);
    await tab.until('document.images.length===1&&' + ready);
    const height = await tab.js(`Math.round(${width}*document.images[0].naturalHeight/document.images[0].naturalWidth)`);
    await tab.resize(width, height, 1);
    await tab.js(`document.body.style.cssText="margin:0;display:block";document.images[0].style.cssText="display:block;margin:0;width:${width}px;height:${height}px";1`);
    const file = name.replace(/\.\w+$/, '.webp');
    await tab.save(`${site}/media/${file}`);
    sizes[file] = [width, height];
    await tab.close();
  };
  await Promise.all([
    banner('hero', 1200, 650, 2, repo + '/graphics/hero.png'),
    banner('social', 1280, 640, 1, repo + '/graphics/social-preview.png'),
    picture('devices-cards.png', 1400), picture('devices-dark.png', 1400), picture('phone.png', 780),
    picture('map-popup.jpg', 1400), picture('endpoint.png', 1200), picture('firmware.png', 1200),
  ]);
  const indexFile = site + '/index.html';
  writeFileSync(indexFile, readFileSync(indexFile, 'utf8').replace(/(src(?:set)?="media\/([\w-]+\.webp)"[^>]*?)(?: width="\d+" height="\d+")?(?=[ >])/g,
    (all, start, file) => sizes[file] && !start.includes('srcset') ? `${start} width="${sizes[file][0]}" height="${sizes[file][1]}"` : all));

  // The share of pixels that differ clearly. The pages show clocks, uptimes and "5 min ago", so a few
  // changed pixels are expected; a different look changes far more
  const compare = await browser.open('about:blank', 100, 100);
  const difference = async path => {
    if (!existsSync(root + path)) return 1;
    const [before, after] = [root + path, repo + '/' + path].map(f => `data:image/${f.endsWith('.jpg') ? 'jpeg' : 'png'};base64,` + readFileSync(f, 'base64'));
    return compare.js(`(async()=>{
      const [a,b]=await Promise.all(${JSON.stringify([before, after])}.map(async src=>{
        const i=new Image();i.src=src;await i.decode();
        const c=new OffscreenCanvas(i.naturalWidth,i.naturalHeight),g=c.getContext("2d");g.drawImage(i,0,0);
        return g.getImageData(0,0,c.width,c.height);}));
      if(a.width!==b.width||a.height!==b.height)return 1;
      let n=0;for(let p=0;p<a.data.length;p+=4)
        if(Math.max(Math.abs(a.data[p]-b.data[p]),Math.abs(a.data[p+1]-b.data[p+1]),Math.abs(a.data[p+2]-b.data[p+2]))>40)n++;
      return n/(a.data.length/4);})()`);
  };
  const paths = [...README.map(n => 'docs/screenshots/' + n), 'graphics/hero.png', 'graphics/social-preview.png'];
  const changed = [];
  for (const path of paths) {
    const d = await difference(path);
    console.log(`     ${(d * 100).toFixed(3)}% of ${path} changed`);
    if (d > .004) changed.push(path);
  }
  if (!changed.length) for (const path of paths) copyFileSync(root + path, repo + '/' + path);
  console.log(changed.length ? 'The repository needs the new pictures' : 'The repository has these pictures already');
  if (process.env.GITHUB_OUTPUT) appendFileSync(process.env.GITHUB_OUTPUT, `changed=${changed.length > 0}\n`);
} finally { await browser.close(); }
copyFileSync(repo + '/graphics/social-preview.png', site + '/media/social.png');

// The site names the newest release, not the version being worked on, and what that one changed.
// latest.js keeps it right between two builds of the site.
const git = (...args) => execFileSync('git', ['-C', root, ...args], {encoding: 'utf8'}).trim();
const tag = git('tag', '--list', 'v*', '--sort=-v:refname').split('\n')[0];
const version = tag.replace(/^v/, '') || 'dev';
const changelog = readFileSync(root + 'CHANGELOG.md', 'utf8');
const section = (changelog.split(/^## /m).find(part => part.startsWith(tag + ' ')) || '');
const escape = s => s.replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]));
const changes = section.split(/^### /m).filter(part => !part.startsWith('Dependencies'))
  .flatMap(part => part.split('\n')).filter(line => line.startsWith('- ')).map(line => line.slice(2).trim().replace(/\*\*/g, ''))
  .map(text => `      <li>${escape(text.charAt(0).toUpperCase() + text.slice(1))}</li>`).join('\n');
const today = new Date().toISOString().slice(0, 10);
const expires = new Date(Date.now() + 365 * 864e5).toISOString().replace(/\.\d+Z$/, 'Z');
for (const file of ['index.html', 'llms.txt', 'sitemap.xml', '.well-known/security.txt']) {
  const text = readFileSync(`${site}/${file}`, 'utf8').replaceAll('{{VERSION}}', version).replace('{{CHANGES}}', changes)
    .replaceAll('{{DATE}}', today).replaceAll('{{EXPIRES}}', expires);
  if (text.includes('{{')) throw new Error(`${file} has a placeholder nothing fills in`);
  writeFileSync(`${site}/${file}`, text);
}
console.log(`GoogleFindMyToolsWebUi ${version}: ${site}/index.html`);
