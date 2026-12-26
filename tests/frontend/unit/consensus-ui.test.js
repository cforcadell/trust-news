const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const appSource = fs.readFileSync(path.join(__dirname, '../../../web_classic/app/js/app.js'), 'utf8');
const i18nSource = fs.readFileSync(path.join(__dirname, '../../../web_classic/app/js/i18n.js'), 'utf8');

function functionBlock(name, nextName) {
    const start = appSource.indexOf(`function ${name}(`);
    const end = appSource.indexOf(`function ${nextName}(`, start);
    assert.ok(start >= 0 && end > start, `Unable to extract ${name}`);
    return appSource.slice(start, end);
}

function createContext(language = 'es') {
    const stored = new Map([['trustnews.language', language]]);
    const document = {
        documentElement: {},
        getElementById: () => null,
        querySelectorAll: () => [],
        addEventListener: () => {}
    };
    const context = vm.createContext({
        console,
        document,
        localStorage: {
            getItem: key => stored.get(key) || null,
            setItem: (key, value) => stored.set(key, value)
        },
        CustomEvent: function CustomEvent() {},
    });
    context.window = context;
    context.window.dispatchEvent = () => {};
    vm.runInContext(i18nSource, context);
    vm.runInContext(`
        function t(key, params = {}) { return window.I18N.t(key, params); }
        function safeText(value) {
            return String(value ?? "").replace(/[&<>"']/g, char => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[char]);
        }
    `, context);
    vm.runInContext(functionBlock('formatMaxTwoDecimals', 'parseApiTimestamp'), context);
    vm.runInContext(functionBlock('parseApiTimestamp', 'formatDurationMinutesSeconds'), context);
    vm.runInContext(functionBlock('assessmentCategories', 'generationDiscardNotice'), context);
    vm.runInContext(functionBlock('formatWeightPercent', 'evidenceStrategyStatus'), context);
    return context;
}

function result(verdict, decisionStatus, reasonCode, overrides = {}) {
    return {
        verdict,
        decision_status: decisionStatus,
        reason_code: reasonCode,
        distribution: {
            raw_weight: { TRUE: 1, FALSE: 0.5, UNKNOWN: 0.25 },
            decisive_share: { TRUE: 2 / 3, FALSE: 1 / 3 },
            decisive_coverage: 0.4,
            abstention_share: 0.6,
            decision_margin: 1 / 3
        },
        counts: { decisive: 2, abstentions: 1, errors: 0 },
        errors_count: 0,
        ...overrides
    };
}

test('renders TRUE consensus and FALSE weighted majority as weight, never probability', () => {
    const context = createContext('es');
    const consensus = context.decisionPresentation(result('TRUE', 'CONSENSUS', 'ALL_DECISIVE_AGREE_TRUE'));
    const majority = context.decisionPresentation(result('FALSE', 'WEIGHTED_MAJORITY', 'FALSE_WEIGHT_EXCEEDS_TRUE_WEIGHT'));
    const html = context.renderScorePills(result('FALSE', 'WEIGHTED_MAJORITY', 'FALSE_WEIGHT_EXCEEDS_TRUE_WEIGHT'));

    assert.equal(consensus.title, 'Balance favorable');
    assert.equal(majority.title, 'Balance desfavorable');
    assert.match(majority.explanation, /peso decisivo/);
    assert.match(html, /TRUE · peso 1/);
    assert.doesNotMatch(html.toLowerCase(), /probabilidad|probability|confidence/);
});

test('workbench consensus shows decision, weights and validator votes without JSON', () => {
    const context = createContext('es');
    const html = context.renderConsensusDetail(result('TRUE', 'WEIGHTED_MAJORITY', 'TRUE_WEIGHT_EXCEEDS_FALSE_WEIGHT', {
        details: [
            { validator: 'validator-one', result: 'TRUE', effective_weight: 1 },
            { validator: 'validator-two', result: 'FALSE', effective_weight: 0.5 }
        ]
    }));
    assert.match(html, /Distribución del peso/);
    assert.match(html, /Votos computados por validador/);
    assert.match(html, /validator-one/);
    assert.match(html, /validator-two/);
    assert.match(html, /Distribución no disponible/);
    assert.doesNotMatch(html, /json-tree|<pre|<section|\"validator\"|\"distribution\"/);
});

test('explains every inconclusive decision in Spanish', () => {
    const context = createContext('es');
    const tie = context.decisionPresentation(result('UNKNOWN', 'NO_CONSENSUS', 'TRUE_FALSE_WEIGHT_TIE'));
    const low = context.decisionPresentation(result('UNKNOWN', 'INSUFFICIENT_EVIDENCE', 'DECISIVE_COVERAGE_TOO_LOW'));
    const none = context.decisionPresentation(result('UNKNOWN', 'NO_VALID_RESPONSES', 'ALL_VALIDATIONS_FAILED'));

    assert.equal(tie.title, 'No concluyente');
    assert.match(tie.explanation, /mismo peso/);
    assert.equal(low.title, 'No concluyente');
    assert.match(low.explanation, /40 % del peso completado/);
    assert.equal(none.title, 'No concluyente');
});

test('decision translations are available in English', () => {
    const context = createContext('en');
    const tie = context.decisionPresentation(result('UNKNOWN', 'NO_CONSENSUS', 'TRUE_FALSE_WEIGHT_TIE'));
    const majority = context.decisionPresentation(result('TRUE', 'WEIGHTED_MAJORITY', 'TRUE_WEIGHT_EXCEEDS_FALSE_WEIGHT'));

    assert.equal(tie.title, 'Inconclusive');
    assert.equal(tie.explanation, 'TRUE and FALSE have the same weight');
    assert.equal(majority.title, 'Favourable assessment');
    assert.match(majority.explanation, /of decisive weight/);
});

function installSummaryFunction(context) {
    vm.runInContext(functionBlock('isTerminalOrderStatus', 'orderPollingDurationMs'), context);
    Object.assign(context, {
        getExpectedValidationCount: order => Object.values(order.validations || {}).reduce((n, values) => n + Object.keys(values || {}).length, 0),
        collectOrderAssertions: assertions => assertions || [],
        getAssertionId: (assertion, index) => String(assertion.idAssertion ?? index),
        getValidationLiteral: approval => ({ TRUE: 'True', FALSE: 'False', UNKNOWN: 'Unknown' })[String(approval)] || 'Unknown',
        getEndToEndValidationDuration: () => '',
    });
    vm.runInContext(`
        function isValidationError(validation = {}) { return validation.execution_status === "ERROR"; }
        function completedValidations(validators = {}) { return Object.values(validators).filter(validation => validation?.execution_status === "COMPLETED"); }
        function pluralizeEs(count, singular, plural) { return count + " " + (count === 1 ? singular : plural); }
    `, context);
    vm.runInContext(functionBlock('buildVerificationSummary', 'assertionOutcome'), context);
}

test('API timestamps accept zoned ISO or epoch and reject ambiguous dates', () => {
    const context = createContext('es');

    assert.equal(context.parseApiTimestamp('2026-10-06T14:32:18Z').toISOString(), '2026-10-06T14:32:18.000Z');
    assert.equal(context.parseApiTimestamp('2026-10-06T16:32:18+02:00').toISOString(), '2026-10-06T14:32:18.000Z');
    assert.equal(context.parseApiTimestamp(1791297138).toISOString(), '2026-10-06T14:32:18.000Z');
    assert.equal(context.parseApiTimestamp('04/09/2026 19:16:00'), null);
    assert.equal(context.parseApiTimestamp('2026-10-06T14:32:18'), null);
});

test('summary counts responses without inferring an assertion decision from unweighted votes', () => {
    const context = createContext('es');
    installSummaryFunction(context);
    const summary = context.buildVerificationSummary({
        assertions: [{ idAssertion: '1' }],
        validations: {
            1: {
                completed: { execution_status: 'COMPLETED', approval: 'TRUE' },
                failed: { execution_status: 'ERROR', approval: null }
            }
        },
        assertion_results: {}
    });

    assert.equal(summary.confirmedAssertions, 0);
    assert.equal(summary.completedValidations, 2);
    assert.equal(summary.errorValidations, 1);
    assert.equal(summary.validValidations, 1);
});

test('automatic completion is terminal, shows unanswered validations, and translates both completion states', () => {
    for (const [language, automaticLabel, errorLabel] of [
        ['es', 'Completada automáticamente', 'Completada con errores'],
        ['en', 'Completed automatically', 'Completed with errors']
    ]) {
        const context = createContext(language);
        installSummaryFunction(context);
        vm.runInContext(functionBlock('statusClass', 'renderStatusBadge'), context);
        vm.runInContext(functionBlock('renderStatusBadge', 'formatAnyDate'), context);
        const order = {
            status: 'VALIDATED_AUTOMATICALLY',
            unanswered_validations_count: 1,
            assertion_results: { 1: result("TRUE", "WEIGHTED_MAJORITY", "TRUE_WEIGHT_EXCEEDS_FALSE_WEIGHT") },
            validation_requests: { 1: ['a', 'b'] },
            assertions: [{ idAssertion: '1' }],
            validations: { 1: { a: { execution_status: 'COMPLETED', approval: 'TRUE' } } }
        };
        const summary = context.buildVerificationSummary(order);
        assert.equal(summary.pendingValidations, 0);
        assert.equal(summary.unansweredValidations, 1);
        assert.equal(summary.statusKey, 'partial');
        assert.match(summary.conclusionText, /1/);
        assert.match(context.renderStatusBadge(order.status), new RegExp(automaticLabel));
        assert.match(context.renderStatusBadge('VALIDATED_WITH_ERRORS'), new RegExp(errorLabel));
    }
});

test('terminal process presentation never labels the result provisional', () => {
    const context = createContext('es');
    context.isTerminalOrderStatus = status => ['VALIDATED', 'VALIDATED_WITH_ERRORS', 'ERROR'].includes(String(status));
    vm.runInContext(functionBlock('buildProcessResultPresentation', 'centerCurrentPhase'), context);

    const presentation = context.buildProcessResultPresentation(
        { status: 'VALIDATED_WITH_ERRORS' },
        {
            confirmedAssertions: 0, contradictedAssertions: 0, inconclusiveAssertions: 1,
            noConsensusAssertions: 0, insufficientEvidenceAssertions: 1, noValidResponsesAssertions: 0,
            validValidations: 2, errorValidations: 1, pendingValidations: 0
        }
    );

    assert.equal(presentation.terminal, true);
    assert.equal(presentation.title, 'Resultado final');
    assert.equal(presentation.badge, 'Finalizado con incidencias');
    assert.doesNotMatch(`${presentation.title} ${presentation.badge} ${presentation.notice}`, /provisional/i);

    const failed = context.buildProcessResultPresentation(
        { status: 'ERROR' },
        {
            confirmedAssertions: 0, contradictedAssertions: 0, inconclusiveAssertions: 0,
            noConsensusAssertions: 0, insufficientEvidenceAssertions: 0, noValidResponsesAssertions: 0,
            validValidations: 0, errorValidations: 0, pendingValidations: 0
        }
    );
    assert.equal(failed.label, 'Sin decisión disponible');
    assert.equal(failed.badge, 'Finalizado con incidencias');
});

test('FALSE plus UNKNOWN is PARTIALLY_VERIFIED, never an absolute disproved document', () => {
    const context = createContext('es');
    installSummaryFunction(context);
    const summary = context.buildVerificationSummary({
        assertions: [{ idAssertion: '1' }, { idAssertion: '2' }],
        validations: {
            1: { a: { execution_status: 'COMPLETED', approval: 'FALSE' } },
            2: { b: { execution_status: 'COMPLETED', approval: 'UNKNOWN' } }
        },
        assertion_results: {
            1: result('FALSE', 'CONSENSUS', 'ALL_DECISIVE_AGREE_FALSE'),
            2: result('UNKNOWN', 'INSUFFICIENT_EVIDENCE', 'NO_DECISIVE_VALIDATIONS')
        }
    });

    assert.equal(summary.documentStatus, 'PARTIALLY_VERIFIED');
    assert.equal(summary.statusKey, 'partial');
    assert.equal(summary.contradictedAssertions, 1);
    assert.equal(summary.insufficientEvidenceAssertions, 1);
    assert.doesNotMatch(summary.conclusionText, /queda desmentida/i);
});

test('multi-assertion summary preserves no-consensus and insufficiency distribution', () => {
    const context = createContext('en');
    installSummaryFunction(context);
    const validations = {};
    const assertionResults = {};
    const specs = [
        ['TRUE', 'CONSENSUS'], ['TRUE', 'CONSENSUS'], ['TRUE', 'WEIGHTED_MAJORITY'],
        ['FALSE', 'CONSENSUS'], ['UNKNOWN', 'NO_CONSENSUS'], ['UNKNOWN', 'INSUFFICIENT_EVIDENCE']
    ];
    specs.forEach(([verdict, status], index) => {
        const id = String(index + 1);
        validations[id] = { [`v${id}`]: { execution_status: 'COMPLETED', approval: verdict } };
        assertionResults[id] = result(verdict, status, status === 'NO_CONSENSUS' ? 'TRUE_FALSE_WEIGHT_TIE' : 'NO_DECISIVE_VALIDATIONS');
    });
    const summary = context.buildVerificationSummary({
        assertions: specs.map((_, index) => ({ idAssertion: String(index + 1) })),
        validations,
        assertion_results: assertionResults
    });

    assert.equal(summary.documentStatus, 'MIXED');
    assert.deepEqual(
        [summary.confirmedAssertions, summary.contradictedAssertions, summary.noConsensusAssertions, summary.insufficientEvidenceAssertions],
        [3, 1, 1, 1]
    );
    assert.match(summary.conclusionText, /1 without consensus/);
    assert.match(summary.conclusionText, /1 with insufficient evidence/);
});

test('summary distinguishes pending decisions, opens the chosen assertion despite old filters and escapes content', () => {
    for (const language of ['es', 'en']) {
        const context = createContext(language);
        installSummaryFunction(context);
        const state = { filter: 'confirmed', category: '3', subtab: 'consensus' };
        let open;
        let active;
        Object.assign(context, {
            workbenchState: state,
            activateOrderTab: key => { active = key; },
            orderValidationPending: order => order.status === 'VALIDATION_PENDING',
            getAssertionResult: (order, id) => order.assertion_results[id],
            extractAssertionText: assertion => assertion.text
        });
        vm.runInContext(functionBlock('assertionOutcome', 'activateOrderTab'), context);
        const button = { dataset: { assertionId: '2' }, addEventListener: (_, fn) => { open = fn; } };
        const target = { querySelector: () => null, querySelectorAll: () => [button] };
        context.renderOrderSummary(target, {
            order_id: 'sample', status: 'VALIDATION_PENDING', validators_pending: 1,
            generation_execution_metrics: { discarded_assertion_count: 1, discarded_assertions: [{ assertion_index: 2, code: 'TOPIC_CATEGORY_MISMATCH' }] },
            assertions: [{ idAssertion: '1', text: '<img>' }, { idAssertion: '2', text: 'Example' }],
            assertion_results: {
                1: { verdict: 'TRUE' },
                2: { verdict: 'UNKNOWN', decision_status: 'NO_VALID_RESPONSES' }
            }
        });
        assert.match(target.innerHTML, language === 'es' ? /1 de 2 con resultado/ : /1 of 2 assessed/);
        assert.match(target.innerHTML, language === 'es' ? /Tema y categoría incompatibles/ : /Incompatible topic and category/);
        assert.match(target.innerHTML, /outcome-badge pending/);
        assert.doesNotMatch(target.innerHTML, /<img>|ui\.|summary\.|1 confirmadas/);
        open();
        assert.equal(active, 'workbench');
        assert.equal(state.assertionId, '2');
        assert.equal(state.filter, 'all');
        assert.equal(state.category, 'all');
        assert.equal(state.subtab, 'validators');
        assert.ok(state.detailOpen && state.reveal);
    }
});

test('phase 1 shows weighted tie, preselected discrepancy and provisional count', () => {
    const context = createContext('es');
    const data = result('UNKNOWN', 'NO_CONSENSUS', 'TRUE_FALSE_WEIGHT_TIE', {
        distribution: { raw_weight: { TRUE: 2, FALSE: 2, UNKNOWN: 0 } },
        indicators: { disagreement: true, preselected_disagreement: true, provisional: true, pending_count: 1 },
        details: [{ validator: 'local', result: 'TRUE', effective_weight: 2, preselected_domains: true }]
    });
    const html = context.renderConsensusDetail(data);
    assert.match(html, /mismo peso/);
    assert.match(html, /Discrepancia con el validador de dominios preseleccionados/);
    assert.match(html, /1 pendientes/);
    assert.match(html, /Dominios preseleccionados/);
});

test('summary counts, badges, filters and detail use the API category in both languages', () => {
    for (const language of ['en', 'es']) {
        const ctx = createContext(language);
        installSummaryFunction(ctx);
        ctx.getAssertionResult = (order, id) => order.assertion_results[id];
        ctx.orderValidationPending = () => false;
        vm.runInContext(functionBlock('assertionOutcome', 'activateOrderTab'), ctx);
        vm.runInContext(functionBlock('assertionFilterMatches', 'renderOrderWorkbench'), ctx);
        const percentages = { TRUE: 50, FALSE: 0, UNKNOWN: 50, PENDING: 0, FAILED: 0 };
        const results = {};
        for (const [index, category] of ctx.assessmentCategories().entries()) {
            const verdict = ['TRUE', 'TRUE', 'UNKNOWN', 'FALSE', 'FALSE'][index];
            results[index] = result(verdict, 'CONSENSUS', '', {
                assessment: { category, assigned: 3, completed: 3, validators: [], percentages, decisive_coverage: .5 }
            });
        }
        const order = { status: 'VALIDATED', assertion_results: results };
        const summary = ctx.buildVerificationSummary(order);
        for (const [id, data] of Object.entries(results)) {
            const outcome = ctx.assertionOutcome(order, id);
            const label = ctx.outcomeMeta(outcome).label;
            assert.equal(outcome, data.assessment.category);
            assert.equal(summary.categoryCounts[outcome], 1);
            assert.ok(ctx.assertionFilterMatches({ outcome }, outcome));
            assert.equal(ctx.decisionPresentation(data).title, label);
            const html = ctx.renderConsensusDetail(data);
            assert.ok(html.includes(label));
            assert.ok(html.includes(ctx.t('assessment.UNKNOWN') + ' 50 %'));
            assert.ok(html.includes(ctx.t('ui.definitive')));
        }
    }
});
