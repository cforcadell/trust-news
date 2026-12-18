const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../../../web_classic/app/js/app.js'), 'utf8');
function contextForProgress() {
    const context = vm.createContext({ t: key => key, Date });
    for (const name of ['createOrderProgress', 'observeOrderEvents', 'getLatestOrderEvent', 'parseApiTimestamp',
        'isLightOrder', 'isTerminalOrderStatus', 'buildOrderProcessRows', 'updateOrderProgress', 'progressDuration',
        'formatDurationMinutesSeconds', 'formatDurationSeconds', 'assertionWaitMessage', 'highlightProgress']) {
        const start = source.indexOf(`function ${name}(`);
        assert.ok(start >= 0, name);
        vm.runInContext(source.slice(start, source.indexOf('\n}', start) + 2), context);
    }
    context.orderProgress = context.createOrderProgress();
    return context;
}

const created = Date.parse('2026-12-18T18:46:00Z');
const event = (action, offset, payload = {}) => ({ action, timestamp: created + offset, payload });
const order = { created_at: created, validation_mode: 'LIGHT' };

test('historical baselines, repeated reads and reordering do not trigger reception', () => {
    const { observeOrderEvents, orderProgress: state } = contextForProgress();
    const first = event('generate_assertions', 0);
    const second = event('assertions_generated', 5000);
    assert.equal(observeOrderEvents(state, [first, second], created + 6000), 0);
    assert.equal(observeOrderEvents(state, [second, first], created + 9000), 0);
    assert.equal(state.receipt, null);
    const a = event('light_validation_completed', 10000, { idAssertion: 1, idValidator: 'a' });
    const b = event('light_validation_completed', 10000, { idAssertion: 1, idValidator: 'b' });
    assert.equal(observeOrderEvents(state, [first, second, a, b], created + 12500), 2);
    assert.equal(state.receipt.at, created + 12500);
    assert.equal(state.receipt.count, 2);
    assert.equal(observeOrderEvents(state, [b, a], created + 15500), 0);
    assert.equal(observeOrderEvents(state, [a, b, first, second], created + 18500), 0);
    assert.equal(state.receipt.at, created + 12500);
    assert.equal(observeOrderEvents(state, [a, b, first, second, a], created + 21500), 1);
});

test('fresh publication and late events have distinct receipt and registration times', () => {
    const { observeOrderEvents, orderProgress: state } = contextForProgress();
    assert.equal(observeOrderEvents(state, [event('assertions_generated', 5000)], created + 9000, true), 1);
    assert.equal(observeOrderEvents(state, [event('generate_assertions', 1000)], created + 12000), 1);
    assert.equal(state.receipt.at, created + 12000);
    assert.equal(state.receipt.event.timestamp, created + 1000);
});

test('LIGHT respects the recorded validation start and never fabricates generation time for reviewed assertions', () => {
    const { updateOrderProgress, orderProgress: state } = contextForProgress();
    const data = { ...order, status: 'VALIDATION_PENDING', validation_started_at: created + 3000 };
    updateOrderProgress(data, [event('light_validation_request', 4000), event('assertions_generated', 2000)], created + 6000);
    assert.equal(state.phases.map(p => p.key).join(','), 'order,assertions,validation,result');
    assert.equal(state.phases.map(p => p.state).join(','), 'done,done,active,pending');
    assert.equal(state.phases[1].start, undefined);
    assert.equal(state.active.start, created + 3000);
    updateOrderProgress(data, [], created + 9000);
    assert.equal(state.observedAt, created + 6000);
});

test('BLOCKCHAIN states come from the order even when event reads race with processing', () => {
    const { buildOrderProcessRows, isTerminalOrderStatus } = contextForProgress();
    const data = { ...order, validation_mode: 'BLOCKCHAIN', status: 'BLOCKCHAIN_REQUESTED' };
    const phases = buildOrderProcessRows(data, [event('register_blockchain', 5000), event('blockchain_registered', 8000)]);
    assert.equal(phases.map(p => p.state).join(','), 'done,done,done,active,pending,pending');
    assert.equal(phases[3].end, null);
    const error = buildOrderProcessRows({ ...data, status: 'BLOCKCHAIN_ERROR' }, []);
    assert.equal(error[3].state, 'error');
    assert.equal(isTerminalOrderStatus('BLOCKCHAIN_ERROR'), false);
});

test('terminal orders close clocks and retain automatic closure, partial errors and failures', () => {
    const { buildOrderProcessRows, progressDuration } = contextForProgress();
    for (const [status, kind] of [['VALIDATED', 'done'], ['VALIDATED_WITH_ERRORS', 'issues'], ['VALIDATED_AUTOMATICALLY', 'automatic']]) {
        const phases = buildOrderProcessRows({ ...order, status, closed_at: created + 75000, updated_at: created + 90000 }, []);
        assert.equal(phases.at(-1).state, kind);
        assert.equal(progressDuration(created, phases.at(-1).end), '1:15');
        assert.equal(phases.some(phase => phase.state === 'active'), false);
    }
    const failed = buildOrderProcessRows({ ...order, status: 'FAILED', updated_at: created + 5000 }, []);
    assert.equal(failed.map(p => p.state).join(','), 'done,unknown,unknown,error');
    assert.equal(progressDuration(created, null), '—');
    assert.equal(progressDuration(created, created - 500), '—');
});

test('long waits only change the hint, never a phase or an event', () => {
    const { assertionWaitMessage, updateOrderProgress, orderProgress: state } = contextForProgress();
    updateOrderProgress({ ...order, status: 'ASSERTIONS_REQUESTED' }, [event('generate_assertions', 1000)], created + 3000);
    assert.deepEqual([29999, 30000, 60000, 120000].map(assertionWaitMessage),
        ['', 'progress.wait', 'progress.minute', 'progress.longWait']);
    assert.equal(state.active.key, 'assertions');
    assert.equal(state.receipt, null);
});

test('event feedback respects reduced motion and hidden tabs', () => {
    const ctx = contextForProgress();
    const durations = [];
    ctx.document = { hidden: true, querySelector: () => ({ animate: (_, duration) => durations.push(duration) }) };
    ctx.window = { matchMedia: () => ({ matches: false }) };
    ctx.highlightProgress('b');
    ctx.document.hidden = false;
    ctx.highlightProgress('b');
    ctx.window.matchMedia = () => ({ matches: true });
    ctx.highlightProgress('b');
    assert.deepEqual(durations, [1050]);
});
