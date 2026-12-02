// Thermochemical kcal/kg to GJ per metric tonne as received.
const KCAL_KG_TO_GJ_T = 0.004184;
const BASIS = ['NAR', 'GAR'];
const HBA_GRADES = [
    ['HBA', 6322], ['HBA I', 5300], ['HBA II', 4100], ['HBA III', 3400],
];
// Reference voyages to Gwangyang (KRKAN). Distances in nautical miles from
// searoute-py 1.4.3 port coordinates and maritime graph, excluding the
// Northwest Passage, rounded to the nearest 10 nautical miles.
const ROUTES = [
    { origin: '인도네시아', aliases: ['indonesia'], port: '발릭파판', nm: 2570 },
    { origin: '호주', aliases: ['australia'], port: '뉴캐슬', nm: 4550 },
    { origin: '남아프리카공화국', aliases: ['남아공', 'south africa'], port: '리처즈베이', nm: 7320 },
    { origin: '콜롬비아', aliases: ['colombia'], port: '푸에르토 볼리바르', nm: 9120 },
    { origin: '미국', aliases: ['usa', 'united states', 'us'], port: '햄프턴로즈', nm: 10100 },
    { origin: '캐나다', aliases: ['canada'], port: '밴쿠버', nm: 4800 },
    { origin: '모잠비크', aliases: ['mozambique'], port: '나칼라', nm: 6800 },
    { origin: '말레이시아', aliases: ['malaysia'], port: '포트클랑', nm: 2720 },
    { origin: '베트남', aliases: ['vietnam', 'viet nam'], port: '까이멥', nm: 1920 },
];
const ORIGINS = [...ROUTES.map(({ origin }) => origin), '대한민국'];
const DEFAULT_SPEED = 12;
const DEFAULT_PORT_DAYS = 3;
const FUELS = {
    coal: { label: '유연탄 (기준 연료)', check: '성적서의 NAR, 수분, 회분, 황분과 공장 구매 규격을 확인하세요.' },
    pks: { label: '팜핵 껍질 (PKS)', check: '수분·이물질·저장 조건과 원산지·통관 서류를 확인하세요.' },
    pellet: { label: '목재펠릿', check: '합법벌채 입증과 규격·품질검사 요건, 수분·회분을 확인하세요.' },
    petcoke: { label: '연료용 석유코크스', check: '화석연료입니다. 황분·금속 성분·분쇄성과 공장 배출 조건을 확인하세요.' },
    srf: { label: '고형연료 (SRF·RDF)', check: '실물에 따른 폐기물·고형연료제품 분류와 수입 절차, 염소·중금속·투입 조건을 확인하세요.' },
    biosrf: { label: '바이오 고형연료 (Bio-SRF)', check: '실물에 따른 폐기물·고형연료제품 분류와 수입 절차, 수분·회분·염소를 확인하세요.' },
    tire: { label: '소성로 연료용 폐타이어', check: '연료용 폐타이어는 수입금지 품목에 해당합니다. 국내 조달을 비교할 수 있습니다.', domesticOnly: true },
    recycledOil: { label: '재생연료유', check: '제품·폐기물 분류, 품질·저장 및 공장 허가 조건을 확인하세요.' },
    other: { label: '기타 연료', check: '공급자 성적서, 소성로 투입 조건과 통관 서류를 확인하세요.' },
};
const isCost = (value) => Number.isFinite(value) && value >= 0;
const sameCost = (a, b) => Math.abs(a - b) <= Number.EPSILON * 8 * Math.max(1, Math.abs(a), Math.abs(b));

function quoteProblem(quote, basis, adjusted) {
    if (!quote.kiln && !quote.eligible) return '구매 조건 미충족';
    if (quote.kiln && !quote.domestic && FUELS[quote.fuel]?.domesticOnly) return '수입 불가 · 국내 조달로 비교';
    if (!quote.origin.trim() || !quote.grade.trim()) return '원산지와 등급을 입력하세요.';
    if (quote.basis !== basis) return `열량 기준 불일치 (${quote.basis} 견적)`;
    if (!Number.isFinite(quote.kcal) || quote.kcal <= 0) return '실제 열량은 0보다 커야 합니다.';
    if (!isCost(quote.extra)) return '기타 비용은 0 이상이어야 합니다.';
    if (adjusted && !validHeatFactor(quote.usablePct)) {
        return '공정 열반영률을 0% 초과 100% 이하로 입력하세요.';
    }
    return '';
}

function procurementHold(quote) {
    if (!quote.kiln) return '';
    if (!quote.eligible) return '공장 수용 및 구매 규격 확인 필요';
    if (!quote.domestic && !quote.importVerified) return '통관·수입 요건 확인 필요';
    return '';
}

const validHeatFactor = (value) => Number.isFinite(value) && value > 0 && value <= 100;

function costEnergy(quote, adjusted) {
    const heat = quote.kcal * KCAL_KG_TO_GJ_T;
    return adjusted ? heat * (quote.usablePct / 100) : heat;
}

export function shipmentTotals(row, tonnes) {
    if (!Number.isFinite(tonnes) || tonnes <= 0 || !isCost(row.landed)) return null;
    const spend = tonnes * row.landed;
    const energy = tonnes * row.energy;
    if (!Number.isFinite(spend)) return null;
    return { spend, energy: Number.isFinite(energy) ? energy : null };
}

export function deliveryEstimate(quote, { speed = DEFAULT_SPEED, portDays = DEFAULT_PORT_DAYS } = {}) {
    if (quote.leadDays != null) {
        return isCost(quote.leadDays) ? { days: quote.leadDays, kind: 'quote' } : { invalid: true };
    }
    if (quote.domestic) return null;
    const name = quote.origin.trim().toLowerCase();
    const defaultRoute = ROUTES.find((route) => route.origin === name || route.aliases.includes(name));
    const manualDistance = quote.distanceNm != null;
    const distance = manualDistance ? quote.distanceNm : defaultRoute?.nm;
    if (distance == null) return null;
    if (!Number.isFinite(distance) || distance <= 0 || !Number.isFinite(speed) || speed <= 0 || !isCost(portDays)) {
        return { invalid: true };
    }
    const days = distance / (24 * speed) + portDays;
    if (!Number.isFinite(days)) return { invalid: true };
    return { days, distance, kind: manualDistance ? 'distance' : 'default', port: defaultRoute?.port };
}

function volumeCheck(quote, tonnes) {
    if (!Number.isFinite(tonnes) || tonnes <= 0) return '';
    if (quote.domestic) return '국내 견적 · 수입 순위 제외';
    if (quote.availableTonnes == null) return '';
    if (!isCost(quote.availableTonnes)) return '공급 가능 물량 확인 필요';
    return quote.availableTonnes < tonnes ? '공급 가능 물량 부족' : '';
}

export function evaluateQuote(quote, basis, { adjusted = false } = {}) {
    const costEntered = [quote.fob, quote.freight, quote.extra].every(isCost);
    const sum = quote.fob + quote.freight + quote.extra;
    const landed = costEntered && Number.isFinite(sum) ? sum : null;
    const problem = quoteProblem(quote, basis, adjusted);
    if (problem) return { landed, problem };
    if (landed === null) {
        return { problem: 'FOB와 해상운임을 각각 계산 가능한 범위에서 0 이상으로 입력하세요.' };
    }
    const energy = costEnergy(quote, adjusted);
    const unitCost = landed / energy;
    if (!energy || !Number.isFinite(unitCost)) return { landed, problem: '계산 가능한 범위의 값을 입력하세요.' };
    const adjustedCost = quote.kiln && validHeatFactor(quote.usablePct) ? landed / costEnergy(quote, true) : null;
    return { energy, landed, unitCost, adjustedCost, hold: procurementHold(quote) };
}

export function rankQuotes(quotes, basis, { tonnes, adjusted = false } = {}) {
    const results = quotes.map((quote) => {
        const evaluated = evaluateQuote(quote, basis, { adjusted });
        return { quote, ...evaluated, hold: evaluated.hold || volumeCheck(quote, tonnes) };
    });
    const ranked = results.filter((row) => !row.problem && !row.hold).sort((a, b) => a.unitCost - b.unitCost);
    ranked.forEach((row, index) => {
        const previous = ranked[index - 1];
        const tied = previous && sameCost(row.unitCost, ranked[previous.rank - 1].unitCost);
        row.rank = tied ? previous.rank : index + 1;
    });
    return [...ranked, ...results.filter((row) => row.problem || row.hold)];
}

export function reverseQuote(quote, basis, target, variable, { adjusted = false } = {}) {
    const problem = quoteProblem(quote, basis, adjusted);
    if (problem) return { problem };
    if (quote.kiln && quote.domestic) return { problem: '국내 견적은 공장 도착원가 비교에 사용됩니다.' };
    if (!isCost(target)) return { problem: '유효한 목표 단가를 선택하세요.' };
    const fixed = variable === 'fob' ? quote.freight : quote.fob;
    const fixedName = variable === 'fob' ? '해상운임' : 'FOB';
    if (!isCost(fixed)) return { problem: `고정 비용인 ${fixedName}을(를) 0 이상으로 입력하세요.` };
    const energy = costEnergy(quote, adjusted);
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
const formatters = new Map([0, 1, 2, 3, 4].map((digits) => [digits, new Intl.NumberFormat('ko-KR', {
    minimumFractionDigits: digits, maximumFractionDigits: digits,
})]));
const fmt = (value, digits = 2) => formatters.get(digits).format(value);
const option = (value, text = value) => `<option value="${esc(value)}">${esc(text)}</option>`;
const numberInput = (name, min = 0) => `<input data-field="${name}" type="number" step="any" min="${min}" inputmode="decimal">`;

const SEARCH_PRODUCTS = {
    '270112': { label: '유연탄 (용도 혼합)', heat: 'searchCoalNar' },
    '440131': { label: '목재펠릿', heat: 'searchPelletNar' },
};

export function searchAlternatives(rows, conditions) {
    const { tonnes, maxDays, extra, metric, includePellets, heat, assumptions, override } = conditions;
    if (!Number.isFinite(tonnes) || tonnes <= 0 || !isCost(extra)
        || (maxDays != null && !isCost(maxDays))) return [];
    return rows.flatMap((row) => {
        const product = SEARCH_PRODUCTS[row.hs];
        if (!product || (row.hs === '440131' && !includePellets)
            || !Number.isFinite(row.cif_usd) || row.cif_usd <= 0 || !Number.isFinite(row.net_kg) || row.net_kg / 1000 < tonnes) return [];
        const route = { origin: row.origin, ...(row.origin === override?.origin ? override : {}) };
        const delivery = deliveryEstimate(route, assumptions);
        if (!delivery || delivery.invalid || (maxDays != null && delivery.days > maxDays)) return [];
        const cif = row.cif_usd / (row.net_kg / 1000);
        const landed = cif + extra;
        const kcal = heat[row.hs];
        const energyCost = Number.isFinite(kcal) && kcal > 0 ? landed / (kcal * KCAL_KG_TO_GJ_T) : null;
        const score = metric === 'energy' ? energyCost : metric === 'fastest' ? delivery.days : landed;
        const total = landed * tonnes;
        if (!Number.isFinite(score) || !Number.isFinite(total)) return [];
        return [{ ...row, product: product.label, cif, landed, total, energyCost, route, delivery, score }];
    }).sort((a, b) => a.score - b.score || a.landed - b.landed || a.delivery.days - b.delivery.days
        || a.origin.localeCompare(b.origin, 'ko')).slice(0, 3);
}

const searchHtml = `
    <div class="cp-fields">
        <label class="cp-field">최대 배송기간 (일, 선택)${numberInput('searchMaxDays')}</label>
        <label class="cp-field">도착 후 추가비 (USD/t, 선택)${numberInput('searchExtra')}</label>
        <label class="cp-field">비교기준
            <select data-field="searchMetric">
                <option value="landed">톤당 도착원가 최저</option>
                <option value="energy">순발열량당 원가 최저</option>
                <option value="fastest">배송기간 최단</option>
            </select>
        </label>
    </div>
    <div class="cp-fields" data-search-heat hidden>
        <label class="cp-field">유연탄 가정 NAR (kcal/kg)${numberInput('searchCoalNar')}</label>
        <label class="cp-field" data-kiln-only hidden>목재펠릿 가정 NAR (kcal/kg)${numberInput('searchPelletNar')}</label>
    </div>
    <details class="cp-logistics">
        <summary>특정 산지 배송조건 직접 입력</summary>
        <div class="cp-fields">
            <label class="cp-field">산지<select data-field="searchOrigin">${option('', '선택 안 함')}${ROUTES.map(({origin}) => option(origin)).join('')}</select></label>
            <label class="cp-field">해상거리 (해리)${numberInput('searchDistance')}</label>
            <label class="cp-field">배송기간 (일)${numberInput('searchLeadDays')}</label>
        </div>
    </details>
    <button type="button" class="cp-search-button" data-action="search">검색</button>
    <div class="cp-search-results" role="status" aria-live="polite" aria-atomic="true"></div>`;

const calculatorHtml = `
    <details open>
        <summary>석탄·대체연료 조달 경제성</summary>
        <div class="cp-body">
            <fieldset class="cp-scope">
                <legend>비교 범위</legend>
                <div class="cp-toggle">
                    <label>
                        <input type="radio" name="coal-procurement-scenario" value="coal" checked>
                        <span>연료탄만</span>
                    </label>
                    <label>
                        <input type="radio" name="coal-procurement-scenario" value="kiln">
                        <span>대체연료 포함</span>
                    </label>
                </div>
            </fieldset>
            <p class="cp-note">같은 인도 시점과 최종 인도 장소 기준으로 견적을 비교하세요.</p>
            <label class="cp-field">필요 수입량 (미터톤)${numberInput('tonnes')}</label>
            <details class="cp-logistics">
                <summary>배송기간 기본값</summary>
                <div class="cp-fields">
                    <label class="cp-field">항해 속도 (노트)${numberInput('speed')}</label>
                    <label class="cp-field">항만 작업·대기 합계 (일)${numberInput('portDays')}</label>
                </div>
                <p class="cp-note">대표 선적항 → 한국 광양항의 해상거리로 추정합니다. 견적별로 실제 항로 거리나 배송일수를 입력할 수 있습니다. 생산·내륙 운송 등 추가 기간은 견적 배송일수에 포함하세요. <a href="https://github.com/genthalili/searoute-py" target="_blank" rel="noopener noreferrer">해상 항로망</a></p>
            </details>
            <section class="cp-search" aria-label="조달 대안 검색">${searchHtml}</section>
            <details class="cp-manual">
            <summary>공급사 견적 직접 비교·역산</summary>
            <div class="cp-manual-body">
            <label class="cp-field" data-coal-only>비교 열량 기준
                <select data-field="basis">${BASIS.map((basis) => option(basis)).join('')}</select>
            </label>
            <p class="cp-note" data-coal-only>GAR은 수령 기준 총발열량, NAR은 수령 기준 순발열량입니다. 비교 기준과 같은 실제 열량을 입력하세요.</p>
            <div class="cp-kiln" data-kiln-only hidden>
                <p class="cp-note"><strong>시멘트 소성로</strong> · 수령 기준 순발열량(NAR)으로 유연탄과 대체연료를 비교합니다.</p>
                <details>
                    <summary>공정 보정 및 수입 확인 자료</summary>
                    <p class="cp-note">공장 시험값이 있다면 견적에 공정 열반영률을 입력해 보정 단가를 확인할 수 있습니다.</p>
                    <label><input type="checkbox" data-field="adjusted"> 공정 보정 단가로 순위·역산 계산</label>
                    <ul>
                        <li><a href="https://trade.forest.go.kr/tmbrImport/intrd/policy?nowMenu=M000000021" target="_blank" rel="noopener noreferrer">목재펠릿 수입 요건</a></li>
                        <li><a href="https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&amp;lsJoLnkSeq=1032299845" target="_blank" rel="noopener noreferrer">고형연료제품 수입신고</a></li>
                        <li><a href="https://www.law.go.kr/conAdmrulByLsPop.do?lsiSeq=281213" target="_blank" rel="noopener noreferrer">폐기물 수입금지 고시</a></li>
                    </ul>
                </details>
            </div>
            <details class="cp-hba">
                <summary>인도네시아 HBA 기준 등급</summary>
                <ul>${HBA_GRADES.map(([grade, kcal]) => `<li>${grade} · ${kcal.toLocaleString('ko-KR')} kcal/kg GAR</li>`).join('')}</ul>
                <p class="cp-note">인도네시아 에너지광물자원부(ESDM) 공시의 기준 열량입니다. 실제 계약 열량과 FOB 견적은 공급자가 제시한 값을 별도로 입력하세요.</p>
            </details>
            <datalist id="cp-origins">${ORIGINS.map((origin) => option(origin)).join('')}</datalist>
            <div class="cp-quotes" data-quote-list="coal" data-coal-only></div>
            <div class="cp-quotes" data-quote-list="kiln" data-kiln-only hidden></div>
            <button type="button" data-action="add">+ 견적 추가</button>
            <section aria-labelledby="cp-ranking-title">
                <h3 id="cp-ranking-title">조달 추천 순위</h3>
                <p class="cp-note" data-ranking-basis></p>
                <p class="cp-note" data-kiln-only hidden>별도 비용에 견적에서 빠진 내륙운송·검사·전처리비 등을 합산하세요.</p>
                <div class="cp-ranking"></div>
            </section>
            <section aria-labelledby="cp-reverse-title">
                <h3 id="cp-reverse-title">목표 단가에 맞는 상한 역산</h3>
                <div class="cp-fields">
                    <label class="cp-field">목표 방식
                        <select data-field="targetMode">
                            <option value="manual">직접 입력</option>
                            <option value="best">최저가 견적과 일치</option>
                            <option value="coal" data-kiln-only hidden>기준 유연탄과 일치</option>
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
            </details>
        </div>
    </details>`;

const quoteHtml = (id) => `
    <fieldset class="cp-quote" data-quote="${id}">
        <legend>견적 ${id}</legend>
        <div class="cp-fields">
            <label class="cp-field" data-kiln-only hidden>연료 품목
                <select data-field="fuel">${Object.entries(FUELS).map(([id, fuel]) => option(id, fuel.label)).join('')}</select>
            </label>
            <label class="cp-field" data-kiln-only hidden>조달 방식
                <select data-field="route">${option('import', '수입 FOB 견적')}${option('domestic', '국내 공장 인도 견적')}</select>
            </label>
            <label class="cp-field">원산지<input data-field="origin" list="cp-origins" autocomplete="off"></label>
            <label class="cp-field" data-hba-preset hidden>인도네시아 등급
                <select data-field="preset">
                    ${option('', '직접 입력')}
                    ${HBA_GRADES.map(([grade, kcal]) => option(grade, `${grade} · ${kcal.toLocaleString('ko-KR')} GAR`)).join('')}
                </select>
            </label>
            <label class="cp-field">등급 / 규격<input data-field="grade" autocomplete="off"></label>
            <label class="cp-field">실제 열량 (kcal/kg)${numberInput('kcal')}</label>
            <label class="cp-field" data-coal-only>견적 열량 기준<select data-field="basis">${BASIS.map((item) => option(item)).join('')}</select></label>
            <label class="cp-field" data-kiln-only hidden>공정 열반영률 (%, 선택)${numberInput('usablePct')}</label>
            <label class="cp-field" data-fob>FOB (USD/t)${numberInput('fob')}</label>
            <label class="cp-field" data-delivered hidden>공장 인도가 (USD/t)${numberInput('delivered')}</label>
            <label class="cp-field" data-freight>해상운임 (USD/t)${numberInput('freight')}</label>
            <label class="cp-field"><span data-extra-label>기타 비용 (USD/t)</span><input data-field="extra" type="number" step="any" min="0" inputmode="decimal" placeholder="0"></label>
        </div>
        <details class="cp-logistics">
            <summary>배송·공급 조건</summary>
            <div class="cp-fields">
                <label class="cp-field" data-import-field>해상거리 직접 입력 (해리)${numberInput('distanceNm')}</label>
                <label class="cp-field">견적 배송기간 직접 입력 (일)${numberInput('leadDays')}</label>
                <label class="cp-field" data-import-field>공급 가능 물량 (톤)${numberInput('availableTonnes')}</label>
            </div>
            <p class="cp-note" data-delivery-preview></p>
        </details>
        <p class="cp-note" data-kiln-only data-fuel-check hidden></p>
        <div class="cp-quote-actions">
            <label data-coal-only><input type="checkbox" data-field="eligible" checked> 구매 조건 충족</label>
            <label data-kiln-only hidden><input type="checkbox" data-field="plantVerified"> 공장 수용·규격 확인</label>
            <label data-kiln-only data-import-check hidden><input type="checkbox" data-field="importVerified"> 통관·수입 요건 확인</label>
            <button type="button" data-action="remove" aria-label="견적 ${id} 삭제">삭제</button>
        </div>
    </fieldset>`;

function readNumber(input, blank = NaN) {
    return input.value === '' && !input.validity.badInput ? blank : input.valueAsNumber;
}

function readQuote(fieldset, kiln) {
    const field = (name) => fieldset.querySelector(`[data-field="${name}"]`);
    const origin = field('origin').value.trim();
    const grade = field('grade').value.trim();
    const domestic = kiln && field('route').value === 'domestic';
    const fuel = kiln ? field('fuel').value : 'coal';
    const indonesia = fuel === 'coal' && ['인도네시아', 'indonesia'].includes(origin.toLowerCase());
    fieldset.querySelector('[data-hba-preset]').hidden = !indonesia;
    field('preset').value = indonesia && HBA_GRADES.some(([name]) => name === grade) ? grade : '';
    fieldset.querySelector('[data-fob]').hidden = domestic;
    fieldset.querySelector('[data-delivered]').hidden = !domestic;
    fieldset.querySelector('[data-freight]').hidden = domestic;
    fieldset.querySelectorAll('[data-import-field]').forEach((input) => { input.hidden = domestic; });
    fieldset.querySelector('[data-import-check]').hidden = !kiln || domestic || FUELS[fuel].domesticOnly;
    fieldset.querySelector('[data-extra-label]').textContent = kiln ? '별도 비용 (USD/t)' : '기타 비용 (USD/t)';
    fieldset.querySelector('[data-fuel-check]').textContent = kiln ? FUELS[fuel].check : '';
    return {
        id: fieldset.dataset.quote, origin, grade, kiln, domestic, fuel,
        kcal: readNumber(field('kcal')), basis: kiln ? 'NAR' : field('basis').value,
        fob: readNumber(field(domestic ? 'delivered' : 'fob')), freight: domestic ? 0 : readNumber(field('freight')),
        extra: readNumber(field('extra'), 0), usablePct: readNumber(field('usablePct')),
        eligible: field(kiln ? 'plantVerified' : 'eligible').checked,
        importVerified: field('importVerified').checked,
        leadDays: readNumber(field('leadDays'), null), distanceNm: readNumber(field('distanceNm'), null),
        availableTonnes: readNumber(field('availableTonnes'), null),
    };
}

function quoteLabel({ origin, grade, id, kiln, fuel }) {
    return [`견적 ${id}`, kiln ? FUELS[fuel].label : '', origin, grade].filter(Boolean).join(' · ');
}

function deliveryLabel(quote, assumptions) {
    const result = deliveryEstimate(quote, assumptions);
    if (!result) return '배송기간 미입력';
    if (result.invalid) return '배송 입력값 확인 필요';
    if (result.kind === 'quote') return `배송 ${fmt(result.days, 1)}일 · 직접 입력`;
    const via = result.kind === 'default' ? `${result.port} → 광양항` : '입력 해상거리';
    const roundedDays = Math.round(result.days);
    return `배송 약 ${roundedDays < 1 ? '1일 미만' : `${fmt(roundedDays, 0)}일`} · ${via} ${fmt(result.distance, 0)}해리`;
}

function costTerms(quote) {
    const parts = quote.domestic
        ? [`공장 인도가 $${fmt(quote.fob)}/t`]
        : [`FOB $${fmt(quote.fob)}/t`, `운임 $${fmt(quote.freight)}/t`];
    if (quote.extra) parts.push(`기타 $${fmt(quote.extra)}/t`);
    return parts.join(' · ');
}

const scenarioName = 'coal-procurement-scenario';
const currentScenario = (host) => host.querySelector(`input[name="${scenarioName}"]:checked`).value;

function updateResults(host) {
    const body = host.querySelector('.cp-body');
    const field = (name) => body.querySelector(`[data-field="${name}"]`);
    const kiln = currentScenario(host) === 'kiln';
    const basis = kiln ? 'NAR' : body.querySelector('.cp-manual-body > label [data-field="basis"]').value;
    body.querySelectorAll('[data-coal-only]').forEach((element) => { element.hidden = kiln; });
    body.querySelectorAll('[data-kiln-only]').forEach((element) => { element.hidden = !kiln; });
    const tonnes = readNumber(field('tonnes'));
    const assumptions = {
        speed: readNumber(field('speed'), DEFAULT_SPEED),
        portDays: readNumber(field('portDays'), DEFAULT_PORT_DAYS),
    };
    const adjusted = kiln && field('adjusted').checked;
    const metric = adjusted ? '공정 보정' : basis === 'NAR' ? '순발열량' : '총발열량';
    const quotes = [...body.querySelectorAll(`[data-quote-list="${kiln ? 'kiln' : 'coal'}"] [data-quote]`)]
        .map((fieldset) => {
            const quote = readQuote(fieldset, kiln);
            quote.delivery = deliveryLabel(quote, assumptions);
            fieldset.querySelector('[data-delivery-preview]').textContent = quote.delivery;
            return quote;
        });
    const results = rankQuotes(quotes, basis, { tonnes, adjusted });
    const referenceCoal = kiln ? results.find((row) => row.rank && row.quote.fuel === 'coal') : null;
    body.querySelector('[data-ranking-basis]').textContent = tonnes > 0
        ? `필요량 ${fmt(tonnes, 2)}톤 기준 · ${metric} 1 GJ당 도착원가가 낮은 순서`
        : `${metric} 1 GJ당 도착원가가 낮은 순서 · 필요 수입량을 입력하면 총 도착비를 표시합니다.`;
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
        : mode === 'coal' ? referenceCoal : results.find((row) => row.rank && row.quote.id === reference.value);
    const target = mode === 'manual' ? readNumber(field('target')) : matching?.unitCost;
    const list = (rows) => `<ul class="cp-results-list">${rows.join('')}</ul>`;
    const rowHtml = (label, message, best = false) => `<li${best ? ' class="cp-best"' : ''}>
        <strong>${esc(label)}</strong><span>${message}</span></li>`;

    body.querySelector('.cp-ranking').innerHTML = results.length ? list(results.map((row) => {
        const { quote } = row;
        const landed = Number.isFinite(row.landed) ? `도착 $${fmt(row.landed)}/t` : '';
        const total = shipmentTotals(row, tonnes);
        const prefix = row.rank === 1 ? '1위 · 최저 · ' : row.rank ? `${row.rank}위 · ` : '';
        const first = row.problem
            ? [row.problem, landed].filter(Boolean).join(' · ')
            : [row.hold, `$${fmt(row.unitCost, 4)}/GJ`, landed].filter(Boolean).join(' · ');
        const lines = [first];
        if (landed) lines.push(costTerms(quote));
        if (total && !row.problem) {
            const heat = total.energy == null ? '' : ` · 총 열량 ${fmt(total.energy, 0)} GJ`;
            lines.push(`총 도착비 $${fmt(total.spend)}${heat}`);
            if (!quote.domestic && quote.availableTonnes == null) lines.push('공급 가능 물량 미확인');
            if (!quote.domestic && isCost(quote.availableTonnes)) lines.push(`공급 가능 ${fmt(quote.availableTonnes, 2)}톤`);
        }
        if (!adjusted && Number.isFinite(row.adjustedCost)) lines.push(`공정 보정 $${fmt(row.adjustedCost, 4)}/GJ`);
        if (quote.origin || quote.leadDays != null) lines.push(quote.delivery);
        return rowHtml(prefix + quoteLabel(quote), lines.map(esc).join('<br>'), row.rank === 1);
    })) : '<p class="cp-note">견적을 추가하면 비교 결과가 표시됩니다.</p>';

    let inverse = '<p class="cp-note">목표 단가를 0 이상으로 입력하세요.</p>';
    if (mode === 'quote') inverse = '<p class="cp-note">같은 열량 기준의 완성된 견적을 선택하세요.</p>';
    if (mode === 'best') inverse = '<p class="cp-note">같은 열량 기준의 완성된 견적이 한 건 이상 필요합니다.</p>';
    if (mode === 'coal') inverse = '<p class="cp-note">공장 및 통관 확인이 끝난 유연탄 견적을 입력하세요.</p>';
    if (isCost(target)) {
        const label = variable === 'fob' ? '최대 FOB' : '최대 해상운임';
        const candidates = quotes.filter((quote) => mode === 'manual' || quote.id !== matching?.quote.id);
        inverse = `<p class="cp-note">목표 ${fmt(target, 4)} USD/GJ ${metric}${mode === 'manual' ? '' : ` · ${esc(quoteLabel(matching.quote))}`}</p>`;
        inverse += candidates.length ? list(candidates.map((quote) => {
            const result = reverseQuote(quote, basis, target, variable, { adjusted });
            if (result.problem) return rowHtml(quoteLabel(quote), esc(result.problem));
            if (result.shortfall) {
                const gap = result.shortfall < .01 ? '0.01 미만' : fmt(result.shortfall);
                return rowHtml(quoteLabel(quote), `달성 불가 · 고정 비용만으로 목표를 ${gap} USD/t 초과`);
            }
            const hold = procurementHold(quote) || volumeCheck(quote, tonnes);
            const flag = hold ? ` · 검토용 상한 · ${esc(hold)}` : '';
            return rowHtml(quoteLabel(quote), `${label} ${fmt(result.ceiling)} USD/t${result.aboveCeiling ? ' · 입력 금액이 상한 초과' : ''}${flag}`);
        })) : '<p class="cp-note">역산할 견적을 추가하세요.</p>';
    }
    body.querySelector('.cp-inverse').innerHTML = inverse;
}

let referenceData;
function loadReference() {
    referenceData ??= fetch('/public/data/coal_procurement_reference_v1.json', { cache: 'no-cache' })
        .then((response) => {
            if (!response.ok) throw new Error('reference unavailable');
            return response.json();
        })
        .then((data) => {
            if (data.schema !== 'coal_procurement_reference_v1' || !Array.isArray(data.rows)) {
                throw new Error('reference schema');
            }
            return data;
        })
        .catch((error) => { referenceData = undefined; throw error; });
    return referenceData;
}

function installSearch(host) {
    const field = (name) => host.querySelector(`[data-field="${name}"]`);
    const results = host.querySelector('.cp-search-results');
    const button = host.querySelector('[data-action="search"]');
    const common = new Set(['tonnes', 'speed', 'portDays']);
    let generation = 0;
    host.addEventListener('input', ({ target }) => {
        if (!target.closest('.cp-search') && !common.has(target.dataset.field) && target.name !== scenarioName) return;
        generation++;
        results.replaceChildren();
        host.querySelector('[data-search-heat]').hidden = field('searchMetric').value !== 'energy';
    });
    button.addEventListener('click', async () => {
        const token = ++generation;
        const includePellets = currentScenario(host) === 'kiln';
        const get = (name, blank) => readNumber(field(name), blank);
        const tonnes = get('tonnes');
        const extra = get('searchExtra', 0);
        const maxDays = get('searchMaxDays', null);
        const metric = field('searchMetric').value;
        const heat = { '270112': get('searchCoalNar'), '440131': get('searchPelletNar') };
        const assumptions = { speed: get('speed', DEFAULT_SPEED), portDays: get('portDays', DEFAULT_PORT_DAYS) };
        const override = { origin: field('searchOrigin').value, leadDays: get('searchLeadDays', null), distanceNm: get('searchDistance', null) };
        if (!Number.isFinite(tonnes) || tonnes <= 0) {
            results.textContent = '필요 수입량을 0보다 크게 입력하세요.';
            field('tonnes').focus();
            return;
        }
        if (!isCost(extra) || (maxDays != null && !isCost(maxDays)) || !isCost(assumptions.portDays)
            || !Number.isFinite(assumptions.speed) || assumptions.speed <= 0) {
            results.textContent = '배송기간, 항해 속도와 비용 입력값을 확인하세요.';
            return;
        }
        if ((override.leadDays != null || override.distanceNm != null)
            && (!override.origin || deliveryEstimate(override, assumptions)?.invalid)) {
            results.textContent = '직접 입력한 배송조건의 산지, 거리와 일수를 확인하세요.';
            return;
        }
        if (metric === 'energy' && (!(heat['270112'] > 0) || (includePellets && !(heat['440131'] > 0)))) {
            results.textContent = '검색 대상 연료의 순발열량 가정을 입력하세요.';
            return;
        }
        results.textContent = '수입 신고 자료에서 후보를 찾는 중…';
        try {
            const data = await loadReference();
            if (token !== generation) return;
            const rows = searchAlternatives(data.rows, { tonnes, maxDays, extra, metric, includePellets, heat, assumptions, override });
            const year = esc(data.period);
            results.innerHTML = `
                <p class="cp-note">${year}년 한국 수입 신고 CIF 평균으로 비교합니다. 이미 포함된 해상운임·보험료는 다시 더하지 않습니다.</p>
                ${rows.length ? `<ol class="cp-results-list">${rows.map((row, index) => `
                    <li class="cp-search-candidate${index === 0 ? ' cp-search-best' : ''}">
                        <strong>${index === 0 ? '대안 1 · 조건 내 최적' : `대안 ${index + 1}`} · ${esc(row.origin)} · ${esc(row.product)}</strong>
                        <span>CIF $${fmt(row.cif)}/t · 예상 도착원가 $${fmt(row.landed)}/t
                            ${row.energyCost == null ? '' : ` · 가정 NAR $${fmt(row.energyCost, 4)}/GJ`}</span>
                        <span>${fmt(tonnes, 0)}톤 예상 총비용 $${fmt(row.total)} · ${esc(deliveryLabel(row.route, assumptions))}</span>
                    </li>`).join('')}</ol>` : '<p class="cp-note">입력한 수입량과 배송기간을 충족하는 공개자료 기반 후보가 없습니다.</p>'}
                <p class="cp-note">유연탄 HS 270112는 용도가 혼합된 신고 단가입니다. 목재펠릿은 HS 440131입니다. 연간 수입 실적은 공급 확약이 아니며, 실제 발열량·운임·통관은 공급사에 확인하세요. <a href="https://comtradeplus.un.org/en/trade-statistics?period=2025&amp;reporter=410&amp;flow=M&amp;cmd=270112%2C440131" target="_blank" rel="noopener noreferrer">UN Comtrade</a></p>`;
        } catch (_) {
            if (token === generation) results.textContent = '수입 신고 자료를 불러오지 못했습니다. 검색을 다시 눌러 주세요.';
        }
    });
}

const styles = `
    [data-coal-procurement] { color: #e2e8f0; margin: 0 0 14px; border: 1px solid #334155; border-radius: 8px; background: #111827; overflow-wrap: anywhere; }
    [data-coal-procurement] > details > summary { color: #bae6fd; font-size: 13px; font-weight: 700; padding: 10px; cursor: pointer; }
    [data-coal-procurement] .cp-body { display: grid; gap: 8px; padding: 0 10px 10px; font-size: 12px; }
    [data-coal-procurement] .cp-scope { border: 0; margin: 0; min-width: 0; padding: 0; }
    [data-coal-procurement] .cp-scope legend { font-weight: 600; margin-bottom: 4px; padding: 0; }
    [data-coal-procurement] .cp-toggle { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 3px; padding: 3px; border-radius: 6px; background: #0f172a; border: 1px solid #475569; }
    [data-coal-procurement] .cp-toggle label { position: relative; min-width: 0; }
    [data-coal-procurement] .cp-toggle input[type="radio"] { position: absolute; width: 1px; height: 1px; opacity: 0; }
    [data-coal-procurement] .cp-toggle span { display: grid; place-items: center; min-height: 34px; padding: 4px; text-align: center; border: 1px solid transparent; border-radius: 4px; color: #cbd5e1; cursor: pointer; }
    [data-coal-procurement] .cp-toggle input:checked + span { background: #164e63; color: #e0f2fe; border-color: #22d3ee; font-weight: 700; }
    [data-coal-procurement] .cp-toggle input:focus-visible + span { outline: 2px solid #7dd3fc; outline-offset: 2px; }
    [data-coal-procurement] .cp-note { color: #cbd5e1; font-size: 11px; line-height: 1.45; margin: 0; }
    [data-coal-procurement] .cp-hba > summary { cursor: pointer; color: #bae6fd; }
    [data-coal-procurement] .cp-kiln { display: grid; gap: 6px; }
    [data-coal-procurement] .cp-kiln summary { cursor: pointer; color: #bae6fd; }
    [data-coal-procurement] .cp-kiln ul { padding-left: 16px; margin: 4px 0; line-height: 1.5; }
    [data-coal-procurement] .cp-kiln a, [data-coal-procurement] .cp-logistics a { color: #bae6fd; }
    [data-coal-procurement] .cp-logistics summary { cursor: pointer; color: #bae6fd; padding: 4px 0; }
    [data-coal-procurement] .cp-logistics .cp-fields { margin-bottom: 4px; }
    [data-coal-procurement] .cp-hba ul { padding-left: 18px; margin: 4px 0; }
    [data-coal-procurement] .cp-fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(105px, 100%), 1fr)); gap: 6px; }
    [data-coal-procurement] .cp-field { display: grid; gap: 3px; font-size: 11px; min-width: 0; }
    [data-coal-procurement] [hidden] { display: none; }
    [data-coal-procurement] input:not([type="checkbox"], [type="radio"]), [data-coal-procurement] select,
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
    [data-coal-procurement] .cp-search, [data-coal-procurement] .cp-search-results,
    [data-coal-procurement] .cp-manual-body { display: grid; gap: 8px; }
    [data-coal-procurement] .cp-search-button { background: #0e7490; min-height: 37px; font-weight: 700; }
    [data-coal-procurement] .cp-results-list .cp-search-candidate { border: 1px solid #475569; margin: 0 0 6px; border-radius: 6px; padding: 7px; }
    [data-coal-procurement] .cp-results-list .cp-search-best { border-color: #4ade80; background: #123429; color: #bbf7d0; }
    [data-coal-procurement] .cp-manual > summary { cursor: pointer; color: #bae6fd; padding: 6px 0; }
    [data-coal-procurement] .cp-search-results a { color: #bae6fd; }
`;

function mount(host) {
    host.innerHTML = calculatorHtml;
    host.querySelector('[data-field="speed"]').value = DEFAULT_SPEED;
    host.querySelector('[data-field="portDays"]').value = DEFAULT_PORT_DAYS;
    const css = document.createElement('style');
    css.textContent = styles;
    document.head.append(css);
    const activeQuotes = () => host.querySelector(`[data-quote-list="${currentScenario(host)}"]`);
    const visited = new Set(['coal']);
    const basisField = host.querySelector('.cp-manual-body > label [data-field="basis"]');
    let nextId = 1;
    function addQuote() {
        const quotes = activeQuotes();
        quotes.insertAdjacentHTML('beforeend', quoteHtml(nextId++));
        const row = quotes.lastElementChild;
        row.querySelector('[data-field="basis"]').value = basisField.value;
        return row;
    }
    addQuote();
    addQuote();
    host.addEventListener('input', (event) => {
        if (!event.target.matches('input, select')) return;
        if (event.target.name === scenarioName) {
            const scenario = currentScenario(host);
            host.querySelector('[data-field="targetMode"]').value = 'manual';
            host.querySelector('[data-field="target"]').value = '';
            host.querySelector('[data-field="variable"]').value = 'fob';
            if (!visited.has(scenario)) {
                visited.add(scenario);
                addQuote();
                addQuote();
            }
        }
        if (['fuel', 'route', 'origin', 'grade', 'preset', 'kcal'].includes(event.target.dataset.field)) {
            const row = event.target.closest('[data-quote]');
            row.querySelector('[data-field="plantVerified"]').checked = false;
            row.querySelector('[data-field="importVerified"]').checked = false;
        }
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
    installSearch(host);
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
