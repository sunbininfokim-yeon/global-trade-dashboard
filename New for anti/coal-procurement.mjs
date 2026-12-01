// Thermochemical kcal/kg to GJ per metric tonne as received.
const KCAL_KG_TO_GJ_T = 0.004184;
const BASIS = ['GAR', 'NAR'];
const HBA_GRADES = [
    ['HBA', 6322], ['HBA I', 5300], ['HBA II', 4100], ['HBA III', 3400],
];
const ORIGINS = [
    '인도네시아', '호주', '남아프리카공화국', '콜롬비아', '미국', '캐나다', '모잠비크',
];
const isCost = (value) => Number.isFinite(value) && value >= 0;
const sameCost = (a, b) => Math.abs(a - b) <= Number.EPSILON * 8 * Math.max(1, Math.abs(a), Math.abs(b));

function quoteProblem(quote, basis) {
    if (!quote.eligible) return '구매 조건 미충족';
    if (!quote.origin.trim() || !quote.grade.trim()) return '원산지와 등급을 입력하세요.';
    if (quote.basis !== basis) return `열량 기준 불일치 (${quote.basis} 견적)`;
    if (!Number.isFinite(quote.kcal) || quote.kcal <= 0) return '실제 열량은 0보다 커야 합니다.';
    if (!isCost(quote.extra)) return '기타 비용은 0 이상이어야 합니다.';
    return '';
}

export function evaluateQuote(quote, basis) {
    const costEntered = [quote.fob, quote.freight, quote.extra].every(isCost);
    const sum = quote.fob + quote.freight + quote.extra;
    const landed = costEntered && Number.isFinite(sum) ? sum : null;
    const problem = quoteProblem(quote, basis);
    if (problem) return { landed, problem };
    if (landed === null) {
        return { problem: 'FOB와 해상운임을 각각 계산 가능한 범위에서 0 이상으로 입력하세요.' };
    }
    const energy = quote.kcal * KCAL_KG_TO_GJ_T;
    const unitCost = landed / energy;
    if (!energy || !Number.isFinite(unitCost)) return { landed, problem: '계산 가능한 범위의 값을 입력하세요.' };
    return { energy, landed, unitCost };
}

export function rankQuotes(quotes, basis) {
    const results = quotes.map((quote) => ({ quote, ...evaluateQuote(quote, basis) }));
    const ranked = results.filter((row) => !row.problem).sort((a, b) => a.unitCost - b.unitCost);
    ranked.forEach((row, index) => {
        const previous = ranked[index - 1];
        const tied = previous && sameCost(row.unitCost, ranked[previous.rank - 1].unitCost);
        row.rank = tied ? previous.rank : index + 1;
    });
    return [...ranked, ...results.filter((row) => row.problem)];
}

export function reverseQuote(quote, basis, target, variable) {
    const problem = quoteProblem(quote, basis);
    if (problem) return { problem };
    if (!isCost(target)) return { problem: '유효한 목표 단가를 선택하세요.' };
    const fixed = variable === 'fob' ? quote.freight : quote.fob;
    const fixedName = variable === 'fob' ? '해상운임' : 'FOB';
    if (!isCost(fixed)) return { problem: `고정 비용인 ${fixedName}을(를) 0 이상으로 입력하세요.` };
    const energy = quote.kcal * KCAL_KG_TO_GJ_T;
    const budget = target * energy;
    const fixedTotal = fixed + quote.extra;
    if (!energy || !Number.isFinite(budget) || !Number.isFinite(fixedTotal)) {
        return { problem: '계산 가능한 범위의 값을 입력하세요.' };
    }
    const headroom = sameCost(budget, fixedTotal) ? 0 : budget - fixedTotal;
    if (headroom < 0) return { shortfall: -headroom };
    // Bid in whole cents. Avoid treating a floating-point cent (e.g. 32.999…)
    // as a real fractional cent, but always round an actual fraction down.
    const cents = headroom * 100;
    const nearest = Math.round(cents);
    if (!Number.isSafeInteger(nearest)) return { problem: '계산 가능한 범위의 값을 입력하세요.' };
    const ceiling = (sameCost(cents, nearest) ? nearest : Math.floor(cents)) / 100;
    const entered = quote[variable];
    return {
        ceiling,
        aboveCeiling: isCost(entered) && entered > ceiling && !sameCost(entered, ceiling),
    };
}

const esc = (value) => String(value).replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
})[char]);
const formatters = new Map([2, 3, 4].map((digits) => [digits, new Intl.NumberFormat('ko-KR', {
    minimumFractionDigits: digits, maximumFractionDigits: digits,
})]));
const fmt = (value, digits = 2) => formatters.get(digits).format(value);
const option = (value, text = value) => `<option value="${esc(value)}">${esc(text)}</option>`;
const numberInput = (name, min = 0) => `<input data-field="${name}" type="number" step="any" min="${min}" inputmode="decimal">`;

const calculatorHtml = `
    <details>
        <summary>발전용 석탄 조달 경제성</summary>
        <div class="cp-body">
            <p class="cp-note">같은 도착항과 인도 시점의 견적을 비교하세요. 단위는 미 달러와 미터톤입니다. 보험·하역·내륙운송 등 반영할 항목을 기타 비용에 합산하세요.</p>
            <label class="cp-field">비교 열량 기준
                <select data-field="basis">${BASIS.map((basis) => option(basis)).join('')}</select>
            </label>
            <p class="cp-note">GAR은 인수 기준 총발열량, NAR은 인수 기준 순발열량입니다. 비교 기준과 같은 실제 열량을 입력하세요. 황분·회분 등 계약 조건은 견적별로 확인하세요.</p>
            <details class="cp-hba">
                <summary>인도네시아 HBA 기준 등급</summary>
                <ul>${HBA_GRADES.map(([grade, kcal]) => `<li>${grade} · ${kcal.toLocaleString('ko-KR')} kcal/kg GAR</li>`).join('')}</ul>
                <p class="cp-note">인도네시아 에너지광물자원부(ESDM) 공시의 기준 열량입니다. 실제 계약 열량과 FOB 견적은 공급자가 제시한 값을 별도로 입력하세요.</p>
            </details>
            <datalist id="cp-origins">${ORIGINS.map((origin) => option(origin)).join('')}</datalist>
            <div class="cp-quotes"></div>
            <button type="button" data-action="add">+ 견적 추가</button>
            <section aria-labelledby="cp-ranking-title">
                <h3 id="cp-ranking-title">도착원가 비교</h3>
                <p class="cp-note">도착원가 = FOB + 운임 + 기타 비용. 에너지 단가 = 도착원가(USD/t) ÷ 열량(GJ/t).</p>
                <div class="cp-ranking"></div>
            </section>
            <section aria-labelledby="cp-reverse-title">
                <h3 id="cp-reverse-title">목표 단가에 맞는 상한 역산</h3>
                <div class="cp-fields">
                    <label class="cp-field">목표 방식
                        <select data-field="targetMode">
                            <option value="manual">직접 입력</option>
                            <option value="best">최저가 견적과 일치</option>
                            <option value="quote">선택한 견적과 일치</option>
                        </select>
                    </label>
                    <label class="cp-field" data-target-input="manual">목표 단가 (USD/GJ)${numberInput('target')}</label>
                    <label class="cp-field" data-target-input="quote" hidden>기준 견적<select data-field="reference"></select></label>
                    <label class="cp-field">구할 비용
                        <select data-field="variable"><option value="fob">최대 FOB</option><option value="freight">최대 해상운임</option></select>
                    </label>
                </div>
                <p class="cp-note">구할 항목은 비워둘 수 있습니다. 고정 비용을 빼고 남은 금액을 센트 단위로 내림합니다.</p>
                <div class="cp-inverse"></div>
            </section>
        </div>
    </details>`;

const quoteHtml = (id) => `
    <fieldset class="cp-quote" data-quote="${id}">
        <legend>견적 ${id}</legend>
        <div class="cp-fields">
            <label class="cp-field">원산지<input data-field="origin" list="cp-origins" autocomplete="off"></label>
            <label class="cp-field" data-hba-preset hidden>인도네시아 등급
                <select data-field="preset">
                    ${option('', '직접 입력')}
                    ${HBA_GRADES.map(([grade, kcal]) => option(grade, `${grade} · ${kcal.toLocaleString('ko-KR')} GAR`)).join('')}
                </select>
            </label>
            <label class="cp-field">등급 / 규격<input data-field="grade" autocomplete="off"></label>
            <label class="cp-field">실제 열량 (kcal/kg)${numberInput('kcal')}</label>
            <label class="cp-field">견적 열량 기준<select data-field="basis">${BASIS.map((item) => option(item)).join('')}</select></label>
            <label class="cp-field">FOB (USD/t)${numberInput('fob')}</label>
            <label class="cp-field">해상운임 (USD/t)${numberInput('freight')}</label>
            <label class="cp-field">기타 비용 (USD/t)<input data-field="extra" type="number" step="any" min="0" inputmode="decimal" placeholder="0"></label>
        </div>
        <div class="cp-quote-actions">
            <label><input type="checkbox" data-field="eligible" checked> 구매 조건 충족</label>
            <button type="button" data-action="remove" aria-label="견적 ${id} 삭제">삭제</button>
        </div>
    </fieldset>`;

function readNumber(input, blank = NaN) {
    return input.value === '' && !input.validity.badInput ? blank : input.valueAsNumber;
}

function readQuote(fieldset) {
    const field = (name) => fieldset.querySelector(`[data-field="${name}"]`);
    const origin = field('origin').value.trim();
    const grade = field('grade').value.trim();
    const indonesia = ['인도네시아', 'indonesia'].includes(origin.toLowerCase());
    fieldset.querySelector('[data-hba-preset]').hidden = !indonesia;
    field('preset').value = indonesia && HBA_GRADES.some(([name]) => name === grade) ? grade : '';
    return {
        id: fieldset.dataset.quote, origin, grade,
        kcal: readNumber(field('kcal')), basis: field('basis').value,
        fob: readNumber(field('fob')), freight: readNumber(field('freight')), extra: readNumber(field('extra'), 0),
        eligible: field('eligible').checked,
    };
}

function quoteLabel({ origin, grade, id }) {
    return [`견적 ${id}`, origin, grade].filter(Boolean).join(' · ');
}

function updateResults(host) {
    const body = host.querySelector('.cp-body');
    const field = (name) => body.querySelector(`:scope > label [data-field="${name}"], section [data-field="${name}"]`);
    const basis = field('basis').value;
    const quotes = [...body.querySelectorAll('[data-quote]')].map(readQuote);
    const results = rankQuotes(quotes, basis);
    const mode = field('targetMode').value;
    const variable = field('variable').value;
    const reference = field('reference');
    const previous = reference.value;
    body.querySelector('[data-target-input="manual"]').hidden = mode !== 'manual';
    body.querySelector('[data-target-input="quote"]').hidden = mode !== 'quote';
    reference.innerHTML = option('', '기준 견적 선택') + results.filter((row) => row.rank)
        .map(({ quote }) => option(quote.id, quoteLabel(quote))).join('');
    if (results.some((row) => row.rank && row.quote.id === previous)) reference.value = previous;
    const matching = mode === 'best' ? results.find((row) => row.rank === 1)
        : results.find((row) => row.rank && row.quote.id === reference.value);
    const target = mode === 'manual' ? readNumber(field('target')) : matching?.unitCost;
    const list = (rows) => `<ul class="cp-results-list">${rows.join('')}</ul>`;
    const rowHtml = (label, message, best = false) => `<li${best ? ' class="cp-best"' : ''}>
        <strong>${esc(label)}</strong><span>${message}</span></li>`;

    body.querySelector('.cp-ranking').innerHTML = results.length ? list(results.map((row) => {
        const landedText = Number.isFinite(row.landed) ? `${fmt(row.landed)} USD/t` : '';
        const description = row.problem
            ? [landedText, row.problem].filter(Boolean).join(' · ')
            : `${fmt(row.unitCost, 4)} USD/GJ ${basis} · ${landedText} · ${fmt(row.energy, 3)} GJ/t`;
        const rank = row.rank === 1 ? '최저 · ' : row.rank ? `${row.rank}위 · ` : '비교 제외 · ';
        return rowHtml(quoteLabel(row.quote), rank + esc(description), row.rank === 1);
    })) : '<p class="cp-note">견적을 추가하면 비교 결과가 표시됩니다.</p>';

    let inverse = '<p class="cp-note">목표 단가를 0 이상으로 입력하세요.</p>';
    if (mode === 'quote') inverse = '<p class="cp-note">같은 열량 기준의 완성된 견적을 선택하세요.</p>';
    if (mode === 'best') inverse = '<p class="cp-note">같은 열량 기준의 완성된 견적이 한 건 이상 필요합니다.</p>';
    if (isCost(target)) {
        const label = variable === 'fob' ? '최대 FOB' : '최대 해상운임';
        const candidates = quotes.filter((quote) => mode === 'manual' || quote.id !== matching?.quote.id);
        inverse = `<p class="cp-note">목표 ${fmt(target, 4)} USD/GJ ${basis}${mode === 'manual' ? '' : ` · ${esc(quoteLabel(matching.quote))}`}</p>`;
        inverse += candidates.length ? list(candidates.map((quote) => {
            const result = reverseQuote(quote, basis, target, variable);
            if (result.problem) return rowHtml(quoteLabel(quote), esc(result.problem));
            if (result.shortfall) {
                const gap = result.shortfall < .01 ? '0.01 미만' : fmt(result.shortfall);
                return rowHtml(quoteLabel(quote), `달성 불가 · 고정 비용만으로 목표를 ${gap} USD/t 초과`);
            }
            return rowHtml(quoteLabel(quote), `${label} ${fmt(result.ceiling)} USD/t${result.aboveCeiling ? ' · 입력 금액이 상한 초과' : ''}`);
        })) : '<p class="cp-note">역산할 견적을 추가하세요.</p>';
    }
    body.querySelector('.cp-inverse').innerHTML = inverse;
}

const styles = `
    [data-coal-procurement] { color: #e2e8f0; margin: 0 0 14px; border: 1px solid #334155; border-radius: 8px; background: #111827; overflow-wrap: anywhere; }
    [data-coal-procurement] > details > summary { color: #bae6fd; font-size: 13px; font-weight: 700; padding: 10px; cursor: pointer; }
    [data-coal-procurement] .cp-body { display: grid; gap: 8px; padding: 0 10px 10px; font-size: 12px; }
    [data-coal-procurement] .cp-note { color: #cbd5e1; font-size: 11px; line-height: 1.45; margin: 0; }
    [data-coal-procurement] .cp-hba > summary { cursor: pointer; color: #bae6fd; }
    [data-coal-procurement] .cp-hba ul { padding-left: 18px; margin: 4px 0; }
    [data-coal-procurement] .cp-fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(105px, 100%), 1fr)); gap: 6px; }
    [data-coal-procurement] .cp-field { display: grid; gap: 3px; font-size: 11px; min-width: 0; }
    [data-coal-procurement] [hidden] { display: none; }
    [data-coal-procurement] input:not([type="checkbox"]), [data-coal-procurement] select,
    [data-coal-procurement] button { color-scheme: dark; min-height: 30px; min-width: 0; border: 1px solid #64748b; border-radius: 4px; background: #0f172a; color: #f1f5f9; padding: 4px 6px; font: inherit; }
    [data-coal-procurement] button { cursor: pointer; }
    [data-coal-procurement] button:focus-visible, [data-coal-procurement] input:focus-visible,
    [data-coal-procurement] select:focus-visible, [data-coal-procurement] summary:focus-visible { outline: 2px solid #7dd3fc; outline-offset: 2px; }
    [data-coal-procurement] .cp-quote { min-width: 0; border: 1px solid #475569; border-radius: 6px; padding: 6px; margin: 0 0 6px; }
    [data-coal-procurement] .cp-quote legend { padding: 0 4px; }
    [data-coal-procurement] .cp-quote-actions { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 4px; margin-top: 6px; }
    [data-coal-procurement] h3 { margin: 6px 0 4px; font-size: 12px; color: #bae6fd; }
    [data-coal-procurement] .cp-results-list { list-style: none; padding: 0; margin: 4px 0 0; }
    [data-coal-procurement] .cp-results-list li { display: grid; gap: 3px; padding: 4px 0; border-top: 1px solid #334155; }
    [data-coal-procurement] .cp-best { color: #86efac; }
`;

function mount(host) {
    host.innerHTML = calculatorHtml;
    const css = document.createElement('style');
    css.textContent = styles;
    document.head.append(css);
    const quotes = host.querySelector('.cp-quotes');
    const basisField = host.querySelector('.cp-body > label select');
    let nextId = 1;
    function addQuote() {
        quotes.insertAdjacentHTML('beforeend', quoteHtml(nextId++));
        const row = quotes.lastElementChild;
        row.querySelector('[data-field="basis"]').value = basisField.value;
        return row;
    }
    addQuote();
    addQuote();
    host.addEventListener('input', (event) => {
        if (!event.target.matches('input, select')) return;
        if (event.target.dataset.field === 'preset') {
            event.target.closest('[data-quote]').querySelector('[data-field="grade"]').value = event.target.value;
        }
        updateResults(host);
    });
    host.addEventListener('click', (event) => {
        const action = event.target.closest('[data-action]')?.dataset.action;
        if (action === 'add') {
            addQuote().querySelector('[data-field="origin"]').focus();
        } else if (action === 'remove') {
            const row = event.target.closest('[data-quote]');
            const nextFocus = row.nextElementSibling || row.previousElementSibling;
            row.remove();
            (nextFocus?.querySelector('[data-action="remove"]') || host.querySelector('[data-action="add"]')).focus();
        } else {
            return;
        }
        updateResults(host);
    });
    updateResults(host);
}

function init() {
    const news = document.getElementById('news-content');
    const title = document.getElementById('current-view-title');
    if (!news || !title) return;
    const host = document.createElement('div');
    host.dataset.coalProcurement = '';
    host.hidden = true;
    news.before(host);

    // The dashboard rebuilds news-content for commodity and country transitions.
    // Keep the inputs in a sibling so they survive route loads and country visits.
    const sync = () => {
        const visible = typeof currentCommodity !== 'undefined' && currentCommodity === 'thermal_coal'
            && (typeof tradeFocusCountry === 'undefined' || !tradeFocusCountry);
        if (visible && !host.firstChild) mount(host);
        host.hidden = !visible;
    };
    const observer = new MutationObserver(sync);
    observer.observe(news, { childList: true });
    observer.observe(title, { childList: true });
    sync();
}

if (typeof document !== 'undefined') init();
