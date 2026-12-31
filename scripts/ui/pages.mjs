// Every page opens cleanly, on a desktop and on a phone, plus Logs, Tools, Firmware, Config and
// what all of them share.
import {equal, truthy} from './page.mjs';

const PAGES = ['/', '/settings', '/firmware', '/tools', '/logs', '/auth'];
const test = (name, path, run, more = {}) => ({name, path, run, ...more});

async function sound(page) {
  const problems = await page.js(`(()=>{
    const ids=[...document.querySelectorAll("[id]")].map(e=>e.id),out=[];
    for(const id of new Set(ids))if(ids.filter(i=>i===id).length>1)out.push("id "+id+" is used twice");
    for(const u of document.querySelectorAll("use"))if(!document.querySelector(u.getAttribute("href")))out.push("no icon "+u.getAttribute("href"));
    for(const a of ["aria-controls","aria-labelledby","aria-describedby","for"])
      for(const e of document.querySelectorAll("["+a+"]"))for(const id of e.getAttribute(a).split(" "))if(!document.getElementById(id))out.push(a+" points to a missing "+id);
    for(const i of document.images)if(i.src.startsWith(location.origin)&&i.complete&&!i.naturalWidth)out.push("broken image "+i.src);
    if(/\\{\\{ ?row|\\{%|Undefined|Traceback/.test(document.body.innerText))out.push("template leftovers on the page");
    return out;})()`);
  equal(problems, [], 'problems');
}

export default [
  ...PAGES.map(path => test(`pages: ${path} is sound`, path, sound)),
  ...PAGES.map(path => test(`pages: ${path} fits a phone`, path, async page => {
    const [need, have] = await page.js('[document.documentElement.scrollWidth,innerWidth]');
    truthy(need <= have, `it's ${need} wide on a ${have} screen`);
  }, {width: 390, height: 844})),
  test('pages: every menu link opens its page', '/', async page => {
    const links = await page.js('[...document.querySelectorAll(".sidebar nav a")].map(a=>a.getAttribute("href"))');
    equal([...links].sort(), [...PAGES].sort(), 'links');
    for (const link of links) {
      await page.click(`.sidebar nav a[href="${link}"]`);
      await page.until(`location.pathname===${JSON.stringify(link)}&&document.readyState==="complete"`, link);
      equal(await page.attr('.sidebar nav a.active', 'href'), link, 'marked as open');
    }
  }),
  test('pages: a theme stays after a reload', '/tools', async page => {
    for (const theme of ['dark', 'light']) {
      await page.click(`.sidebar [data-theme-choice=${theme}]`);
      await page.reload();
      equal(await page.attr('html', 'data-theme'), theme, 'theme');
    }
    await page.click('.sidebar [data-theme-choice=system]');
    await page.reload();
    equal(await page.attr('html', 'data-theme'), null, 'theme on Auto');
  }),
  test('pages: the phone menu opens and closes', '/tools', async page => {
    equal(await page.visible('.drawer nav'), false, 'open at first');
    await page.click('#drawer-open');
    await page.until('document.querySelector(".drawer nav").checkVisibility({visibilityProperty:true})', 'the menu');
    await new Promise(r => setTimeout(r, 400));
    await page.click('#drawer-close');
    await page.until('!document.getElementById("drawer-backdrop").classList.contains("open")', 'it to close');
  }, {width: 390, height: 844}),
  test('pages: the no password warning stays dismissed', '/tools', async page => {
    equal(await page.visible('#auth-banner'), true, 'shown');
    await page.click('#auth-banner-dismiss');
    equal(await page.visible('#auth-banner'), false, 'still shown');
    await page.reload();
    equal(await page.visible('#auth-banner'), false, 'back after the reload');
  }),
  test('logs: searching filters as you type', '/logs', async page => {
    await page.type('#log-search', 'zzzz-nothing');
    await page.until('document.querySelector("#log-table").textContent.includes("No log entries match")', 'no matches');
    await page.until('location.search.includes("zzzz-nothing")', 'it in the address');
    equal(await page.js('location.pathname'), '/logs', 'address');
    await page.reload();
    equal(await page.value('#log-search'), 'zzzz-nothing', 'after the reload');
  }),
  test('logs: the type filter works', '/logs', async page => {
    truthy(await page.count('#log-table tbody tr') > 1, 'no entries in the demo');
    await page.js('document.querySelector("#log-table table").dataset.old="1"');
    await page.choose('select[name=type]', 'forwarding');
    await page.until('!!document.querySelector("#log-table table:not([data-old])")', 'the filtered list');
    equal(await page.js('[...new Set([...document.querySelectorAll("#log-table tbody tr")].map(r=>r.cells[1].textContent.trim()))]'), ['Forwarding'], 'types');
  }),
  test('logs: a hidden column stays hidden through a search', '/logs', async page => {
    await page.click('.columns-menu summary');
    await page.click('.columns-menu input[data-col=source]');
    await page.js('document.querySelector("#log-table table").dataset.old="1"');
    await page.choose('select[name=type]', 'forwarding');
    await page.until('!!document.querySelector("#log-table table[data-tables-init]:not([data-old])")', 'the filtered list');
    equal(await page.visible('th[data-col=source]'), false, 'back');
  }),
  test('tools: the tracker picker loads and Check answers', '/tools', async page => {
    await page.until('document.querySelectorAll("select[name=canonic_id] option").length>0', 'the trackers');
    await page.click('[hx-post="/tools/key-check"] button');
    await page.until('/\\S/.test(document.getElementById("key-result").textContent)', 'an answer');
  }),
  test('tools: looking up an EID answers', '/tools', async page => {
    await page.type('input[name=eid]', '1f2e3d4c5b6a79881f2e3d4c5b6a79881f2e3d4c');
    await page.click('[hx-post="/tools/eid-lookup"] button');
    await page.until('/\\S/.test(document.getElementById("eid-result").textContent)', 'an answer');
  }),
  test('firmware: every identity preset fills in the form', '/firmware', async page => {
    if (!await page.visible('#key-pane-new')) await page.click('#key-tab-new');
    const presets = await page.js('JSON.parse(document.getElementById("identity-presets-data").textContent)');
    truthy(Object.keys(presets).length, 'no presets');
    for (const key of Object.keys(presets)) {
      await page.click(`label:has(input[name=identity_preset][value="${key}"])`);
      equal(await page.js('document.querySelector("input[name=identity_preset]:checked").value'), key, 'picked');
      truthy(await page.value('#manufacturer_name') || await page.value('#model_name'), key + ' left the form empty');
    }
  }),
  test('firmware: every flash preset stays picked', '/firmware', async page => {
    const presets = await page.js('Object.keys(JSON.parse(document.getElementById("flash-presets-data").textContent))');
    truthy(presets.length, 'no presets');
    for (const key of presets) {
      await page.click(`label:has(input[name=flash_preset][value="${key}"])`);
      equal(await page.js('document.querySelector("input[name=flash_preset]:checked").value'), key, 'picked');
      truthy(await page.text('#flash-summary'), 'no summary');
    }
  }),
  test('firmware: the key tabs switch', '/firmware', async page => {
    for (const [on, off] of [['existing', 'new'], ['new', 'existing']]) {
      await page.click('#key-tab-' + on);
      equal([await page.visible('#key-pane-' + on), await page.visible('#key-pane-' + off)], [true, false], on);
    }
  }),
  test('config: a semantic place is added and removed', '/auth', async page => {
    const rows = () => page.count('[data-kv=semantic-map] tr');
    const before = await rows();
    await page.click('#semantic-map-add');
    equal(await rows(), before + 1, 'rows after Add');
    await page.click('[data-kv=semantic-map] tr:last-child .btn-remove-row');
    equal(await rows(), before, 'rows after Remove');
  }),
  test('config: the save bar only comes up after a change', '/auth', async page => {
    equal(await page.visible('.settings-savebar'), false, 'bar before a change');
    const before = await page.value('[name=general_outage_hours]');
    await page.type('[name=general_outage_hours]', '7');
    equal(await page.visible('.settings-savebar'), true, 'bar after a change');
    truthy((await page.text('.settings-changes')).startsWith('1 unsaved change'), await page.text('.settings-changes'));
    equal(await page.count('.settings-nav a.is-changed'), 1, 'section marked');
    await page.type('[name=general_outage_hours]', before);
    equal(await page.visible('.settings-savebar'), false, 'bar after undoing it');
  }),
  test('config: saving answers', '/auth', async page => {
    await page.type('[name=general_outage_hours]', '3');
    await page.click('.settings-savebar button[type=submit]');
    await page.until('!!document.querySelector(".setting-status")', 'an answer');
    truthy((await page.text('.setting-status')).startsWith('Saved'), await page.text('.setting-status'));
  }),
  test('config: YAML and back, and a mistake in it is refused', '/auth', async page => {
    await page.click('.view-switch-btn[data-view=yaml]');
    await page.until('!!document.querySelector(".yaml-editor")', 'the YAML');
    equal(await page.js('document.querySelector(".yaml-save").disabled'), true, 'Save before an edit');
    await page.type('.yaml-editor', 'no_such_setting: 1');
    await page.click('.app-settings-editor button[type=submit]');
    await page.until('!!document.querySelector(".app-settings-editor .form-error")', 'the error');
    equal(await page.value('.yaml-editor'), 'no_such_setting: 1', 'kept');
    await page.click('.view-switch-btn[data-view=form]');
    await page.until('!!document.querySelector(".settings-form")', 'the form');
  }),
  test('config: each account card saves its own settings', '/auth', async page => {
    for (const [card, field] of [['google', 'gfmt_browser_idle_timeout_s'], ['apple', 'apple_anisette_url']]) {
      equal(await page.visible(`#${card}-settings [name=${field}]`), false, card + ' settings open at first');
      await page.click(`#${card}-settings summary`);
      equal(await page.visible(`#${card}-settings [name=${field}]`), true, card + ' settings');
      await page.click(`#${card}-settings button[type=submit]`);
      await page.until(`!!document.querySelector("#${card}-settings .setting-status")`, 'an answer');
      truthy((await page.text(`#${card}-settings .setting-status`)).startsWith('Saved'), 'not saved');
      equal(await page.visible(`#${card}-settings [name=${field}]`), true, card + ' settings still open');
    }
    equal(await page.js('[...document.querySelectorAll(".settings-nav [data-group=app] a")].map(a=>a.textContent).filter(t=>/Google|Apple|browser/.test(t))'), [], 'left under App settings');
  }),
  test('config: saving YAML keeps the account cards', '/auth', async page => {
    await page.click('.view-switch-btn[data-view=yaml]');
    await page.until('!!document.querySelector(".yaml-editor")', 'the YAML');
    await page.js('const e=document.querySelector(".yaml-editor");e.value+="\\n";e.dispatchEvent(new Event("input",{bubbles:true}))');
    await page.click('.app-settings-editor button[type=submit]');
    await page.until('!!document.querySelector(".settings-form")', 'the form');
    equal([await page.count('#google-settings'), await page.count('#apple-settings'), await page.count('.app-settings-editor .account-settings')], [1, 1, 0], 'cards');
  }),
  // The demo refuses to sign in, so its poll answers are made up here: one still busy, then an error
  test('config: the demo buttons stay off whatever the sign-in state says', '/auth', async page => {
    await page.until('document.getElementById("provision-message").textContent==="Stopped"', 'the last state', 12000);
    equal(await page.js('["signin-btn","clear-btn"].map(id=>document.getElementById(id).disabled)'), [true, true], 'disabled');
  }, {before: `(() => {
    const real = window.fetch, states = [{phase: "starting", percent: 5, message: "Starting"}, {phase: "error", percent: 0, message: "Stopped"}];
    window.fetch = (url, ...rest) => String(url) !== "/auth/login/poll" ? real(url, ...rest) :
      Promise.resolve(new Response(JSON.stringify(states.length > 1 ? states.shift() : states[0]), {headers: {"content-type": "application/json"}}));
  })()`}),
];
