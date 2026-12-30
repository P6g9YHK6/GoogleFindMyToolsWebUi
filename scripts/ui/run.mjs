// Uses the web UI in a real browser the way a person does, with real clicks and typing, against
// the app in demo mode. The Python tests call the routes directly, so only this sees the scripts.
//
//   node scripts/ui/run.mjs [app, http://127.0.0.1:4321] [only tests with this in their name]
//   node scripts/ui/run.mjs --real [app, http://127.0.0.1:4322] [only tests with this in their name]
//
// --real runs what demo mode can't show (real.mjs) against scripts/ui/fake_app.py instead.
// A test also fails when the page logs an error or a request to the app comes back 4xx/5xx.
import {appendFileSync} from 'node:fs';
import {openChrome} from '../media/chrome.mjs';
import {pageFor} from './page.mjs';
import devices from './devices.mjs';
import endpoints from './endpoints.mjs';
import pages from './pages.mjs';
import real from './real.mjs';

const args = process.argv.slice(2);
const isReal = args[0] === '--real';
const [app = `http://127.0.0.1:${isReal ? 4322 : 4321}`, only = ''] = isReal ? args.slice(1) : args;
const tests = (isReal ? real : [...endpoints, ...devices, ...pages]).filter(t => t.name.includes(only));
if (!tests.length) throw new Error(`no test has "${only}" in its name`);

// gfmt.test: the app under a name that is neither HTTPS nor localhost, as on most home networks
const browser = await openChrome(['--host-resolver-rules=MAP gfmt.test 127.0.0.1']);
const results = [];
try {
  for (const {name, path, width = 1440, height = 900, account, ready, before, run} of tests) {
    const began = Date.now();
    let problem = '';
    const page = await pageFor(browser, app, width, height);
    try {
      if (isReal) await page.fake('reset', account);
      if (before) await page.before(before);
      await page.goto(path, ready);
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
  `### Web UI in a browser${isReal ? ', with an account' : ''}\n\n${end}\n\n${failed.map(r => `- ${r.name}: ${r.problem}`).join('\n')}\n\n`);
process.exit(failed.length ? 1 : 0);
