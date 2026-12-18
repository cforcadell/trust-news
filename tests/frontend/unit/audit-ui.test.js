const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../../../web_classic/app/js/app.js'), 'utf8');
const start = source.indexOf('function renderTechnicalDetails(');
const end = source.indexOf('\n}', source.indexOf('function bindCopyButtons(', start)) + 2;
assert.ok(start >= 0 && end > start);

test('audit escapes identifiers in attributes and retains navigation and copy actions', () => {
    const container = { innerHTML: '', querySelectorAll: () => [] };
    const escape = value => String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]);
    const context = vm.createContext({
        safeText: escape, shortValue: escape, t: key => key,
        navigateToIpfs: () => {}, navigateToPost: () => {}, navigateToTx: () => {},
    });
    vm.runInContext(source.slice(start, end), context);
    context.renderTechnicalDetails(container, { order_id: 'sample', cid: '" onmouseover="alert(1)', status: 'VALIDATED' });
    assert.match(container.innerHTML, /data-audit-target="ipfs"/);
    assert.match(container.innerHTML, /data-copy-value="sample"/);
    assert.match(container.innerHTML, /&quot; onmouseover=&quot;alert\(1\)/);
    assert.doesNotMatch(container.innerHTML, /onclick=/);
});

test('integrity action is rendered only for BLOCKCHAIN orders', () => {
    const begin = source.indexOf('function renderOrderAudit(');
    const finish = source.indexOf('\n}', begin) + 2;
    assert.ok(begin >= 0 && finish > begin);
    const context = vm.createContext({
        isLightOrder: order => order.validation_mode === 'LIGHT',
        t: key => key, safeText: value => String(value), shortValue: value => String(value),
        renderJsonTree: () => '', renderTechnicalDetails: () => {}, renderEventsTable: () => {},
        navigateToIpfs: () => {}, navigateToPost: () => {}, navigateToTx: () => {}, navigateToBlock: () => {},
    });
    vm.runInContext(source.slice(begin, finish), context);
    const container = { innerHTML: '', querySelector: () => null, querySelectorAll: () => [] };
    context.renderOrderAudit(container, { order_id: 'light', validation_mode: 'LIGHT' }, []);
    assert.doesNotMatch(container.innerHTML, /auditIntegrity|nav\.consistency/);
    context.renderOrderAudit(container, { order_id: 'blockchain', validation_mode: 'BLOCKCHAIN' }, []);
    assert.match(container.innerHTML, /id="auditIntegrity"/);
    assert.ok(container.innerHTML.indexOf('id="auditEvents"') < container.innerHTML.indexOf('id="auditTechnical"'));
});
