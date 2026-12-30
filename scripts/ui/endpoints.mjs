// Forwarding Settings: everything endpoint_fields.js does to a form before it's posted.
import {equal, truthy} from './page.mjs';

const EMPTY = '#device-demo-schrodingers-backpack';
const ONE = '#device-demo-the-decoy-keys';
const JSON_BODY = '#device-demo-fmdn-test-tag';
const LAST = ' .endpoint-block:last-child ';

async function add(page, row) {
  const before = await page.count(row + ' .endpoint-block');
  await page.click(row + ' .btn-add-endpoint');
  await page.until(`document.querySelectorAll(${JSON.stringify(row + ' .endpoint-block')}).length===${before + 1}`, 'the new endpoint');
}
async function save(page, row) {
  await page.click(row + ' button[type=submit]');
  await page.until(`!!document.querySelector(${JSON.stringify(row + ' .save-toast')})`, 'Saved');
}
const urls = (page, row) => page.values(row + ' .url-input-value');
const test = (name, run, path = '/settings') => ({name: 'endpoints: ' + name, path, run});

export default [
  test('the first one on a device is saved', async page => {
    await add(page, EMPTY);
    await page.type(EMPTY + ' .url-input', 'https://example.invalid/first');
    await save(page, EMPTY);
    equal(await urls(page, EMPTY), ['https://example.invalid/first'], 'saved');
    equal(await page.count(EMPTY + ' .endpoint-block--new'), 0, 'still marked as new');
  }),
  test('a second one is saved next to the first', async page => {
    const [first] = await urls(page, ONE);
    await add(page, ONE);
    await page.type(ONE + LAST + '.url-input', 'https://example.invalid/second');
    await save(page, ONE);
    equal(await urls(page, ONE), [first, 'https://example.invalid/second'], 'saved');
  }),
  test('several added at once stay apart', async page => {
    for (const n of [1, 2, 3]) {
      await add(page, EMPTY);
      await page.type(EMPTY + LAST + '.url-input', 'https://example.invalid/' + n);
      await page.type(EMPTY + LAST + '.endpoint-alias', 'Alias ' + n);
    }
    await save(page, EMPTY);
    equal(await urls(page, EMPTY), [1, 2, 3].map(n => 'https://example.invalid/' + n), 'URLs');
    equal(await page.values(EMPTY + ' .endpoint-alias'), ['Alias 1', 'Alias 2', 'Alias 3'], 'aliases');
  }),
  test('nothing in a new one keeps its placeholder id', async page => {
    await add(page, EMPTY);
    equal(await page.js(`document.querySelector("${EMPTY} .endpoint-block").outerHTML.includes("__NEW__")`), false, '__NEW__ left');
  }),
  test('one without a URL is dropped on save', async page => {
    await add(page, EMPTY);
    await page.type(EMPTY + ' .url-input', '');
    await save(page, EMPTY);
    equal(await page.count(EMPTY + ' .endpoint-block'), 0, 'endpoints');
  }),
  test('a removed one is gone after saving', async page => {
    await page.click(ONE + ' .btn-remove');
    await save(page, ONE);
    equal(await page.count(ONE + ' .endpoint-block'), 0, 'endpoints');
  }),
  test('removing the first keeps the one just added', async page => {
    await add(page, ONE);
    await page.type(ONE + LAST + '.url-input', 'https://example.invalid/kept');
    await page.click(ONE + ' .endpoint-block:first-child .btn-remove');
    await save(page, ONE);
    equal(await urls(page, ONE), ['https://example.invalid/kept'], 'saved');
  }),
  test('an MQTT one is saved as MQTT', async page => {
    await add(page, EMPTY);
    await page.choose(EMPTY + ' .transport-select', 'mqtt');
    equal(await page.visible(EMPTY + ' select[name$="-mqtt_qos"]'), true, 'QoS shown');
    equal(await page.visible(EMPTY + ' .method-select'), false, 'HTTP method shown');
    await page.type(EMPTY + ' .url-input', 'mqtt://user:secret@broker.invalid:1883/gfmt/x');
    truthy(!(await page.text(EMPTY + ' .preview-block')).includes('secret'), 'the preview shows the broker password');
    await page.choose(EMPTY + ' select[name$="-mqtt_qos"]', '2');
    await save(page, EMPTY);
    equal(await page.value(EMPTY + ' .transport-select'), 'mqtt', 'type');
    equal(await page.value(EMPTY + ' select[name$="-mqtt_qos"]'), '2', 'QoS');
    equal(await urls(page, EMPTY), ['mqtt://user:secret@broker.invalid:1883/gfmt/x'], 'URL');
  }),
  test('every preset fills in its URL', async page => {
    await add(page, EMPTY);
    const presets = await page.js(`JSON.parse(document.getElementById("presets-data").textContent)`);
    for (const [key, preset] of Object.entries(presets)) {
      await page.choose(EMPTY + ' .preset-select', key);
      equal(await page.value(EMPTY + ' .url-input-value'), preset.url || '', key + ' URL');
      equal(await page.value(EMPTY + ' .transport-select'), preset.transport || 'http', key + ' type');
      equal(await page.values(EMPTY + ' .kv-key'), Object.keys(preset.headers || {}), key + ' headers');
    }
  }),
  test('header rows are added, saved and removed', async page => {
    await page.click(ONE + ' .btn-add[data-target=header]');
    await page.type(ONE + ' .kv-key', 'X-Token');
    await page.type(ONE + ' .kv-value', 'abc');
    await save(page, ONE);
    equal([await page.values(ONE + ' .kv-key'), await page.values(ONE + ' .kv-value')], [['X-Token'], ['abc']], 'saved header');
    await page.click(ONE + ' .btn-remove-row');
    equal(await page.count(ONE + ' .kv-key'), 0, 'rows after Remove');
    await save(page, ONE);
    equal(await page.count(ONE + ' .kv-key'), 0, 'rows after saving');
  }),
  test('a header row on a new one is saved with it', async page => {
    await add(page, EMPTY);
    await page.type(EMPTY + ' .url-input', 'https://example.invalid/h');
    await page.click(EMPTY + ' .btn-add[data-target=header]');
    await page.type(EMPTY + ' tr:last-child .kv-key', 'X-New');
    await page.type(EMPTY + ' tr:last-child .kv-value', '1');
    await save(page, EMPTY);
    truthy((await page.values(EMPTY + ' .kv-key')).includes('X-New'), 'the header is gone');
  }),
  test('Enter in the URL does not split it', async page => {
    await page.type(ONE + ' .url-input', 'https://example.invalid/a');
    await page.press('Enter', 13);
    equal(await page.js(`document.querySelector("${ONE} .url-input").innerText.includes("\\n")`), false, 'line break');
    equal(await urls(page, ONE), ['https://example.invalid/a'], 'URL');
  }),
  test('variables go in where the cursor is', async page => {
    await page.type(ONE + ' .url-input', 'https://example.invalid/?lat=');
    await page.js(`document.querySelectorAll("${ONE} .var-list details").forEach(d=>d.open=true)`);
    await page.click(ONE + ' .var-row[data-var=latitude]');
    equal(await urls(page, ONE), ['https://example.invalid/?lat={{latitude}}'], 'URL');
    truthy(!(await page.text(ONE + ' .preview-block')).includes('{{latitude}}'), 'the preview does not fill the variable in');
  }),
  test('an unknown variable is marked in the preview', async page => {
    await page.type(ONE + ' .url-input', 'https://example.invalid/{{nonsense}}');
    equal(await page.text(ONE + ' .preview-block .tok-unresolved'), '{{nonsense}}', 'marked');
  }),
  test('the variable filter narrows the list', async page => {
    await page.type(ONE + ' .var-filter', 'latitude');
    const shown = await page.js(`[...document.querySelectorAll("${ONE} .var-row")].filter(e=>!e.hidden).map(e=>e.dataset.var)`);
    truthy(shown.length && shown.length < 8 && shown.includes('latitude'), 'shown: ' + shown);
    await page.type(ONE + ' .var-filter', 'zzzz');
    equal(await page.visible(ONE + ' .var-empty'), true, 'nothing found');
    equal(await page.visible(ONE + ' .unsaved-banner'), false, 'filtering counts as an edit');
  }),
  test('a body converts between JSON and form', async page => {
    await page.choose(JSON_BODY + ' .body-type-select', 'form');
    equal(await page.value(JSON_BODY + ' .body-textarea'), 'lat={{latitude}}\nlon={{longitude}}\nts={{google_timestamp}}', 'as form');
    equal(await page.values(JSON_BODY + ' .kv-value'), ['application/x-www-form-urlencoded'], 'content type');
    await page.choose(JSON_BODY + ' .body-type-select', 'json');
    equal(await page.value(JSON_BODY + ' .body-textarea'), '{"lat": {{latitude}}, "lon": {{longitude}}, "ts": {{google_timestamp}}}', 'back as JSON');
    await page.choose(JSON_BODY + ' .body-type-select', 'none');
    equal(await page.visible(JSON_BODY + ' .body-textarea'), false, 'body shown for None');
  }),
  test('How often sets the schedule', async page => {
    const cron = await page.js(`[...document.querySelectorAll("${ONE} .cron-preset option")].map(o=>o.value).find(v=>v&&v!==document.querySelector("${ONE} .cron-raw").value)`);
    await page.choose(ONE + ' .cron-preset', cron);
    equal(await page.value(ONE + ' .cron-raw'), cron, 'cron');
    await save(page, ONE);
    equal([await page.value(ONE + ' .cron-raw'), await page.value(ONE + ' .cron-preset')], [cron, cron], 'saved');
  }),
  test('a custom schedule previews on a new one', async page => {
    await add(page, EMPTY);
    await page.click(EMPTY + ' .cron-advanced summary');
    const before = await page.text(EMPTY + ' .cron-preview-slot');
    await page.type(EMPTY + ' .cron-raw', '7 3 1 1 *');
    await page.until(`document.querySelector("${EMPTY} .cron-preview-slot").textContent.trim().replace(/\\s+/g," ")!==${JSON.stringify(before)}`, 'a new preview');
    equal(await page.value(EMPTY + ' .cron-preset'), '', 'How often is Custom');
  }),
  test('a schedule previews on its own device', async page => {
    const previews = () => page.texts('.cron-preview-slot');
    const before = await previews();
    const mine = await page.js(`[...document.querySelectorAll(".cron-preview-slot")].findIndex(e=>e.closest("${JSON_BODY}"))`);
    truthy(mine > 0, 'needs a device that is not the first');
    await page.js(`document.querySelector("${JSON_BODY} .cron-advanced").open=true`);
    await page.type(JSON_BODY + ' .cron-raw', '7 3 1 1 *');
    await page.until(`[...document.querySelectorAll(".cron-preview-slot")].map(e=>e.textContent.trim().replace(/\\s+/g," ")).join()!==${JSON.stringify(before.join())}`, 'a new preview');
    equal((await previews()).map((text, i) => text === before[i] ? null : i).filter(i => i !== null), [mine], 'previews that changed');
  }),
  test('a wrong schedule is refused and nothing typed is lost', async page => {
    await page.type(ONE + ' .endpoint-alias', 'Still here');
    await page.click(ONE + ' .cron-advanced summary');
    await page.type(ONE + ' .cron-raw', 'nonsense');
    await page.click(ONE + ' button[type=submit]');
    await page.until(`!!document.querySelector("${ONE} .form-error")`, 'the error');
    equal([await page.value(ONE + ' .endpoint-alias'), await page.value(ONE + ' .cron-raw')], ['Still here', 'nonsense'], 'fields');
    equal(await page.visible(ONE + ' .unsaved-banner'), true, 'still unsaved');
  }),
  test('an MQTT URL on an HTTP endpoint is refused', async page => {
    await page.type(ONE + ' .url-input', 'mqtt://broker.invalid/x');
    await page.click(ONE + ' button[type=submit]');
    await page.until(`!!document.querySelector("${ONE} .form-error")`, 'the error');
    equal(await urls(page, ONE), ['mqtt://broker.invalid/x'], 'URL kept');
  }),
  test('every filter shows its options and is saved', async page => {
    const toggles = `[...document.querySelectorAll("${ONE} .toggle-group")].filter(g=>g.checkVisibility()&&g.querySelector(".toggle-controlled")&&g.querySelector(".skip-toggle"))`;
    const n = await page.js(toggles + '.length');
    truthy(n >= 4, `only ${n} filters with options`);
    await page.js(toggles + '.forEach(g=>{const c=g.querySelector(".skip-toggle");if(!c.checked)c.click()})');
    equal(await page.js(toggles + '.filter(g=>g.querySelector(".toggle-controlled").hidden).length'), 0, 'options still hidden');
    await save(page, ONE);
    equal(await page.js(toggles + '.filter(g=>!g.querySelector(".skip-toggle").checked||g.querySelector(".toggle-controlled").hidden).length'), 0, 'filters lost');
  }),
  test('filters that start on can be turned off', async page => {
    const state = `["skip_if_already_seen","only_most_recent"].map(n=>document.querySelector('${ONE} input[type=hidden][name$="-'+n+'"]').value)`;
    equal(await page.js(state), ['1', '1'], 'at first');
    await page.js(`["skip_if_already_seen","only_most_recent"].forEach(n=>document.querySelector('${ONE} input[type=hidden][name$="-'+n+'"]').closest("label").querySelector("[type=checkbox]").click())`);
    await save(page, ONE);
    equal(await page.js(state), ['0', '0'], 'saved');
  }),
  test('unsaved changes are flagged, and Discard drops them', async page => {
    const before = await page.value(ONE + ' .endpoint-alias');
    equal(await page.visible(ONE + ' .unsaved-banner'), false, 'flagged at first');
    await page.type(ONE + ' .endpoint-alias', 'Changed');
    equal(await page.visible(ONE + ' .unsaved-banner'), true, 'flagged');
    equal(await page.visible(EMPTY + ' .unsaved-banner'), false, 'another device flagged');
    await page.click(ONE + ' .unsaved-banner .btn-revert');
    await page.until(`document.querySelector("${ONE} .endpoint-alias").value===${JSON.stringify(before)}`, 'the old alias');
    equal(await page.visible(ONE + ' .unsaved-banner'), false, 'flagged after Discard');
  }),
  test('saving clears the unsaved flag', async page => {
    await page.type(ONE + ' .endpoint-alias', 'Changed');
    await save(page, ONE);
    equal(await page.visible(ONE + ' .unsaved-banner'), false, 'flagged');
    equal(await page.js('window.onbeforeunload'), null, 'the browser still warns on leaving');
  }),
  test('unsaved edits survive YAML and back', async page => {
    await add(page, ONE);
    await page.type(ONE + LAST + '.url-input', 'https://example.invalid/yaml');
    await page.click(ONE + ' legend button');
    await page.until(`!!document.querySelector("${ONE} .yaml-editor")`, 'the YAML');
    truthy((await page.value(ONE + ' .yaml-editor')).includes('https://example.invalid/yaml'), 'the new endpoint is not in the YAML');
    await page.click(ONE + ' legend button');
    await page.until(`!!document.querySelector("${ONE} .endpoint-block")`, 'the form');
    truthy((await urls(page, ONE)).includes('https://example.invalid/yaml'), 'the new endpoint is not in the form');
  }),
  test('YAML with a mistake is refused, corrected YAML is saved', async page => {
    await page.click(EMPTY + ' legend button');
    await page.until(`!!document.querySelector("${EMPTY} .yaml-editor")`, 'the YAML');
    await page.type(EMPTY + ' .yaml-editor', 'endpoints: [');
    await page.click(EMPTY + ' button[type=submit]');
    await page.until(`!!document.querySelector("${EMPTY} .form-error")`, 'the error');
    equal(await page.value(EMPTY + ' .yaml-editor'), 'endpoints: [', 'kept');
    await page.type(EMPTY + ' .yaml-editor', 'endpoints:\n- url: https://example.invalid/from-yaml\n  cron: "0 * * * *"\n');
    await save(page, EMPTY);
    equal(await urls(page, EMPTY), ['https://example.invalid/from-yaml'], 'saved');
  }),
];
