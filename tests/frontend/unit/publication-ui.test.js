const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../../../web_classic/app/js/app.js'), 'utf8');
const start = source.indexOf('async function submitPublication(');
const end = source.indexOf('\n}', start) + 2;
assert.ok(start >= 0 && end > start);

function contextFor(fetchWithAuth) {
    const buttons = [{ disabled: false }, { disabled: false }];
    const orderId = { value: '' };
    const actions = [];
    const context = vm.createContext({
        API: '/backend', fetchWithAuth,
        document: { getElementById: id => id === 'btn-publishNew' ? buttons[0]
            : id === 'btn-publish-with-assertions' ? buttons[1] : orderId },
        createFrontendRequestError: (code, status) => Object.assign(new Error(code), { code, status }),
        showSection: section => actions.push(['section', section]),
        updateAppHistory: state => actions.push(['history', state.value]),
        alertMessage: message => actions.push(['alert', message]),
        pollOrder: id => actions.push(['poll', id]),
        t: key => key, console: { error: () => {} },
    });
    vm.runInContext('let publicationInProgress = false;', context);
    vm.runInContext(source.slice(start, end), context);
    return { context, buttons, orderId, actions };
}

test('concurrent publication clicks make only one POST and navigate only after an order ID', async () => {
    let resolveRequest;
    let calls = 0;
    const pending = new Promise(resolve => { resolveRequest = resolve; });
    const { context, buttons, orderId, actions } = contextFor(() => { calls += 1; return pending; });
    const first = context.submitPublication('/orders/publishNew', { text: 'synthetic' });
    const second = context.submitPublication('/orders/publishNew', { text: 'synthetic' });
    assert.equal(calls, 1);
    assert.ok(buttons.every(button => button.disabled));
    resolveRequest({ ok: true, json: async () => ({ order_id: 'synthetic-id' }) });
    await Promise.all([first, second]);
    assert.equal(orderId.value, 'synthetic-id');
    assert.deepEqual(actions.filter(([name]) => name === 'poll'), [['poll', 'synthetic-id']]);
    assert.ok(buttons.every(button => !button.disabled));
});

test('ambiguous publication failure preserves the page and never retries automatically', async () => {
    let calls = 0;
    const { context, actions } = contextFor(() => { calls += 1; throw new Error('network'); });
    const result = await context.submitPublication('/orders/publishWithAssertions', { text: 'synthetic', assertions: [] });
    assert.equal(result, null);
    assert.equal(calls, 1);
    assert.deepEqual(actions, [['alert', 'ui.publicationUnconfirmed']]);
});

test('quota rejection has a distinct message and creates no poll', async () => {
    const { context, actions } = contextFor(async () => ({ ok: false, status: 429 }));
    await context.submitPublication('/orders/publishNew', { text: 'synthetic' });
    assert.deepEqual(actions, [['alert', 'ui.quotaReached']]);
});

test('timeouts and success without an ID are ambiguous, recoverable and never retried', async () => {
    for (const response of [new DOMException('timeout', 'AbortError'), { ok: false, status: 504 }, { ok: true, status: 200, json: async () => ({}) }]) {
        let calls = 0;
        const { context, actions, buttons } = contextFor(async () => {
            calls++;
            if (response instanceof Error) throw response;
            return response;
        });
        await context.submitPublication('/orders/publishNew', { text: 'example' });
        assert.deepEqual(actions, [['alert', 'ui.publicationUnconfirmed']]);
        assert.equal(calls, 1);
        assert.ok(buttons.every(button => !button.disabled));
    }
});

test('review button keeps its label for sizing and returns to idle after loading', () => {
    const button = {
        dataset: {}, classList: { toggle: (key, value) => { button[key] = value; } },
        setAttribute: (key, value) => { button[key] = value; }
    };
    const context = vm.createContext({
        document: { getElementById: id => id === 'btn-generateAssertions' && button },
        safeText: value => value, t: key => key
    });
    const pos = source.indexOf('function setAssertionsButtonLoading(');
    vm.runInContext(source.slice(pos, source.indexOf('\n}', pos) + 2), context);
    context.setAssertionsButtonLoading(true);
    assert.equal(button.dataset.label, 'sections.generateAssertions');
    assert.match(button.innerHTML, /messages.generatingAssertions/);
    assert.equal(button['aria-busy'], 'true');
    assert.equal(button.disabled, true);
    context.setAssertionsButtonLoading(false);
    assert.equal(button.innerHTML, 'sections.generateAssertions');
    assert.equal(button.disabled, false);
    assert.equal(button['is-loading'], false);
    assert.equal(button['aria-busy'], 'false');
});

test('review rows offer an editable category for generated and new assertions', () => {
    const start = source.indexOf('function assertionDraftRow(');
    const end = source.indexOf('\n}', start) + 2;
    const context = vm.createContext({
        getAssertionId: assertion => assertion.idAssertion,
        getAssertionCategory: assertion => assertion.categoryId,
        extractAssertionText: assertion => assertion.text,
        encodeAssertionDraft: assertion => encodeURIComponent(JSON.stringify(assertion)),
        safeText: value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;'),
        t: key => key, categoryLabel: id => `Category ${id}`, CATEGORY_IDS: [1, 2]
    });
    vm.runInContext(source.slice(start, end), context);
    const generated = context.assertionDraftRow({ idAssertion: '1', text: '<claim>', categoryId: 2, topic_code: 'ENERGY' }, 0);
    assert.match(generated, /<textarea[^>]*>\&lt;claim>/);
    assert.match(generated, /data-assertion=/);
    assert.match(generated, /<select class="assertion-category"/);
    assert.match(generated, /<option value="2" selected>/);
    const added = context.assertionDraftRow({ idAssertion: '2', text: '', categoryId: 1, topic_code: 'UNKNOWN' }, 1);
    assert.match(added, /<textarea[^>]*required>/);
    assert.match(added, /<select class="assertion-category"/);
});

test('review publication sends category changes without conflicting generated topics', async () => {
    const start = source.indexOf('async function publishWithAssertions(');
    const end = source.indexOf('\n}', start) + 2;
    const original = { idAssertion: '1', assertion_id: 1, assertion_index: 0, text: 'Old', categoryId: 1,
        topic_code: 'ENERGY', evidence_kind: 'GENERAL', context: { jurisdiction: { scope: 'UNKNOWN' } } };
    const added = { idAssertion: '2', assertion_id: 2, assertion_index: 1, text: '', categoryId: 1,
        topic_code: 'UNKNOWN', evidence_kind: 'UNKNOWN', context: { jurisdiction: { scope: 'UNKNOWN' } } };
    const unchanged = { ...original, idAssertion: '3', assertion_id: 3, assertion_index: 2 };
    const makeRow = (draft, value, category) => ({
        dataset: { id: draft.idAssertion, assertion: encodeURIComponent(JSON.stringify(draft)) },
        querySelector: selector => selector === '.assertion-text' ? { value, focus: () => {} }
            : selector === '.assertion-category' && category ? { value: category } : null
    });
    const rows = [makeRow(original, 'Revised claim', '2'), makeRow(added, 'New claim', '2'),
        makeRow(unchanged, 'Unchanged category', '1')];
    const calls = [];
    const context = vm.createContext({
        document: { getElementById: id => id === 'newsText' ? { value: 'Article' }
            : id === 'news-assertions-container' ? { querySelectorAll: () => rows } : null },
        decodeAssertionDraft: value => JSON.parse(decodeURIComponent(value)),
        submitPublication: async (route, payload) => calls.push({ route, payload }),
        getSelectedValidationMode: () => 'LIGHT', newsSourceMetadata: () => ({}),
        alertMessage: () => assert.fail('Unexpected validation error'), t: key => key
    });
    vm.runInContext(source.slice(start, end), context);
    await context.publishWithAssertions();
    assert.equal(calls.length, 1);
    assert.equal(calls[0].route, '/orders/publishWithAssertions');
    assert.equal(calls[0].payload.assertions[0].text, 'Revised claim');
    assert.equal(calls[0].payload.assertions[0].categoryId, 2);
    assert.equal(calls[0].payload.assertions[0].topic_code, 'UNKNOWN');
    assert.equal(calls[0].payload.assertions[0].evidence_kind, 'GENERAL');
    assert.equal(calls[0].payload.assertions[1].text, 'New claim');
    assert.equal(calls[0].payload.assertions[1].categoryId, 2);
    assert.equal(calls[0].payload.assertions[1].topic_code, 'UNKNOWN');
    assert.equal(calls[0].payload.assertions[2].topic_code, 'ENERGY');
});
