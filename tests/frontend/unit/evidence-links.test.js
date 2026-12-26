const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

// Exercise the actual rendering functions without booting the application.
const source = fs.readFileSync(path.join(__dirname, '../../../web_classic/app/js/app.js'), 'utf8');
const context = vm.createContext({ URL, t: key => key });
for (const name of ['escapeHTML', 'safeText', 'compactText', 'validationEvidenceItems', 'validationEvidenceGroups', 'validationEvidenceSelection',
    'isGenericEvidenceLabel', 'evidenceUrlHost', 'safeEvidenceUrl',
    'firstEvidenceContextText', 'evidenceDisplayTitle', 'evidenceDecisionText',
    'evidenceSupportsLabel', 'evidenceAcquisitionLabel', 'evidenceValidationResult', 'renderEvidenceValidationBadge',
    'normalizeEvidenceStrategy', 'evidenceStrategyStatus', 'evidenceStrategyInfoForValidation',
    'selectedDomainName', 'renderSelectedDomains', 'renderEvidenceLinks']) {
    const start = source.indexOf(`function ${name}(`);
    assert.ok(start >= 0, `Missing function ${name}`);
    const end = source.indexOf('\n}', start) + 2;
    vm.runInContext(source.slice(start, end), context);
}

for (const name of ['validatorTypeId', 'validatorTypeLabel', 'validatorIdentityIcons', 'renderValidatorsTable']) {
    const start = source.indexOf(`function ${name}(`);
    assert.ok(start >= 0, `Missing function ${name}`);
    const end = source.indexOf('\n}', start) + 2;
    vm.runInContext(source.slice(start, end), context);
}
context.renderValidatorCategories = () => 'Category';
context.shortValue = value => String(value);
context.validatorHashForJs = value => String(value);

test('validator identity icons distinguish each source policy in validation and catalog', () => {
    const policies = [
        ['EXT_ONLY_OFFICIAL', 'icon-official-only'],
        ['EXT_OFFICIAL_FIRST', 'icon-official-first'],
        ['LOCAL', 'icon-preselected-domains']
    ];
    for (const [strategy, icon] of policies) {
        const info = { validator_config: { config: { type: 3, evidence_search_strategy: strategy } } };
        const recorded = context.evidenceStrategyInfoForValidation(info);
        const validationIcon = context.validatorIdentityIcons(3, recorded.strategy);
        const catalog = context.renderValidatorsTable([{ validator: 'worker', config: { name: 'Worker', type: 3, evidence_search_strategy: strategy } }]);
        assert.match(validationIcon, new RegExp(icon));
        assert.match(catalog, new RegExp(icon));
        assert.match(validationIcon, new RegExp(`aria-label="ui.sourcePolicies.${strategy}.label"`));
    }
    assert.doesNotMatch(context.validatorIdentityIcons(1, 'LOCAL'), /icon-preselected-domains/);
    assert.match(context.validatorIdentityIcons(5), /icon-user/);
    assert.equal(context.validatorIdentityIcons(null, 'LOCAL'), '');
});

for (const url of ['javascript:alert(1)', 'data:text/html,<script>alert(1)</script>',
    'file:///tmp/test', '//example.test', 'https://[invalid', 'https://user@',
    'https://exa mple.com', 'https://example.test:invalid', 'https://example.test:99999',
    'https:///example.test', 'https://exa\nmple.test', 'https://example.test\\evil',
    'https://%20.test']) {
    test(`renders unsafe URL as inert text: ${JSON.stringify(url)}`, () => {
        for (const key of ['url', 'source_url', 'url_text', 'source_url_text']) {
            const html = context.renderEvidenceLinks({ sources: [{ [key]: url, title: '<img src=x onerror=alert(1)>', quote: 'Fragmento' }] });
            assert.doesNotMatch(html, /<a\b|<script\b|<img\b/);
            assert.ok(html.includes(context.safeText(url)));
            assert.ok(html.includes('Fragmento'));
        }
    });
}

test('HTTP(S) sources remain escaped clickable links', () => {
    for (const url of ['http://example.test/article', 'https://example.test/?a=1&b=2', 'https://[::1]:8443/article']) {
        const html = context.renderEvidenceLinks({ evidence_used: [{ source_url: url, title: 'Fuente' }] });
        assert.ok(html.includes(`href="${context.safeText(new URL(url).href)}"`));
        assert.ok(html.includes('rel="noopener noreferrer"'));
    }
});

test('server display-only fields never become links, even with an HTTP URL', () => {
    const html = context.renderEvidenceLinks({ sources: [{ url_text: 'https://example.test' }] });
    assert.doesNotMatch(html, /<a\b/);
    assert.ok(html.includes('https://example.test'));
});

test('retrieved evidence is explicitly distinguished from evidence used', () => {
    const retrieved = [{
        source_id: 'source-1',
        url: 'https://example.test/report',
        snippet: 'Retrieved text'
    }];
    const html = context.renderEvidenceLinks({
        evidence_used: [],
        evidence_search_response: { evidences: retrieved }
    });

    assert.ok(html.includes('ui.retrievedEvidenceNotUsed'));
    assert.ok(html.includes('Retrieved text'));
    assert.doesNotMatch(html, /ui\.usedEvidence/);
});

test('used and retrieved evidence remain separately accessible', () => {
    const html = context.renderEvidenceLinks({
        evidence_used: [{ url: 'https://example.test/used', evidence_text: 'Used text' }],
        evidence_search_response: {
            evidences: [{ url: 'https://example.test/retrieved', snippet: 'Retrieved text' }]
        }
    });

    assert.ok(html.includes('ui.usedEvidence'));
    assert.ok(html.includes('Used text'));
    assert.ok(html.includes('ui.retrievedEvidenceNotUsed'));
    assert.ok(html.includes('Retrieved text'));
});

test('retrieved document provenance is visible without making it a verified citation', () => {
    const html = context.renderEvidenceLinks({
        evidence_search_response: { evidences: [{
            url: 'https://example.test/report', snippet: 'Excerpt',
            document_provenance: { method: 'provider_search_text', freshness_status: 'UNKNOWN' }
        }] }
    });
    assert.ok(html.includes('ui.retrievedEvidenceNotUsed'));
    assert.ok(html.includes('ui.evidenceProviderText'));
    assert.ok(html.includes('ui.evidenceFreshnessUnknown'));
});

test('provider extraction and document cache have distinct visible labels', () => {
    for (const [method, freshness, methodLabel, freshnessLabel] of [
        ['provider_extract', 'OBSERVED_NOW', 'ui.evidenceProviderExtract', 'ui.evidenceObservedAtRetrieval'],
        ['document_cache', 'CACHED_KNOWN_AGE', 'ui.evidenceDocumentCache', 'ui.evidenceCachedKnownAge']
    ]) {
        const html = context.renderEvidenceLinks({
            evidence_search_response: { evidences: [{
                url: 'https://example.test/report', snippet: 'Excerpt',
                document_provenance: { method, freshness_status: freshness }
            }] }
        });
        assert.ok(html.includes(methodLabel));
        assert.ok(html.includes(freshnessLabel));
    }
});

test('provider-declared sources are explicitly shown as unverified', () => {
    const info = {
        sources_declared: [{ url: 'https://example.test/provider', evidence_text: 'Provider text' }],
        evidence_validation: {
            status: 'UNVERIFIED',
            basis: 'PROVIDER_SEARCH_UNVERIFIED',
            original_verdict: 'TRUE',
            effective_verdict: 'TRUE'
        }
    };

    const evidenceHtml = context.renderEvidenceLinks(info);
    const badgeHtml = context.renderEvidenceValidationBadge(info);
    assert.ok(evidenceHtml.includes('ui.providerDeclaredSources'));
    assert.ok(evidenceHtml.includes('Provider text'));
    assert.ok(badgeHtml.includes('ui.providerSearchUnverified'));
    assert.ok(badgeHtml.includes('TRUE → TRUE'));
});

test('no support does not imply contradiction and full evidence stays accessible', () => {
    const quote = 'A'.repeat(300) + ' <tail>';
    const html = context.renderEvidenceLinks({ evidence_used: [{
        url: 'https://news.example.org/path', published_at: '2026-03-10',
        title: 'Source', quote, supports: false
    }] });
    assert.match(html, /news\.example\.org · 2026-03-10 · ui.noSupport/);
    assert.doesNotMatch(html, /contradice|contradicts|<tail>/);
    assert.ok(html.includes(context.safeText(quote)));
    assert.equal(context.evidenceSupportsLabel(null), '');
});

test('untitled source uses its host once and keeps the full URL after the extract', () => {
    const html = context.renderEvidenceLinks({ evidence_used: [{
        url: 'https://example.test/document', quote: 'Pasaje de la fuente', published_at: '2026-03-10'
    }] });
    assert.match(html, />example\.test<svg class="icon" aria-hidden="true"><use href="#icon-external"/);
    assert.match(html, /class="evidence-byline">2026-03-10</);
    assert.ok(html.indexOf('Pasaje de la fuente') < html.indexOf('class="evidence-url"'));
    assert.match(html, /<summary>URL<\/summary>https:\/\/example\.test\/document/);
});

test('LOCAL presents only selected domains, in order, independently of cited and retrieved sources', () => {
    const info = {
        validator_config: { config: { evidence_search_strategy: 'EXT_ONLY_OFFICIAL' } },
        evidence_search_response: {
            domain_resolution: { strategy: 'LOCAL', selected_domains: ['WWW.stats.test', 'stats.test', 'regional.test'] },
            route: { sources: [
                { domain: 'other.test', reason: 'Extra candidate' },
                { domain: 'stats.test', source_type: 'STATISTICAL_OFFICE', authority_level: 'NATIONAL_PRIMARY', reason: 'Publishes <figures>' }
            ] },
            evidences: [{ url: 'https://retrieved.test' }]
        },
        evidence_used: [{ url: 'https://used.test' }]
    };
    const html = context.renderEvidenceLinks(info);
    assert.match(html, /LOCAL.label \(2\).*stats.test, regional.test/);
    assert.match(html, /STATISTICAL OFFICE · NATIONAL PRIMARY/);
    assert.match(html, /Publishes &lt;figures&gt;/);
    assert.doesNotMatch(html, /other\.test|Extra candidate/);
    assert.match(html, /retrieved\.test/);
    assert.match(html, /used\.test/);
    assert.equal(context.validationEvidenceItems(info).length, 1);
});

test('legacy payloads respect the local domain limit and never turn router text into links', () => {
    const html = context.renderEvidenceLinks({ payload: {
        search_policy: { strategy: 'LOCAL', preferred_sources: [], max_domains: 1 },
        evidence_search_response: { route: { sources: [
            { domain: 'javascript:alert(1)' }, { domain: '<bad.test>' },
            { domain: 'a.test', reason: '<img src=x onerror=alert(1)>' }, { domain: 'b.test' }
        ] } }
    } });
    assert.match(html, /<strong>a.test<\/strong>/);
    assert.match(html, /&lt;img/);
    assert.doesNotMatch(html, /<img|<a\b|javascript:|bad\.test|b\.test/);
    assert.match(html, /ui.noDocumentaryEvidence/);
});

test('LOCAL distinguishes a skipped search from missing history and never promotes evidence hosts', () => {
    const local = { search_policy: { strategy: 'LOCAL' } };
    assert.match(context.renderEvidenceLinks(local), /ui.domainsNotRecorded/);
    assert.match(context.renderEvidenceLinks({ evidence_search_response: { search_skipped: 'no_eligible_local_sources' } }), /ui.noEligibleDomains/);
    const empty = context.renderEvidenceLinks({ ...local, evidence_search_response: {
        domain_resolution: { selected_domains: [] }, route: { sources: [{ domain: 'ignored.test' }] }
    } });
    assert.match(empty, /ui.noEligibleDomains/);
    assert.doesNotMatch(empty, /ignored.test/);
    const legacy = context.renderEvidenceLinks({ ...local, evidence_used: [{ url: 'https://used.test' }] });
    assert.match(legacy, /ui.domainsNotRecorded/);
    assert.doesNotMatch(legacy, /class="validator-evidence-summary selected-domains"/);
});

test('external execution policies override current LOCAL configuration and hide preselection', () => {
    for (const strategy of ['EXT_ONLY_OFFICIAL', 'EXT_OFFICIAL_FIRST']) {
        assert.equal(context.renderEvidenceLinks({
            config: { evidence_search_strategy: 'LOCAL' },
            evidence_search_response: { search_policy: { strategy }, domain_resolution: { selected_domains: [] } }
        }), '');
    }
});
