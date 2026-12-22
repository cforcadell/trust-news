const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../../../web_classic/app/js/app.js'), 'utf8');
const start = source.indexOf('function renderTableData(');
const end = source.indexOf('\n}', start) + 2;
assert.ok(start >= 0 && end > start);

test('order list shows escaped news preview and moves text hash to advanced columns', () => {
    const container = { id: 'listTabContent', innerHTML: '', querySelector: () => null };
    const context = vm.createContext({
        TABLE_SHOW_ADVANCED: false, TABLE_FILTERS_ORDERS: {}, TABLE_PAGE_ORDERS: 1,
        TABLE_PAGE_SIZE_ORDERS: 10, t: key => key, safeText: value => String(value)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;').replace(/'/g, '&#39;'),
        shortValue: value => String(value), renderStatusBadge: value => value,
        formatAnyDate: value => value,
    });
    const labelStart = source.indexOf('function labelTableCells(');
    vm.runInContext(source.slice(labelStart, source.indexOf('\n}', labelStart) + 2), context);
    vm.runInContext(source.slice(start, end), context);
    const row = { order_id: 'order-1', text_preview: '<img src=x onerror=alert(1)>',
        hash_text: 'technical-digest', status: 'CREATED', created_at: '2026-12-13' };

    context.renderTableData(container, [row]);
    assert.match(container.innerHTML, /ui\.newsPreview/);
    assert.match(container.innerHTML, /&lt;img src=x onerror=alert\(1\)&gt;/);
    assert.doesNotMatch(container.innerHTML, /technical-digest|ui\.textHash/);

    context.TABLE_SHOW_ADVANCED = true;
    context.renderTableData(container, [row]);
    assert.match(container.innerHTML, /ui\.textHash/);
    assert.match(container.innerHTML, /technical-digest/);
});
