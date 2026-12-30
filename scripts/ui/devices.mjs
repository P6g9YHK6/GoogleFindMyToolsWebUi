// The Devices page: cards, table, map and the actions on a device.
import {equal, truthy} from './page.mjs';

const KEYS = '[data-canonic-id=demo-the-decoy-keys]';
const test = (name, run, more = {}) => ({name: 'devices: ' + name, path: '/', run, ...more});
const cards = page => page.js('[...document.querySelectorAll(".device-card")].map(e=>e.dataset.canonicId)');
const columns = page => page.js('[...document.querySelectorAll("table[data-table-id=devices] th")].filter(e=>e.checkVisibility()).map(e=>e.dataset.col)');
async function table(page) {
  await page.click('.view-switch [data-view=table]');
  await page.until('!!document.querySelector("table[data-table-id=devices][data-tables-init]")', 'the table');
}

export default [
  test('Locate shows coordinates', async page => {
    await page.click(`.device-card${KEYS} [title="Locate this device now"]`);
    await page.until(`/-?\\d+\\.\\d{5}, -?\\d+\\.\\d{5}/.test(document.querySelector('.device-card${KEYS}').textContent)`, 'coordinates');
  }),
  test('Play and Stop sound answer', async page => {
    const card = await page.js(`document.querySelector('.device-card [title="Play a sound on this device"]').closest(".device-card").dataset.canonicId`);
    for (const title of ['Play a sound on this device', 'Stop the sound']) {
      await page.js(`document.getElementById("sound-status-${card}").innerHTML=""`);
      await page.click(`.device-card[data-canonic-id=${card}] [title="${title}"]`);
      await page.until(`!!document.querySelector("#sound-status-${card} .action-status--ok, #sound-status-${card}.action-status--ok")||/\\S/.test(document.getElementById("sound-status-${card}").textContent)`, title);
    }
  }),
  test('Refresh keeps every device', async page => {
    const before = await cards(page);
    await page.js('document.querySelector("#device-table .device-grid").dataset.old="1"');
    await page.click('[hx-post="/devices/refresh"]');
    await page.until('!!document.querySelector("#device-table .device-grid:not([data-old])")', 'the new list');
    equal(await cards(page), before, 'devices');
  }),
  test('the table view stays after a reload', async page => {
    await table(page);
    await page.reload();
    equal([await page.count('.device-card'), await page.count('table[data-table-id=devices]')], [0, 1], 'cards and tables');
    await page.click('.view-switch [data-view=cards]');
    await page.until('!!document.querySelector(".device-card")', 'the cards');
  }),
  test('the table sorts both ways', async page => {
    await table(page);
    const names = () => page.js('[...document.querySelectorAll("tr.device-row")].map(r=>r.cells[0].dataset.sortValue)');
    await page.click('th[data-col=status]');
    await page.js('document.querySelector("th[data-col=device]").click()');
    const up = await names();
    equal(up, [...up].sort(new Intl.Collator(undefined, {numeric: true, sensitivity: 'base'}).compare), 'A to Z');
    await page.js('document.querySelector("th[data-col=device]").click()');
    equal(await names(), [...up].reverse(), 'Z to A');
    equal(await page.js('[...document.querySelectorAll("tr.device-row")].every(r=>r.nextElementSibling.classList.contains("row-detail")&&r.nextElementSibling.dataset.canonicId===r.dataset.canonicId)'), true, 'details still under their row');
  }),
  test('a hidden column stays hidden after a reload', async page => {
    await table(page);
    await page.click('.columns-menu summary');
    await page.click('.columns-menu input[data-col=seen]');
    truthy(!(await columns(page)).includes('seen'), 'still shown');
    await page.reload();
    await page.until('!!document.querySelector("table[data-tables-init]")', 'the table');
    truthy(!(await columns(page)).includes('seen'), 'back after the reload');
  }),
  test('a dragged column stays there after a reload', async page => {
    await table(page);
    const before = await columns(page);
    await page.drag('th[data-col=device] .col-drag-handle', 'th[data-col=location]');
    const after = await columns(page);
    truthy(after.indexOf('device') > 0, 'the column did not move: ' + after);
    equal([...after].sort(), [...before].sort(), 'columns');
    equal(await page.js('[...document.querySelectorAll("tr.device-row")].every(r=>!!r.cells[[...document.querySelectorAll("table[data-table-id=devices] th")].findIndex(t=>t.dataset.col==="device")].querySelector(".device-cell"))'), true, 'cells moved with it');
    await page.reload();
    await page.until('!!document.querySelector("table[data-tables-init]")', 'the table');
    equal(await columns(page), after, 'after the reload');
  }),
  test('a column gets wider', async page => {
    await table(page);
    const width = () => page.js('document.querySelector("th[data-col=device]").offsetWidth');
    const before = await width();
    await page.drag('th[data-col=device] .col-resize-handle', 'th[data-col=status]', 0.8);
    truthy(await width() > before + 20, `${before} to ${await width()}`);
  }),
  test('a table row opens and closes', async page => {
    await table(page);
    for (const open of [true, false]) {
      await page.click('tr.device-row .row-expand');
      equal([await page.visible('#row-detail-1'), await page.attr('tr.device-row .row-expand', 'aria-expanded')], [open, String(open)], 'open');
    }
  }),
  test('a dragged card stays there after a reload', async page => {
    const before = await cards(page);
    await page.drag(`.device-card[data-canonic-id=${before[0]}] .card-drag-handle`, `.device-card[data-canonic-id=${before[1]}]`);
    const after = await cards(page);
    equal(after.slice(0, 2), [before[1], before[0]], 'order');
    await page.reload();
    equal(await cards(page), after, 'after the reload');
  }),
  test('every ping opens and closes at once', async page => {
    const open = () => page.js('[...document.querySelectorAll(".ping-overflow")].filter(d=>d.open).length');
    const total = await page.count('.ping-overflow');
    truthy(total > 0, 'no device with several pings');
    await page.click('#toggle-all-pings');
    equal(await open(), total, 'opened');
    await page.click('#toggle-all-pings');
    equal(await open(), 0, 'still open');
  }),
  test('the map has pins and lists every device', async page => {
    await page.until('document.querySelectorAll("#map .leaflet-marker-icon").length>0', 'pins');
    equal(await page.count('#map-loading'), 0, 'still loading');
    equal(await page.count('.map-device'), (await cards(page)).length, 'devices in the panel');
  }),
  test('the map filter narrows its list', async page => {
    await page.type('#map-search', 'house keys');
    equal(await page.texts('.map-device-name'), ['House Keys'], 'devices');
    await page.type('#map-search', 'zzzz');
    equal(await page.text('.map-device-empty'), 'No match', 'nothing found');
  }),
  test('a device hidden from the map stays hidden after a reload', async page => {
    const device = await page.js('document.querySelector(".map-device:not(.no-fix)").dataset.canonicId');
    const hidden = () => page.js(`document.querySelector(".map-device[data-canonic-id=${device}]").classList.contains("is-hidden")`);
    await page.click(`.map-device[data-canonic-id=${device}] .map-device-eye`);
    equal(await hidden(), true, 'hidden');
    await page.reload();
    await page.until('!!document.querySelector(".map-device")', 'the panel');
    equal(await hidden(), true, 'after the reload');
  }),
  test('the map style menu opens, and Escape closes it', async page => {
    await page.click('#map-layers-btn');
    equal(await page.visible('#map-layers-menu'), true, 'open');
    truthy(await page.count('#map-layer-options input') > 1, 'no styles');
    await page.press('Escape', 27);
    equal(await page.visible('#map-layers-menu'), false, 'still open');
  }),
  test('the map links of a ping fit a phone', async page => {
    await page.click('.map-menu-wrap summary');
    const [left, right] = await page.js('(()=>{const r=document.querySelector(".map-menu-wrap[open] .map-menu").getBoundingClientRect();return [r.left,r.right]})()');
    truthy(left >= 0 && right <= 390, `the menu goes from ${left} to ${right}`);
  }, {width: 390, height: 844}),
  test('a photo opens large and closes', async page => {
    if (!await page.count('.device-thumb-btn')) return;
    await page.click('.device-thumb-btn');
    equal(await page.js('document.getElementById("device-image-modal").open'), true, 'open');
    await page.click('.image-modal-close');
    equal(await page.js('document.getElementById("device-image-modal").open'), false, 'still open');
  }),
];
