const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../../../web_classic/app/js/app.js'), 'utf8');
function functionSource(name) {
    const start = source.indexOf(`function ${name}(`);
    const end = source.indexOf('\n}', start) + 2;
    assert.ok(start >= 0 && end > start);
    return source.slice(start, end);
}

test('workbench keeps one assertion per row visible beside the selected detail', () => {
    const callbacks = {};
    let focused = false;
    let restored = null;
    const container = {
        innerHTML: '',
        querySelector: selector => selector === '#workbenchBack' ? {
            addEventListener: (_event, callback) => { callbacks.close = callback; }
        } : null,
        querySelectorAll: selector => selector === '[data-assertion-id]' ? [
            { dataset: { assertionId: '1' }, getBoundingClientRect: () => ({ top: 320 }), addEventListener: (_event, callback) => { callbacks.open = callback; }, focus: () => { focused = true; } }
        ] : []
    };
    const context = vm.createContext({
        window: { innerHeight: 720, scrollBy: (_, distance) => { restored = distance; } },
        t: key => ({ 'assessment.favourable': 'Balance favorable', 'assessment.refuted': 'Refutada', 'summary.inconclusiveOne': 'no concluyente' })[key] || key,
        safeText: value => String(value), categoryLabel: value => value,
        getAssertionId: assertion => assertion.idAssertion,
        getAssertionCategory: () => 'SOCIAL', getAssertionResult: () => null,
        assertionOutcome: (_order, id) => id === '2' ? 'refuted' : 'favourable', isValidationError: () => false,
        validationEvidenceItems: () => [],
        extractAssertionText: assertion => assertion.text,
    });
    vm.runInContext('const workbenchState = { orderId:null, assertionId:null, filter:"all", category:"all", subtab:"validators", detailOpen:false };', context);
    vm.runInContext(functionSource('assessmentCategories'), context);
    vm.runInContext(functionSource('outcomeMeta'), context);
    vm.runInContext(functionSource('assertionFilterMatches'), context);
    vm.runInContext(functionSource('renderOrderWorkbench'), context);
    vm.runInContext('function renderWorkbenchSubcontent() {}', context);
    const assertions = [{ idAssertion: '1', text: 'Primera aserción' }, { idAssertion: '2', text: 'Segunda aserción' }];
    const order = { order_id: 'order-1', validations: {} };

    context.renderOrderWorkbench(container, assertions, order);
    assert.match(container.innerHTML, /class="workbench-layout"/);
    assert.match(container.innerHTML, /Primera aserción/);
    assert.match(container.innerHTML, /<b class="outcome-badge favourable">Balance favorable<\/b>/);
    assert.match(container.innerHTML, /<b class="outcome-badge refuted">Refutada<\/b>/);
    assert.doesNotMatch(container.innerHTML, /SOCIAL · Confirmada/);
    assert.ok(container.innerHTML.indexOf('class="workbench-list"') < container.innerHTML.indexOf('class="workbench-detail"'));
    assert.doesNotMatch(container.innerHTML, /workbench-original|order-original-section/);
    assert.doesNotMatch(container.innerHTML, /Aserciones · 2/);
    assert.ok(container.innerHTML.indexOf('<header><label for="workbenchFilter">') < container.innerHTML.indexOf('class="workbench-list"'));
    assert.doesNotMatch(container.innerHTML, /workbenchAllEvidence|ui\.allEvidence/);
    callbacks.open();
    assert.match(container.innerHTML, /class="workbench-layout detail-open"/);
    assert.match(container.innerHTML, /aria-selected="true"/);
    assert.ok(container.innerHTML.indexOf('data-workbench-tab="validators"') < container.innerHTML.indexOf('data-workbench-tab="evidence"'));
    assert.match(container.innerHTML, /data-workbench-tab="validators" aria-selected="true"/);
    assert.match(container.innerHTML, /id="workbenchBack"/);
    assert.doesNotMatch(container.innerHTML.slice(container.innerHTML.indexOf('class="workbench-detail"')), /<strong>1\. Primera aserción<\/strong>/);
    callbacks.close();
    assert.match(container.innerHTML, /class="workbench-layout"/);
    assert.equal(focused, true);
    assert.equal(restored, 0);
    const css = fs.readFileSync(path.join(__dirname, '../../../web_classic/app/css/ux2.css'), 'utf8');
    assert.match(css, /\.workbench-list \{ display:grid; grid-template-columns:minmax\(0,1fr\)/);
    assert.doesNotMatch(css, /\.workbench-layout\.detail-open \.workbench-master\s*\{\s*display:none/);
});

test('evidence view numbers validators and retains evidence beside an unverified opinion', () => {
    const target = { innerHTML: '' };
    const container = { querySelector: selector => selector === '#workbenchSubcontent' ? target : null };
    const context = vm.createContext({
        workbenchState: { subtab: 'evidence' },
        t: (key, params = {}) => key === 'ui.validatorNumber' ? `Validador ${params.number}` : key,
        safeText: value => String(value),
        unverifiedModelOpinion: () => ({ status: 'UNSUPPORTED' }),
        renderEvidenceLinks: () => '<div class="evidence-group-list">FUENTES</div>',
        renderModelOpinionAudit: () => '<div>AUDITORÍA MODELO</div>',
    });
    vm.runInContext(functionSource('renderWorkbenchSubcontent'), context);
    context.renderWorkbenchSubcontent(container, {
        id: '1', validators: { 'default-0xabc': {}, 'default-0xdef': {} }
    }, [], {});
    assert.match(target.innerHTML, /Validador 1 <small>\(default-0xabc\)<\/small>/);
    assert.match(target.innerHTML, /Validador 2 <small>\(default-0xdef\)<\/small>/);
    assert.equal((target.innerHTML.match(/FUENTES/g) || []).length, 2);
    assert.equal((target.innerHTML.match(/AUDITORÍA MODELO/g) || []).length, 2);
});

test('validations subtab receives only the selected assertion', () => {
    const target = { innerHTML: '' };
    const captured = [];
    const context = vm.createContext({
        workbenchState: { subtab: 'validators' },
        renderValidationsTree: (_target, validations, _assertions, _order, options) => captured.push({ validations, options }),
    });
    vm.runInContext(functionSource('renderWorkbenchSubcontent'), context);
    context.renderWorkbenchSubcontent({ querySelector: () => target }, {
        id: '2', validators: { 'validator-two': { approval: 'FALSE' } }
    }, [], { validations: { '1': { 'validator-one': {} }, '2': { 'validator-two': {} } } });
    assert.deepEqual(Object.keys(captured[0].validations), ['2']);
    assert.deepEqual(Object.keys(captured[0].validations['2']), ['validator-two']);
    assert.equal(captured[0].options.omitAssertionHeader, true);
});
