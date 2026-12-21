// Runs axe-core on the demo app's pages and on the built website, in light and dark, at desktop
// and phone sizes. Prints every problem; fails on serious and critical ones on the website. The app's
// are listed and counted, not failed on: they are known (ACCESSIBILITY.md) and being worked through.
//
//   node scripts/media/a11y.mjs [app, http://127.0.0.1:4321] [site, http://127.0.0.1:4500/GoogleFindMyToolsWebUi/]
//
// Writes a markdown summary to $GITHUB_STEP_SUMMARY when it's set.
import {appendFileSync, readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {openChrome, sleep} from './chrome.mjs';

const [app = 'http://127.0.0.1:4321', site = 'http://127.0.0.1:4500/GoogleFindMyToolsWebUi/'] = process.argv.slice(2);
const axe = readFileSync(fileURLToPath(new URL('../../node_modules/axe-core/axe.min.js', import.meta.url)), 'utf8');
const pages = [
  ...['/', '/settings', '/firmware', '/tools', '/logs', '/auth'].map(path => ['app ' + path, new URL(path, app).href]),
  ['site', site],
];
const looks = [['light', 1440, 900], ['dark', 1440, 900], ['phone', 390, 844]];

const browser = await openChrome();
const found = new Map();
let serious = 0;
try {
  for (const [name, url] of pages) for (const [look, width, height] of looks) {
    const tab = await browser.open('about:blank', width, height, 1);
    const dark = look === 'dark';
    await tab.send('Emulation.setEmulatedMedia', {features: [{name: 'prefers-color-scheme', value: dark ? 'dark' : 'light'}]});
    await tab.send('Page.addScriptToEvaluateOnNewDocument', {source: `try{localStorage.setItem("gfmt-theme",${JSON.stringify(dark ? 'dark' : 'light')})}catch(e){}`});
    await tab.send('Page.navigate', {url});
    await tab.until('document.readyState==="complete"&&document.fonts.status==="loaded"', 30000);
    await sleep(1200);
    await tab.js(axe + ';1');
    const violations = await tab.js(`axe.run(document,{resultTypes:["violations"]}).then(r=>r.violations.map(v=>({id:v.id,impact:v.impact,help:v.help,nodes:v.nodes.map(n=>n.target.join(" ")).slice(0,6),count:v.nodes.length})))`);
    for (const v of violations) {
      const key = `${name}|${v.id}`;
      const seen = found.get(key) || {...v, page: name, looks: []};
      seen.looks.push(look);
      found.set(key, seen);
      if ((v.impact === 'serious' || v.impact === 'critical') && name === 'site') serious++;
    }
    console.log(`${violations.length ? (name === 'site' ? 'FAIL' : 'warn') : 'ok  '} ${name} (${look}): ${violations.map(v => `${v.id} x${v.count}`).join(', ') || 'no problems'}`);
    await tab.close();
  }
} finally { await browser.close(); }

const lines = [...found.values()].map(v => `- ${v.impact}: ${v.page}, ${v.help} (${v.id}, ${v.looks.join('/')}): ${v.nodes.join(' | ')}`);
console.log(lines.length ? '\n' + lines.join('\n') : '\nNo accessibility problems found');
if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY,
  `### Accessibility (axe-core)\n\n${lines.length ? lines.join('\n') : 'No problems on ' + pages.length + ' pages in ' + looks.length + ' looks.'}\n\n`);
if (serious) {
  console.log(`\n${serious} serious or critical problem(s) on the website`);
  process.exit(1);
}
