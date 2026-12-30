// Uses the web UI in a real browser the way a person does, with real clicks and typing, against
// the app in demo mode. The Python tests call the routes directly, so only this sees the scripts.
//
//   node scripts/ui/run.mjs [app, http://127.0.0.1:4321] [only tests with this in their name]
//
// A test also fails when the page logs an error or a request to the app comes back 4xx/5xx.
import {appendFileSync} from 'node:fs';
import {openChrome} from '../media/chrome.mjs';
import {pageFor} from './page.mjs';
import devices from './devices.mjs';
import endpoints from './endpoints.mjs';
import pages from './pages.mjs';

const [app = 'http://127.0.0.1:4321', only = ''] = process.argv.slice(2);
const tests = [...endpoints, ...devices, ...pages].filter(t => t.name.includes(only));
if (!tests.length) throw new Error(`no test has "${only}" in its name`);

const browser = await openChrome();
const results = [];
try {
  for (const {name, path, width = 1440, height = 900, run} of tests) {
    const began = Date.now();
    let problem = '';
    const page = await pageFor(browser, app, width, height);
    try {
      await page.goto(path);
      await run(page);
      const errors = await page.errors();
      if (errors.length) problem = 'the page logged: ' + errors.join(' | ');
    } catch (e) { problem = e.message; }
    await page.close();
    results.push({name, problem});
    console.log(`${problem ? 'FAIL' : 'ok  '} ${name} (${Date.now() - began} ms)${problem ? ': ' + problem : ''}`);
  }
} finally { await browser.close(); }

const failed = results.filter(r => r.problem);
const end = failed.length ? `${failed.length} of ${results.length} tests failed` : `All ${results.length} tests passed`;
console.log('\n' + end);
if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY,
  `### Web UI in a browser\n\n${end}\n\n${failed.map(r => `- ${r.name}: ${r.problem}`).join('\n')}\n\n`);
process.exit(failed.length ? 1 : 0);
