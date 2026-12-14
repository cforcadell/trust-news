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
