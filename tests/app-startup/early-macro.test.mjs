// Run: node --test tests/app-startup/*.test.mjs
// 지표 자료(window.MacroData)가 app.js 보다 먼저 도착해도 app.js 가 끝까지 실행돼야 한다.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const src = readFileSync(new URL('../../New for anti/app.js', import.meta.url), 'utf8');

test('the start-up initApp() call runs after everything it draws with', () => {
    const calls = [...src.matchAll(/^(?:if \(window\.MacroData\) (?:\{\s*)?)window\.initApp\(\);/gm)];
    assert.equal(calls.length, 1);
    for (const name of ['signalEls', 'SIGNAL_PAGES', 'signalBuildPage', 'signalShowPage', 'signalRenderDots']) {
        const at = src.search(new RegExp(`^const ${name} = `, 'm'));
        assert.ok(at >= 0, `${name} not found`);
        assert.ok(at < calls[0].index, `${name} is defined after the start-up call`);
    }
    assert.ok(calls[0].index > src.search(/^initSignalPanel\(\);/m));
});
