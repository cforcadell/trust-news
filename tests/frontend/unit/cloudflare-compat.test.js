const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.join(__dirname, '../../../web_classic');
const app = path.join(root, 'app');
const html = fs.readFileSync(path.join(app, 'index.html'), 'utf8');
const js = fs.readFileSync(path.join(app, 'js/app.js'), 'utf8');
const dockerfile = fs.readFileSync(path.join(root, 'Dockerfile'), 'utf8');
const cloudflare = fs.readFileSync(path.join(__dirname, '../../../docs/security/cloudflare-ux2-constraints.md'), 'utf8');

function referencedAssets() {
    const refs = [];
    for (const match of html.matchAll(/\b(?:src|href)="([^"]+)"/g)) refs.push({ ref: match[1], base: 'https://assermetry.com/gui/' });
    for (const file of ['css/style.css', 'css/ux2.css']) {
        const css = fs.readFileSync(path.join(app, file), 'utf8');
        for (const match of css.matchAll(/url\(\s*['"]?([^)'"\s]+)['"]?\s*\)/g)) refs.push({ ref: match[1], base: `https://assermetry.com/gui/${file}` });
    }
    return refs;
}

test('all static assets stay in /gui and Keycloak loads only from /auth', () => {
    assert.match(html, /<base href="\/gui\/">/);
    for (const { ref, base } of referencedAssets()) {
        if (ref.startsWith('#')) continue;
        const url = new URL(ref, base);
        assert.equal(url.origin, 'https://assermetry.com', ref);
        assert.ok(url.pathname.startsWith('/gui/') || url.pathname === '/auth/js/keycloak.js', ref);
    }
});

test('frontend API base and explicit methods satisfy BLOCK 2 and BLOCK 4', () => {
    assert.match(js, /const BACKEND_BASE = "\/backend";/);
    assert.match(js, /url: '\/auth'|url: "\/auth"/);
    const methods = [...js.matchAll(/method:\s*['"]([A-Z]+)['"]/g)].map(match => match[1]);
    assert.ok(methods.length > 0);
    for (const method of methods) assert.ok(['GET', 'HEAD', 'POST', 'OPTIONS', 'PUT'].includes(method), method);
    assert.doesNotMatch(js, /\/backend\/(?:docs|redoc|openapi\.json)/);
});

test('frontend image copies only reviewed runtime files', () => {
    const copies = [...dockerfile.matchAll(/^COPY\s+([^\n]+)$/gm)].map(match => match[1]);
    assert.ok(copies.length >= 4);
    const allowed = new Set(['index.html', 'js/i18n.js', 'js/app.js', 'css/style.css', 'css/ux2.css',
        'fonts/inter-latin-400-normal.woff2', 'fonts/inter-latin-500-normal.woff2',
        'fonts/inter-latin-600-normal.woff2', 'fonts/inter-latin-700-normal.woff2', 'img/assermetry_favicon.svg']);
    const copied = new Set();
    for (const line of copies) {
        const sources = line.trim().split(/\s+/).slice(0, -1);
        for (const source of sources) {
            assert.ok(source.startsWith('./app/'), source);
            const relative = source.slice('./app/'.length);
            assert.ok(allowed.has(relative), relative);
            assert.ok(fs.statSync(path.join(app, relative)).isFile(), relative);
            copied.add(relative);
        }
    }
    assert.deepEqual(copied, allowed);
});

test('all four owner-provided Cloudflare BLOCK expressions remain documented separately', () => {
    for (let number = 1; number <= 4; number++) assert.match(cloudflare, new RegExp(`^## BLOCK ${number}\\b`, 'm'));
    assert.match(cloudflare, /cf\.tls_client_auth\.cert_revoked/);
    assert.match(cloudflare, /"GET" "HEAD" "POST" "OPTIONS" "PUT"/);
});

test('navigation icons are local and keep translated names when collapsed', () => {
    const symbols = new Set(Array.from(html.matchAll(/<symbol id="(icon-[\w-]+)" viewBox="0 0 24 24">/g), m => m[1]));
    for (const [, ref] of (html + js).matchAll(/<use href="([^"]+)"/g)) {
        if (ref === '#${icon}') continue;
        assert.ok(ref.startsWith('#') && symbols.has(ref.slice(1)), ref);
    }
    for (const [, icon] of js.matchAll(/(?:EXT_ONLY_OFFICIAL|EXT_OFFICIAL_FIRST|LOCAL): "(icon-[\w-]+)"/g)) {
        assert.ok(symbols.has(icon), icon);
    }
    const items = html.match(/<button class="nav-btn[^\n]+/g);
    assert.ok(items.length > 0);
    for (const item of items) {
        assert.match(item, /data-i18n-aria-label="(nav\.\w+)"><svg class="icon" aria-hidden="true">.*<span data-i18n="\1">/);
    }
});
