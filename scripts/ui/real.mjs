// What demo mode can't show: a signed-in account whose changes are saved, sent and flashed, and
// everything that can go wrong on the way. Runs against scripts/ui/fake_app.py, reset before each test.
import {equal, truthy} from './page.mjs';

const KEYS = '[data-canonic-id=real-keys]';
const ROW = '#device-real-keys';
const LAST = ROW + ' .endpoint-block:last-child ';
const HOOK = 'http://127.0.0.1:4322/__fake/hook';
const NASTY = `<!--<script>"'&</b>`;
const PINS = '#map .device-pin:not(.device-pin--dot)';
const EID = '1f2e3d4c5b6a79881f2e3d4c5b6a79881f2e3d4c';

const test = (name, path, run, more = {}) => ({name, path, run, ...more});
const has = (selector, text) => `!!document.querySelector(${JSON.stringify(selector)})?.textContent.includes(${JSON.stringify(text)})`;
const urls = page => page.values(ROW + ' .url-input-value');

async function add(page, url) {
  const before = await page.count(ROW + ' .endpoint-block');
  await page.click(ROW + ' .btn-add-endpoint');
  await page.until(`document.querySelectorAll("${ROW} .endpoint-block").length===${before + 1}`, 'the new endpoint');
  await page.type(LAST + '.url-input', url);
}
async function save(page) {
  await page.click(ROW + ' button[type=submit]');
  await page.until(`!!document.querySelector("${ROW} .save-toast")`, 'Saved');
}
async function locate(page) {
  await page.click(`${KEYS} [title="Locate this device now"]`);
}
async function located(page) {
  await locate(page);
  await page.until(`!!document.querySelector('${KEYS} .ping-row')`, 'the location');
  await page.until(`document.querySelectorAll("${PINS}").length===1`, 'the pin');
}
async function manage(page) {
  if (!await page.js(`document.querySelector('${KEYS} .device-manage').open`)) await page.click(`${KEYS} .device-manage > summary`);
}

// A board on a USB port, and an esptool that only remembers what it was given to write
const BOARD = (chip = 'ESP32') => `(() => {
  const port = new EventTarget();
  Object.assign(port, {
    log: [], readable: null,
    async open() { port.log.push("open"); port.readable = new ReadableStream({start(c) { c.enqueue(new TextEncoder().encode("boot ok\\n")); }}); },
    async close() { port.log.push("close"); port.readable = null; },
    async setSignals(s) { port.log.push(s); },
    getInfo: () => ({}),
  });
  const serial = new EventTarget();
  Object.assign(serial, {getPorts: async () => [port], requestPort: async () => port});
  Object.defineProperty(navigator, "serial", {value: serial, configurable: true});
  window.__board = {port, chip: ${JSON.stringify(chip)}, written: []};
  const esptool = "data:text/javascript," + encodeURIComponent(\`
    export class Transport { constructor(port) {} async disconnect() {} }
    export class ESPLoader {
      async main() { this.chip = {CHIP_NAME: window.__board.chip}; }
      async writeFlash({fileArray, reportProgress}) { window.__board.written.push(fileArray[0].data); reportProgress(0, 1, 1); }
    }\`);
  new MutationObserver((_, seen) => {
    if (!document.head) return;
    seen.disconnect();
    const map = document.createElement("script");
    map.type = "importmap";
    map.textContent = JSON.stringify({imports: {"https://unpkg.com/esptool-js@0.4.6/bundle.js": esptool}});
    document.head.prepend(map);
  }).observe(document, {childList: true, subtree: true});
})()`;
const flash = page => page.click('#flash-btn');
const built = {account: {build: {}}, before: BOARD()};

export default [
  // Locating
  test('locate: a found location gets a pin and coordinates, and is still there after a reload', '/', async page => {
    await located(page);
    truthy((await page.text(`${KEYS} .ping-row`)).includes('46.50000, 6.60000'), 'no coordinates');
    await page.reload();
    await page.until(`document.querySelectorAll("${PINS}").length===1`, 'the pin after the reload');
    equal(await page.count(`${KEYS} .ping-row`), 1, 'coordinates after the reload');
  }),
  test('locate: finding nothing keeps the last pin and coordinates', '/', async page => {
    await located(page);
    await page.fake('set', {locations: []});
    await locate(page);
    await page.until(has(KEYS, 'Nothing new'), 'the note');
    equal(await page.count(`${KEYS} .ping-row`), 1, 'coordinates');
    equal(await page.count(PINS), 1, 'pins');
  }),
  test('locate: a failure says why and keeps the last coordinates', '/', async page => {
    await located(page);
    await page.fake('set', {locate_error: 'no key for this one'});
    await locate(page);
    await page.until(has(KEYS, 'no key for this one'), 'the reason');
    equal(await page.count(`${KEYS} .ping-row`), 1, 'coordinates');
    equal(await page.count(PINS), 1, 'pins');
  }),
  test('locate: a device never located says so', '/', async page => {
    await page.fake('set', {locations: []});
    await locate(page);
    await page.until(has(KEYS, 'No location received yet'), 'the text');
  }),
  test('map: the newest reading without coordinates falls back to the one before', '/', async page => {
    await located(page);
    equal(await page.attr(PINS, 'title'), 'Keys', 'name on the pin');
    await page.click('.map-device[data-canonic-id=real-keys] .map-device-go');
    await page.until('!!document.querySelector(".leaflet-popup")', 'its popup');
  }, {account: {locations: [{is_semantic: true, semantic_name: 'Office'}, {latitude: 46.5, longitude: 6.6}]}}),

  // Live updates
  test('live: a location from the poller shows up without a reload', '/', async page => {
    await located(page);
    const message = {type: 'locate_result', canonic_id: 'real-keys', name: 'Keys', alias: null, source: 'poll'};
    await page.fake('broadcast', {channel: 'manager', message: {...message, locations: []}});
    await page.fake('broadcast', {channel: 'manager', message: {...message, canonic_id: 'real-bag', name: 'Bag',
      locations: [{latitude: 47, longitude: 8, time: 1800000000}]}});
    const go = id => `.map-device[data-canonic-id=${id}] .map-device-go`;
    await page.until(`!document.querySelector("${go('real-bag')}").disabled`, 'the new location');
    equal(await page.js(`document.querySelector("${go('real-keys')}").disabled`), false, 'the other one lost its location');
    await page.click(go('real-bag'));
    await page.until(has('.leaflet-popup', 'Bag'), 'its popup');
  }),

  // The device list
  test('list: Google failing is said on the page, and Try again brings the devices', '/', async page => {
    truthy((await page.text('#device-table')).includes('Google said no'), 'no reason');
    equal(await page.count('#map-loading'), 0, 'map still loading');
    await page.fake('set', {list_error: null});
    await page.click('#device-table .flash button');
    await page.until(`!!document.querySelector('${KEYS}')`, 'the devices');
  }, {account: {list_error: 'Google said no'}, ready: '#device-table .flash--error'}),
  test('list: an account without devices says so', '/', async page => {
    truthy((await page.text('#device-table')).includes('No devices found'), 'no text');
    equal(await page.count('#map-loading'), 0, 'map still loading');
  }, {account: {devices: []}, ready: '#device-table .device-grid'}),
  test('list: a removed device leaves the map', '/', async page => {
    await located(page);
    await page.fake('set', {devices: [{canonic_id: 'real-bag', name: 'Bag'}]});
    await page.click('[hx-post="/devices/refresh"]');
    await page.until(`!document.querySelector('${KEYS}')`, 'the new list');
    equal(await page.count('#map .device-pin'), 0, 'pins');
  }),
  test('list: hostile names are only ever text', '/', async page => {
    equal(await page.text(`${KEYS} .device-card-name`), NASTY, 'name');
    equal(await page.count('#map-loading'), 0, 'the map never got the list');
    await page.goto('/settings');
    await page.click(ROW + ' .btn-add-endpoint');
    await page.until(`!!document.querySelector("${ROW} .endpoint-block")`, 'the endpoint');
    equal(await page.attr(ROW + ' .endpoint-block', 'data-device-name'), NASTY, 'name in the form');
    truthy(await page.count('#device-real-bag'), 'the page ends early');
  }, {account: {devices: [{canonic_id: 'real-keys', name: NASTY}, {canonic_id: 'real-bag', name: 'Bag'}]}}),
  test('list: the table view stays after a reload and locates', '/', async page => {
    await page.click('[data-view=table]');
    await page.until('!!document.querySelector("#device-table table")', 'the table');
    await page.reload();
    equal(await page.count('#device-table table'), 1, 'table after the reload');
    await located(page);
  }),

  // Signed out
  test('signed out: settings and firmware point to the sign-in', '/settings', async page => {
    truthy((await page.text('main')).includes('needs a Google account'), 'not said');
    truthy(await page.count('main a[href="/auth"]'), 'no link');
    truthy(await page.count('nav a[href="/firmware"]'), 'no menu');
    await page.goto('/firmware');
    await page.goto('/auth');
    truthy((await page.text('#login-status')).includes('Not signed in'), 'status');
  }, {account: {signed_in: false}}),
  test('sign-in: when it finishes the banner goes and the new status is alive', '/auth', async page => {
    equal(await page.visible('#account-banner .auth-banner'), true, 'banner while signed out');
    await page.js('document.body.addEventListener("account-changed",()=>window.__changed=true)');
    await page.fake('set', {signed_in: true});
    await page.js('document.getElementById("signin-btn").click()');
    await page.until('!document.getElementById("provision-panel").hidden', 'the progress');
    for (let n = 0; n < 40 && !await page.js('window.__changed'); n++) { // until its socket is there to hear it
      await page.fake('broadcast', {channel: 'provision_manager', message: {type: 'provision', phase: 'done', percent: 100, message: 'Done'}});
    }
    equal(await page.js('window.__changed'), true, 'account-changed');
    await page.until('!!document.getElementById("account-banner")&&!document.querySelector("#account-banner .auth-banner")', 'the banner to go');
    await page.until(has('#login-status', 'Signed in'), 'the status');
    await page.until('!!document.querySelector("#login-status #queue-status")["htmx-internal-data"]', 'htmx to know the queue line');
  }, {account: {signed_in: false}, before: `(() => {
    // The real sign-in would install a browser
    const real = window.fetch;
    window.fetch = (url, ...rest) => String(url).includes("/auth/login") ?
      Promise.resolve(new Response(JSON.stringify({phase: "starting", percent: 1, message: "Starting", state: {phase: "starting", percent: 1, message: "Starting"}}),
        {headers: {"content-type": "application/json"}})) : real(url, ...rest);
  })()`}),

  // Forwarding settings
  test('settings: an endpoint is on disk after saving', '/settings', async page => {
    await add(page, HOOK + '?a=1');
    await page.type(ROW + ' input[name=display_name]', 'House keys');
    await save(page);
    await page.reload();
    equal(await urls(page), [HOOK + '?a=1'], 'endpoint');
    equal(await page.value(ROW + ' input[name=display_name]'), 'House keys', 'alias');
    await page.goto('/');
    equal(await page.text(`${KEYS} .device-card-alias`), 'House keys', 'alias on the card');
  }),
  test('settings: a new endpoint previews with the name of its device', '/settings', async page => {
    await add(page, HOOK + '?n={{device_name}}');
    await page.until(has(LAST + '.preview-block', 'Keys'), 'the name');
  }),
  test('settings: Send now sends it and keeps what is being typed', '/settings', async page => {
    await add(page, HOOK + '?saved={{latitude}}');
    await save(page);
    await page.type(LAST + '.endpoint-alias', 'not saved yet');
    await page.type(LAST + '.url-input', HOOK + '?other=1');
    await page.click(LAST + '.btn-send-now');
    await page.until(has(LAST + '.endpoint-status-slot', 'Last forward: ok'), 'the result');
    truthy((await page.text(LAST + '.endpoint-status-slot')).includes('without the unsaved changes'), 'not said that it sent the saved one');
    equal(await page.value(LAST + '.endpoint-alias'), 'not saved yet', 'alias');
    equal(await urls(page), [HOOK + '?other=1'], 'URL');
    equal(await page.attr(ROW, 'data-dirty'), '1', 'unsaved flag');
    const sent = await page.fake('sent');
    equal(sent.map(s => Object.keys(s.query)), [['saved']], 'sent');
    equal(Number(sent[0].query.saved), 46.5, 'latitude');
  }),
  test('settings: Send now never sends a different endpoint', '/settings', async page => {
    await add(page, HOOK + '?first=1');
    await add(page, HOOK + '?second=1');
    await save(page);
    // The first one is removed in YAML and not saved, so the second takes its place on the page
    await page.click(ROW + ' [hx-post$="/yaml/preview"]');
    await page.until(`!!document.querySelector("${ROW} .yaml-editor")`, 'the YAML');
    await page.js(`(()=>{const e=document.querySelector("${ROW} .yaml-editor");e.value=e.value.replace("first=1","unsaved=1")})()`);
    await page.click(ROW + ' [hx-post$="/form/preview"]');
    await page.until(`!!document.querySelector("${ROW} .btn-send-now")`, 'the form');
    await page.click(ROW + ' .endpoint-block:first-child .btn-send-now');
    await page.until(has(ROW + ' .endpoint-block:first-child .endpoint-status-slot', 'save the device first'), 'the refusal');
    equal(await page.fake('sent'), [], 'sent');
    await page.click(LAST + '.btn-send-now');
    await page.until(has(LAST + '.endpoint-status-slot', 'Last forward: ok'), 'the result');
    equal((await page.fake('sent')).map(s => Object.keys(s.query)), [['second']], 'sent');
  }),
  test('settings: YAML is saved and read back by the form', '/settings', async page => {
    await add(page, HOOK + '?a=1');
    await save(page);
    await page.click(ROW + ' [hx-post$="/yaml/preview"]');
    await page.until(`!!document.querySelector("${ROW} .yaml-editor")`, 'the YAML');
    await page.js(`(()=>{const e=document.querySelector("${ROW} .yaml-editor");e.value=e.value.replace("a=1","b=2")})()`);
    await page.click(ROW + ' button[type=submit]');
    await page.until(`!document.querySelector("${ROW} .yaml-editor")||${has(ROW, 'Saved')}`, 'the save');
    await page.reload();
    equal(await urls(page), [HOOK + '?b=2'], 'endpoint');
  }),
  test('settings: clicking anything inside Remove removes', '/settings', async page => {
    await add(page, HOOK);
    await page.js(`document.querySelector("${LAST}.btn-remove").innerHTML="<b>Remove</b>"`);
    await page.click(LAST + '.btn-remove b');
    equal(await page.count(ROW + ' .endpoint-block'), 0, 'endpoints');
  }),
  test('settings: Google failing is said on the page', '/settings', async page => {
    truthy((await page.text('body')).includes('Google said no'), 'no reason');
  }, {account: {list_error: 'Google said no'}}),

  // Failed requests
  test('errors: a refused save shows the reason and keeps the form', '/settings', async page => {
    await add(page, HOOK + '?a=1');
    await page.fake('set', {fail: {'/settings/devices/real-keys': [503, 'text/plain', 'devices.yaml is unreadable']}});
    await page.click(ROW + ' button[type=submit]');
    await page.until(has('#request-error[role=alert]', 'devices.yaml is unreadable'), 'the message');
    await page.failed('503');
    equal(await urls(page), [HOOK + '?a=1'], 'what was typed');
    await page.fake('set', {fail: {}});
    await save(page);
    equal(await page.count('#request-error'), 0, 'message after it worked');
  }),
  test('errors: the list request failing replaces Loading', '/', async page => {
    await page.failed('500');
    truthy(!(await page.text('#device-table')).includes('Loading'), 'still Loading');
    equal(await page.count('#map-loading'), 0, 'map still loading');
    truthy(!(await page.text('#request-error')).includes('<h1>'), 'the raw page is shown');
    await page.click('#request-error button');
    equal(await page.count('#request-error'), 0, 'message after dismissing it');
  }, {account: {fail: {'/devices/table': [500, 'text/html', '<h1>Internal</h1>']}}, ready: '#request-error'}),
  test('errors: no connection is said', '/', async page => {
    await page.offline(true);
    await locate(page);
    await page.until(has('#request-error', 'No answer from the app'), 'the message');
    await page.failed('no answer');
    await page.offline(false);
    await located(page);
    equal(await page.count('#request-error'), 0, 'message after it worked');
  }),

  // Manage
  test('manage: renaming changes the card', '/', async page => {
    await manage(page);
    await page.type(`${KEYS} [hx-post$="/rename"] input[name=name]`, 'Bike keys');
    await page.click(`${KEYS} [hx-post$="/rename"] button`);
    await page.until(has(`${KEYS} .device-card-name`, 'Bike keys'), 'the new name');
    truthy(await page.count('.flash--ok'), 'no notice');
  }),
  test('manage: lost mode goes on and off', '/', async page => {
    for (const [on, label] of [[true, 'off'], [false, 'on']]) {
      await manage(page);
      await page.click(`${KEYS} [hx-post$="/lost-mode"] button`);
      await page.until(has(`${KEYS} [hx-post$="/lost-mode"] button`, 'Turn lost mode ' + label), 'the change');
      equal((await page.fake('calls')).at(-1).slice(0, 3), ['set_lost_mode', 'real-keys', on], 'asked of Google');
    }
  }),
  test('manage: removing needs the name, then takes the device off the page', '/', async page => {
    await located(page);
    await manage(page);
    await page.type(`${KEYS} input[name=confirm_name]`, 'Wrong');
    await page.click(`${KEYS} [hx-post$="/delete"] button`);
    await page.until('!!document.querySelector(".flash--error")', 'the refusal');
    await manage(page);
    await page.type(`${KEYS} input[name=confirm_name]`, 'Keys');
    await page.click(`${KEYS} [hx-post$="/delete"] button`);
    await page.until(`!!document.querySelector(".flash--ok")&&!document.querySelector('${KEYS}')`, 'it to go');
    equal(await page.count('#map .device-pin'), 0, 'pins');
  }),
  test('manage: a refusal from Google is shown', '/', async page => {
    await manage(page);
    await page.click(`${KEYS} [hx-post$="/lost-mode"] button`);
    await page.until(has('.flash--error', 'quota used up'), 'the reason');
  }, {account: {google_error: 'quota used up'}}),

  // Firmware
  test('firmware: a build that is refused says why', '/firmware', async page => {
    await page.js(`document.getElementById("eid_hex").value="${EID}"`);
    for (const [answer, text] of [
      [[422, 'application/json', '{"detail":[{"loc":["body","tx_power_dbm"],"msg":"not a number"}]}'], 'tx_power_dbm: not a number'],
      [[500, 'text/plain', 'Internal Server Error'], 'error (500)'],
      [[200, 'application/json', '{"error":"no space left"}'], 'no space left'],
    ]) {
      await page.fake('set', {fail: {'/firmware/build/start': answer}});
      await page.js('document.getElementById("firmware-build-form").requestSubmit()');
      await page.until(`[...document.querySelectorAll(".form-error")].some(e=>e.checkVisibility()&&e.textContent.includes(${JSON.stringify(text)}))`, text);
    }
  }),
  test('firmware: flashing writes the built file and resets the board', '/firmware', async page => {
    await flash(page);
    await page.until(has('#firmware-flash-note', 'Flashed and rebooted'), 'the end');
    equal(await page.js('__board.written'), ['\u00e9firmware'], 'written');
    truthy(await page.js('__board.port.log.some(s=>s.requestToSend===true)'), 'no reset');
    await page.until('document.body.textContent.includes("boot ok")', 'the boot log');
  }, built),
  test('firmware: a build that is gone is never written to the board', '/firmware', async page => {
    await page.fake('set', {fail: {'/firmware/build/download': [404, 'application/json', '{"detail":"No completed build"}']}});
    await flash(page);
    await page.until(has('#firmware-flash-note', 'Nothing was written'), 'the reason');
    equal(await page.js('__board.written'), [], 'written');
  }, built),
  test('firmware: the wrong chip is refused', '/firmware', async page => {
    await flash(page);
    await page.until(has('#firmware-flash-note', 'Chip mismatch'), 'the reason');
    equal(await page.js('__board.written'), [], 'written');
  }, {...built, before: BOARD('ESP32-C3')}),

  // Plain HTTP under a host name, where browsers offer no clipboard
  test('plain HTTP: the plus code is still copied', '/', async page => {
    await page.goto('http://gfmt.test:4322/');
    equal(await page.js('typeof navigator.clipboard'), 'undefined', 'clipboard');
    await located(page);
    await page.click(`${KEYS} .map-menu-wrap summary`);
    await page.click(`${KEYS} .map-menu-copy`);
    await page.until(`!!document.querySelector('${KEYS} .map-menu-copy.copied')`, 'the tick');
    equal(await page.js('window.__copied'), await page.attr(`${KEYS} .map-menu-copy`, 'data-copy'), 'copied');
  }, {before: 'document.addEventListener("copy",()=>{window.__copied=getSelection().toString()||document.activeElement.value})'}),

  // Keyboard
  test('keyboard: a column is sorted with Enter', '/logs', async page => {
    await page.js('document.querySelector("#log-table th[data-col=source]").focus()');
    equal(await page.js('document.activeElement.dataset.col'), 'source', 'focus');
    await page.press('Enter', 13);
    equal(await page.attr('#log-table th[data-col=source]', 'aria-sort'), 'ascending', 'first');
    await page.press(' ', 32);
    equal(await page.attr('#log-table th[data-col=source]', 'aria-sort'), 'descending', 'second');
  }),
  test('keyboard: a card is moved with the arrows and stays there', '/', async page => {
    const order = () => page.js('[...document.querySelectorAll(".device-card")].map(c=>c.dataset.canonicId)');
    const [first, second, third] = await order();
    await page.js(`document.querySelector('[data-canonic-id="${first}"] .card-drag-handle').focus()`);
    await page.press('ArrowRight', 39);
    equal(await order(), [second, first, third], 'order');
    await page.press('ArrowRight', 39);
    equal(await order(), [second, third, first], 'order after the second press');
    await page.reload();
    equal(await order(), [second, third, first], 'order after the reload');
  }),

  test('logs: sorting still works after Back', '/logs', async page => {
    await page.type('#log-search', 'zzzz-nothing');
    await page.until('location.search.includes("zzzz-nothing")', 'the search');
    await page.js('window.__old=true;history.back()');
    await page.until('!location.search.includes("zzzz")&&document.readyState==="complete"&&!!document.querySelector("#log-table table[data-tables-init]")', 'the list');
    await page.click('#log-table th[data-col=source]');
    equal(await page.attr('#log-table th[data-col=source]', 'aria-sort'), 'ascending', 'sorted');
    equal(await page.count('#log-table th[data-col=source] .sort-indicator'), 1, 'arrows');
  }),
];
