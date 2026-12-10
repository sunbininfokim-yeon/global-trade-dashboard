const number = new Intl.NumberFormat('ko-KR', {maximumFractionDigits: 1});
const signed = new Intl.NumberFormat('ko-KR', {maximumFractionDigits: 1, signDisplay: 'exceptZero'});
const labels = {
    forecast: '채택 전망', normal: '평년 기온', noaa: 'NOAA 예보 기온', severe10: '10년에 한 번 극한 기온', severe20: '20년에 한 번 극한 기온',
    seasonal: '최근 3년 동월 기준', hdd: '기온(난방·냉방도일) 반영', hdd_enso: '기온·Niño 3.4 반영',
    observed: '관측 내수', calculated: '공급으로 산출한 내수', power: '발전용 가스 추정(Ember 가스 발전량 ÷ 효율)', previous: '최근 실적 유지',
    mean: '최근 3년 평균', trend: '최근 5년 추세',
};
const units = {
    production: '국내 생산', imports: '총수입', exports: '총수출', stock_draw: '재고 인출(+)',
    demand: '소비·내수', power_heat: '발전·열생산 투입', final_energy: '최종 에너지 사용',
    industry: '산업 최종 사용', households: '가정 최종 사용', other: '기타 최종 사용',
    lng_import: 'LNG 수입', lng_export: 'LNG 수출', pipe_import: '배관 수입', pipe_export: '배관 수출',
    other_supply: '기타 공급', stock: '월말 가스 재고',
};

function el(tag, value, className) {
    const node = document.createElement(tag);
    if (value != null) node.textContent = value;
    if (className) node.className = className;
    return node;
}

function link(name, target) {
    const element = el('a', name);
    element.href = target;
    element.target = '_blank';
    element.rel = 'noopener noreferrer';
    return element;
}

function fmt(value, unit = '') {
    return Number.isFinite(value) ? `${number.format(value)}${unit}` : '자료 없음';
}

function difference(value, unit) {
    return Number.isFinite(value) ? `${signed.format(value)}${unit}` : '자료 없음';
}

// Gas is modelled in net PJ; bcf uses EIA's US average 1,037 Btu/cf, LNG tonnes 49.2 GJ/t (net).
function gasUnit(conversion, id) {
    if (id === 'bcf' && conversion.gas_pj_per_bcf) return {label: 'bcf', short: ' bcf', convert: value => value / conversion.gas_pj_per_bcf};
    if (id === 'lng') return {label: 'LNG 환산 백만 톤', short: ' 백만 톤', convert: value => value / conversion.lng_ncv_gj_t};
    return {label: 'PJ', short: ' PJ', convert: value => value};
}

function scaled(value, unit) {
    return Number.isFinite(value) ? unit.convert(value) : value;
}

// LNG a scenario calls for (net importers), or the official/baseline LNG trade otherwise.
function lngNeed(row, scenario) {
    return row.lng_need_pj ? row.lng_need_pj[scenario] : null;
}

function lngTotal(item, scenario) {
    if (!item.gas?.lng_importer) return null;
    const values = item.gas.months.map(row => lngNeed(row, scenario));
    return values.every(Number.isFinite) ? values.reduce((a, b) => a + b, 0) : null;
}

function lngMt(pj, conversion) {
    return Number.isFinite(pj) ? pj / conversion.lng_ncv_gj_t : null;
}

function total(rows, key) {
    if (!rows) return null;
    const values = rows.map(row => row[key]);
    return values.every(Number.isFinite) ? values.reduce((sum, value) => sum + value, 0) : null;
}

function table(headers, rows) {
    const scroll = el('div');
    scroll.style.overflowX = 'auto';
    const result = el('table');
    result.style.cssText = 'width:100%;text-align:left;border-spacing:6px 5px';
    const heading = result.createTHead().insertRow();
    headers.forEach(title => {
        const head = el('th', title);
        head.scope = 'col';
        heading.append(head);
    });
    const body = result.createTBody();
    rows.forEach(([name, ...cells]) => {
        const row = body.insertRow();
        const head = el('th', typeof name === 'string' ? name : null);
        head.scope = 'row';
        if (typeof name !== 'string') head.append(name);
        row.append(head);
        cells.forEach(value => { row.insertCell().textContent = value; });
    });
    scroll.append(result);
    return scroll;
}

function select(label, values, initial) {
    const container = el('label', `${label} `);
    const input = el('select');
    for (const [id, name] of values) {
        const option = el('option', name);
        option.value = id;
        input.append(option);
    }
    input.value = initial;
    container.append(input);
    return [container, input];
}

function details(title, ...content) {
    const node = el('details', null, 'stock-item');
    node.append(el('summary', title), ...content);
    return node;
}

function note(message) {
    return el('p', message, 'stock-note');
}

function controls(specs, render, saved = null) {
    const grid = el('div');
    grid.style.cssText = 'display:flex;flex-wrap:wrap;gap:8px;margin-block:8px';
    const result = el('p', null, 'stock-note');
    result.setAttribute('role', 'status');
    const fields = {};
    for (const [key, title, min, max, value] of specs) {
        const input = el('input');
        input.type = 'number';
        input.step = 'any';
        input.min = min;
        if (max != null) input.max = max;
        input.style.cssText = 'width:100%;box-sizing:border-box';
        if (value != null || saved?.[key] != null) input.value = saved?.[key] ?? value;
        const label = el('label', title);
        label.dataset.field = key;
        label.style.cssText = 'flex:1 1 138px;max-width:220px';
        label.append(input);
        grid.append(label);
        fields[key] = input;
    }
    function update() {
        const values = Object.fromEntries(Object.entries(fields).map(([key, input]) =>
            [key, input.validity.valid ? input.valueAsNumber : NaN]));
        result.textContent = render(values);
    }
    grid.addEventListener('input', () => {
        if (saved) for (const [key, input] of Object.entries(fields)) saved[key] = input.value;
        update();
    });
    update();
    return [grid, result];
}

export function heatChange(baseHeat, heat, baseShare, share, efficiency) {
    const activity = (heat - baseHeat) * (baseShare + share) / 2 / efficiency;
    const mix = (share - baseShare) * (baseHeat + heat) / 2 / efficiency;
    return {input: heat * share / efficiency, activity, mix};
}

export function procurementGap(demand, opening, target, production, otherNet, exports, committed) {
    return Math.max(0, demand + target + exports - opening - production - otherNet - committed);
}

function heating(region) {
    const rows = [];
    if (region.heat?.kind === 'eurostat') {
        const {total: all, gas, solid} = region.heat.annual_final;
        rows.push(note(`${all.period}년 가정 공간난방 최종 투입 · 전체 ${fmt(all.value, ' PJ')} · 가스 ${fmt(gas.value, ' PJ')} · 고체연료·이탄 등 ${fmt(solid.value, ' PJ')}`));
    } else if (region.heat?.kind === 'korea') {
        const {home_gas_pj: gas, nonmetal_coal_kt: coal, actual_through: through} = region.heat;
        rows.push(note(`한국 별도 모형 · 겨울 가정 난방 도시가스 ${fmt(gas, ' PJ')} · 비금속광물용 유연탄 ${fmt(coal, '천 톤')} · 실적 ${through}까지`));
    } else {
        rows.push(note('동일 정의의 가정 난방 및 소성로 월별 실적을 연결하면 기준값으로 사용할 수 있습니다. 아래에서 보유한 값으로 시나리오를 계산할 수 있습니다.'));
    }
    const heat = controls([
        ['base', '기준 난방 유효열 (PJ)', 0], ['change', '변경 난방 유효열 (PJ)', 0],
        ['baseShare', '기준 가스 열공급 비중 (%)', 0, 100], ['share', '변경 가스 열공급 비중 (%)', 0, 100],
        ['efficiency', '가스 난방 효율 · 저위발열량 기준 (%)', 0.01, 112],
    ], values => {
        if (!Object.values(values).every(Number.isFinite)) return '두 시나리오의 유효열, 가스 비중, 효율을 입력하세요. 효율은 두 시나리오에 공통 적용됩니다.';
        const result = heatChange(values.base, values.change, values.baseShare / 100, values.share / 100, values.efficiency / 100);
        return `가스 투입량 ${fmt(result.input, ' PJ')} · 난방열 변화 ${signed.format(result.activity)} PJ · 연료 비중 변화 ${signed.format(result.mix)} PJ`;
    });
    const kiln = controls([
        ['tonnes', '클링커 소성량 (톤)', 0], ['intensity', '소성로 열 투입 (GJ/클링커 톤)', 0.01],
        ['share', '석탄 열량 비중 (%)', 0, 100], ['ncv', '석탄 저위발열량 (GJ/톤)', 0.01],
    ], values => {
        if (!Object.values(values).every(Number.isFinite)) return '소성량과 원단위, 대체연료를 반영한 석탄 비중, 실제 사양의 발열량을 입력하세요.';
        const heatInput = values.tonnes * values.intensity;
        const coalEnergy = heatInput * values.share / 100;
        return `소성로 총열 투입 ${fmt(heatInput / 1e6, ' PJ')} · 석탄 ${fmt(coalEnergy / 1e6, ' PJ')} · 필요 석탄 ${fmt(coalEnergy / values.ncv, ' 톤')}`;
    });
    rows.push(details('가정 난방 · 유효열과 가스 비중', ...heat), details('시멘트 소성로 · 석탄 필요량', ...kiln));
    return rows;
}

function inventoryText(inventory) {
    const extra = inventory?.latest;
    if (!extra || !Number.isFinite(extra.value)) return '';
    const scope = inventory.id.startsWith('agsi:') ? 'GIE 지하 가스 작업재고' : 'EIA 미국 본토 48개 주 작업재고';
    const status = inventory.status === 'partial' ? ' · 잠정·추정 포함' : '';
    return `${scope} · ${extra.period} · ${fmt(extra.value, ` ${inventory.unit}`)}${status}`;
}

function procurement(region, periods, scenario, ncv, inventory, state) {
    const [periodLabel, period] = select('조달 대상 월', periods.map(p => [p, p]), state.period || periods[0]);
    const form = el('div');
    const stock = region.gas.latest_flows.stock;
    const flowNote = stock ? `월말 재고 실적 ${stock.period} · ${fmt(stock.value, ' PJ')}` : '가스 재고의 월간 국가 합계는 자료 없음';
    const inventoryNote = note(inventoryText(inventory));
    inventoryNote.dataset.balanceInventory = '';
    const notes = [
        inventoryNote,
        note(flowNote),
        note('조달 범위와 같은 날짜의 기초·목표 재고를 입력하세요. 배관 순유입에는 배관 순수입과 기타 순공급을 합산합니다. LNG 수출과 기타 별도 유출은 해당 입력란에 넣으세요.'),
    ];
    function repaint() {
        state.period = period.value;
        const selected = region.gas.months.find(row => row.period === period.value);
        const demand = selected[scenario() + '_pj'];
        const priorMonth = new Date(`${period.value}-01T00:00:00Z`);
        priorMonth.setUTCDate(0);
        const opening = stock?.period === priorMonth.toISOString().slice(0, 7) ? stock.value : null;
        const inputs = controls([
            ['opening', '기초 재고 (PJ)', 0, null, opening], ['target', '목표 기말 재고 (PJ)', 0],
            ['production', '국내 생산 (PJ)', 0], ['net', '배관·기타 순유입 (PJ)', -1e9],
            ['outflows', 'LNG 수출·기타 유출 (PJ)', 0], ['booked', '확정 LNG 도착분 (PJ)', 0],
        ], values => {
            if (!Number.isFinite(demand)) return '선택된 조건의 가스 수요를 사용할 수 없습니다.';
            if (!Object.values(values).every(Number.isFinite)) return `가스 수요 ${fmt(demand, ' PJ')} · 조달 입력이 모두 필요합니다. 유출이나 확정량이 실제로 없으면 0을 입력하세요.`;
            const gap = procurementGap(demand, values.opening, values.target, values.production, values.net, values.outflows, values.booked);
            return `추가 LNG ${fmt(gap, ' PJ')} · 약 ${fmt(gap * 1e6 / ncv, ' 톤')} · 환산 ${ncv} GJ/톤`;
        }, state.inputs[period.value] ??= {});
        form.replaceChildren(...inputs);
    }
    period.addEventListener('change', repaint);
    repaint();
    return details('월별 추가 LNG 조달량', ...notes, periodLabel, form);
}

function annual(region) {
    const {gas, coal} = region.annual || {};
    if (!gas?.outlook || !coal?.outlook) return el('span');
    const rows = [gas, coal].map((fuel, index) => {
        const reference = fuel.latest_flows.demand;
        const target = fuel.outlook;
        return [index ? '석탄·고체 화석연료' : '천연가스', `${fuel.actual[0].period}~${reference.period}`,
            fmt(reference.value, ' PJ'), `${target.year}년 ${fmt(target.value, ' PJ')}`,
            `${labels[target.method]} · ${target.years_ahead}년 앞`, fmt(target.mae_pj, ' PJ')];
    });
    const recorded = [["천연가스", gas], ["석탄", coal]].flatMap(([label, fuel]) =>
        Object.entries(fuel.latest_flows).map(([flow, row]) => [label, units[flow], row.period, fmt(row.value, ' PJ')]));
    const yearly = new Map();
    for (const [index, fuel] of [gas, coal].entries()) {
        for (const {period, value} of fuel.actual) {
            if (!yearly.has(period)) yearly.set(period, [null, null]);
            yearly.get(period)[index] = value;
        }
    }
    return details('연간 수요·에너지밸런스 · 1990년 이후',
        table(['연료', '실적 범위', '최신 실적', '연간 전망', '기준 모형', '재현 MAE'], rows),
        note('EU는 Eurostat 총내수와 부문별 최종 사용·전환 투입을 보여줍니다. 다른 시장은 EIA 소비입니다. EU 석탄 품목은 고체 화석연료 집계이며, 연간 전망은 3개월 전망과 별도로 계산합니다.'),
        details('연간 에너지밸런스 항목', table(['연료', '흐름', '기준연도', '에너지'], recorded)),
        details('연간 전체 실적', table(['연도', '가스', '석탄'], [...yearly].reverse().map(([year, values]) =>
            [year, ...values.map(value => fmt(value, ' PJ'))]))));
}

function coalNote(region) {
    const demand = region.power.coal_demand || {};
    const heat = region.power.coal_heat;
    const tonnes = heat ? ` 톤 환산은 ${heat.basis === 'eurostat' ? 'Eurostat 발전·열병합 석탄 투입' : 'EIA 석탄 소비(원료탄 제외)'}의 ${heat.year}년 실적에서 구한 톤당 ${fmt(heat.gj_per_t, ' GJ')}(저위)입니다.` : '';
    const lng = !region.gas || region.gas.official || region.gas.demand_scope === 'power' ? '' : ' LNG 수출입 기준은 최근 3년 동월 실적 평균입니다.';
    const reference = demand.reference;
    if (demand.basis === 'calibrated') {
        return `석탄 수요는 Ember 발전량·석탄 비중으로 낸 추정을, 인도 전력당국(CEA)이 집계한 발전소 실제 석탄 소비(${demand.window[0]}~${demand.window[1]} ${fmt(demand.burnt_mt, ' 백만 톤')})에 맞춰 ${demand.factor.toFixed(2)}배로 보정한 값입니다. 효율 36%·EIA 열량 가정보다 실제 석탄 투입이 많다는 뜻입니다(인도 석탄은 열량이 낮음).${tonnes}${lng}`;
    }
    if (demand.basis === 'official' && demand.annual_mt) {
        const years = Object.entries(demand.annual_mt).map(([year, value]) => `${year}년 ${fmt(value, ' 백만 톤')}`).join(' · ');
        return `석탄 수요는 ${demand.label}(${years}, ${demand.released} 발표)을 달력 일수로 나눈 공식 수치입니다.${demand.carried?.length ? ` 배정량이 아직 없는 해의 달은 ${demand.carried.join('·')}년 배정량 기준입니다.` : ''} 월별 발전원 실적이 없어 발전량·석탄 비중으로 나누지 않습니다.${tonnes}${lng}`;
    }
    if (demand.basis === 'official') {
        return `석탄 수요는 ${demand.label} ${demand.released}판 공식 전망(숏톤을 미터톤으로 환산)입니다. 같은 발전량·석탄 비중이면 효율 ${fmt(demand.implied_efficiency * 100, '%')}에 해당합니다.${reference ? ` 참고: ${reference.scope} 공표 실적(${reference.actual_through}까지)으로 만든 이 모형의 전망은 ${fmt(reference.mt, ' 백만 톤')}입니다.` : ''}${tonnes}${lng}`;
    }
    if (demand.basis === 'reported') {
        const info = demand.reported;
        return `석탄 수요는 ${info.scope} 공표 실적(${info.actual_through}까지)으로 만든 발전연료 전망입니다. 같은 발전량·석탄 비중이면 효율 ${fmt(demand.implied_efficiency * 100, '%')}에 해당합니다.${tonnes}${lng}`;
    }
    return `석탄 수요는 Ember 발전 실적 ${region.power.actual_through}까지의 발전량·석탄 비중에 효율 36%를 적용한 추정입니다.${tonnes}${reference ? ` 참고: ${reference.scope}만 집계한 공표 실적 기반 전망은 ${fmt(reference.mt, ' 백만 톤')}이며, 민자 발전소가 빠져 있어 수요로 쓰지 않습니다.` : ''}${lng}`;
}

function coalScenario(region) {
    if (!Number.isFinite(total(region.power.months, 'electricity_pj'))) return el('span');
    // With reported burn, the efficiency is the one the burn implies for the same generation and share.
    const base = total(region.power.months, 'coal_demand_pj') ?? total(region.power.months, 'coal_input_pj');
    const efficiency = region.power.coal_demand?.implied_efficiency ?? region.power.efficiency;
    const generation = total(region.power.months, 'electricity_pj');
    const baseShare = base * efficiency / generation;
    return details('발전용 석탄 · 발전량·석탄 비중·효율 변경',
        note(`3개월 기준 · 전체 발전 ${fmt(generation, ' PJ(전력)')} · 석탄 발전 비중 ${fmt(baseShare * 100, '%')} · 기준 효율 ${fmt(efficiency * 100, '%')}${region.power.coal_demand?.implied_efficiency ? (({official: ' (공식 전망에서 역산)', calibrated: ' (실제 석탄 소비에서 역산)'})[region.power.coal_demand.basis] || ' (공표 실적에서 역산)') : ''}`),
        ...controls([
            ['activity', '총발전량 변화 (%)', -100, null, 0],
            ['share', '석탄 발전 비중 (%)', 0, 100, +(baseShare * 100).toFixed(5)],
            ['efficiency', '석탄 발전 효율 (%)', 0.01, 100, +(efficiency * 100).toFixed(3)],
        ], values => {
            if (!Object.values(values).every(Number.isFinite)) return '발전량 변화, 석탄 비중, 효율을 입력하세요.';
            const fuel = generation * (1 + values.activity / 100) * values.share / values.efficiency;
            const change = Math.abs(fuel - base) < .05 ? 0 : fuel - base;
            return `발전용 석탄 투입 ${fmt(fuel, ' PJ')} · 기준 대비 ${signed.format(change)} PJ`;
        }));
}

// Severe case of a market: cold (HDD) or heat (CDD), whichever its window normally weighs more.
function severeText(gas, id) {
    const severe = gas?.severe_return;
    if (!severe?.[id]) return null;
    const anomaly = severe[id].anomaly_c;
    return `${severe.kind === 'cold' ? '한랭' : '고온'} ${signed.format(anomaly)}°C`;
}

function degreeDays(row) {
    const heating = row.projected_hdd ?? row.normal_hdd, cooling = row.projected_cdd ?? row.normal_cdd;
    return `난방 ${fmt(heating)} · 냉방 ${fmt(cooling)}`;
}

// Coal demand of one month under a weather case; the adopted figure when the case has none.
function coalCase(row, scenario, unit) {
    const value = row[`coal_${scenario}_${unit}`];
    return value !== undefined ? value : row[`coal_demand_${unit}`];
}

function powerWeatherNote(weather) {
    if (weather.method === 'official') return '석탄 시나리오: 공식 연간 수치를 나눈 값이라 기온 조건별로 바꾸지 않습니다.';
    const score = weather.verified?.weather;
    const replay = score ? ` 관측 기온 재현 ${score.winters}개 해 · 기준 MAE ${fmt(score.baseline_mae_pj, ' PJ')} → ${fmt(score.candidate_mae_pj, ' PJ')}.` : '';
    const long = weather.lengthened;
    const lengthened = long ? ` 재현에는 Ember 발전 실적 앞뒤를 ${long.source === 'eppo' ? '태국 에너지정책청(EPPO) 월별 발전량' : '인도 전력망 운영사(Grid-India) 월별 전력 수요'}${long.source === 'eppo' ? '으' : ''}로 이어 ${long.from}부터의 실적을 썼습니다(겹친 ${long.overlap}개월 비율로 맞춤).` : '';
    return weather.cold_warm_verified
        ? `석탄 시나리오: 총발전량이 기온을 따른다는 재현 검증을 통과했습니다(${labels[weather.method]}). 기온 조건으로 늘거나 준 발전량은 그 달 석탄 비중만큼 석탄이 채운다고 보고 효율로 나눴습니다.${replay}${lengthened}`
        : `석탄 시나리오: 총발전량의 기온 효과가 재현 검증을 통과하지 못해(${long ? '긴 실적으로도 효과가 작음' : '월별 발전 실적이 짧거나 효과가 작음'}) 조건별 석탄 값은 검증되지 않은 민감도입니다. 늘거나 준 발전량은 그 달 석탄 비중만큼 석탄이 채운다고 봅니다.${replay}${lengthened}`;
}

function marketPanel(region, scenario, payload, inventory, state, unit) {
    const scenarioKey = scenario() + '_pj';
    const gas = region.gas, power = region.power;
    const window = `${payload.periods[0]}~${payload.periods.at(-1)}`;
    const issueMonth = payload.forecast_issue.slice(0, 7);
    const rows = payload.periods.map((period, index) => {
        const row = gas?.months[index], coal = power?.months[index];
        return [
            period, row ? fmt(scaled(row[scenarioKey], unit), unit.short) : '—', row ? fmt(scaled(row.normal_pj, unit), unit.short) : '—',
            row ? degreeDays(row) : '—',
            !row ? '—' : gas.lng_importer ? fmt(lngMt(lngNeed(row, scenario()), payload.conversion), ' 백만 톤') : fmt(lngMt(row.lng_import_pj, payload.conversion), ' 백만 톤'),
            row ? fmt(lngMt(row.lng_export_pj, payload.conversion), ' 백만 톤') : '—',
            !coal ? '자료 없음' : Number.isFinite(coalCase(coal, scenario(), 'mt')) ? `${fmt(coalCase(coal, scenario(), 'mt'), ' 백만 톤')} · ${fmt(coalCase(coal, scenario(), 'pj'), ' PJ')}` : fmt(coalCase(coal, scenario(), 'pj') ?? coal.coal_input_pj, ' PJ'),
        ];
    });
    const readout = [
        el('h4', `${region.label} · ${window} 월별 전망`, 'section-title'),
        note(gas
            ? `가스 ${labels[gas.demand_scope]} · ${gas.actual_from}~${gas.actual_through} ${gas.actual_months}개월 · ${labels[gas.method]}${gas.weather_verified ? '' : ' · 계절예보 보정 미채택'}`
            : '가스 월별 수요 실적이 없거나 18개월 넘게 끊겨 가스 전망을 내지 않습니다.'),
        table(['월', `가스 수요 (${unit.label})`, '평년 기준', `도일${gas?.months.some(row => row.projected_hdd != null) ? ' (NOAA 예보)' : ' (평년)'}`, gas?.lng_importer ? 'LNG 필요량' : 'LNG 수입', 'LNG 수출', '발전용 석탄 수요'], rows),
        ...(gas?.power_proxy ? [note(`가스 월별 수요 실적이 끊겨 발전용 가스만 추정합니다. Ember 가스 발전량을 효율 ${fmt(gas.power_proxy.efficiency * 100, '%')}로 나눴습니다(${gas.power_proxy.basis === 'own' ? `이 나라의 JODI 발전용 가스 투입과 겹치는 ${gas.power_proxy.months}개월에서 구함` : '남·동남아 국가들의 JODI 발전용 가스 투입과 Ember 발전량에서 구한 효율의 중앙값'}). 산업·도시가스 수요는 빠져 있어 묶음 합계에 넣지 않습니다.`)] : []),
        ...(gas?.extended?.flows?.demand?.from ? [note(`가스 수요·LNG 수입은 JODI 실적에 인도 석유계획분석국(PPAC) 월별 자료를 ${gas.extended.flows.demand.from}~${gas.extended.flows.demand.through}로 이어 붙였습니다. 단위는 두 자료가 겹치는 ${gas.extended.flows.demand.overlap}개월의 비율로 맞췄습니다.`)] : []),
        ...(gas?.official ? [note(`가스 수요·LNG 수출입은 ${gas.official.label} ${gas.official.released}판 공식 전망입니다. 다른 기온 조건은 공식 전망에 이 모형의 기온 효과를 더했습니다. 이 모형 자체 전망은 3개월 합계 ${fmt(scaled(gas.official.model_pj, unit), unit.short)}입니다.`)] : []),
        ...(gas?.lng_importer ? [note('LNG 필요량은 최근 3년 동월 LNG 수입에, 선택한 조건의 가스 수요가 최근 3년 동월 수요보다 많거나 적은 만큼을 더한 값입니다. 배관 수입·자국 생산은 평소 수준으로 두었습니다. EU는 늘어난 수요를 재고 인출로 먼저 채울 수 있습니다.')] : []),
        note(power ? coalNote(region) : '월별 석탄 발전 실적(Ember)이나 공식 수치가 없어 발전용 석탄 수요를 내지 않습니다.'),
        ...(power?.weather ? [note(powerWeatherNote(power.weather))] : []),
    ];
    if (gas) {
        const checks = [
            ['관측 기온 · 난방·냉방도일 추가', gas.verified.observed?.weather],
            ['관측 기온 · Niño 3.4 추가', gas.verified.observed?.enso],
            [`NOAA ${issueMonth} 예보와 같은 간격의 예보 · ${labels[gas.method]}`, gas.verified.noaa],
        ];
        const validation = checks.filter(([, score]) => score).map(([label, score]) =>
            [label, `${score.from}~${score.through} · ${score.winters}개 해`,
                fmt(score.baseline_mae_pj, ' PJ'), fmt(score.candidate_mae_pj, ' PJ')]);
        const selected = scenario();
        if (['noaa', 'severe10', 'severe20'].includes(selected) && !gas.cold_warm_verified) {
            readout.push(note('이 시장은 가스 수요의 관측 기온 재현에서 기온 모형이 최근 3년 동월 기준을 넘지 못했습니다. 기온 조건별 가스 값은 검증되지 않은 민감도입니다.'));
        } else if (selected === 'noaa' && !gas.weather_verified) {
            readout.push(note('NOAA 예보를 넣은 과거 재현이 기준을 넘지 못해, 채택 전망에는 평년 기온을 썼습니다.'));
        }
        const severe = gas.severe_return;
        if (severe && ['severe10', 'severe20'].includes(selected)) {
            const kind = severe.kind === 'cold' ? '난방도일' : '냉방도일';
            const key = severe.kind === 'cold' ? 'hdd' : 'cdd';
            readout.push(note(`${labels[selected]}: 1991~2020년 ${severe.years}개 해의 같은 3개월 ${kind} ${selected === 'severe10' ? '상위 10%' : '상위 5%'} 수준(${fmt(severe[selected][key], ' 도일')}, 평년 ${fmt(severe[`normal_${key}`], ' 도일')})입니다. 평년보다 3개월 내내 ${fmt(Math.abs(severe[selected].anomaly_c), '°C')} ${severe.kind === 'cold' ? '낮은' : '높은'} 기온에 해당합니다.`));
        }
        if (validation.length) {
            readout.push(details('과거 같은 3개월 재현 검증',
                table(['검증', '시작 연도', '기준 MAE', '추가 후 MAE'], validation),
                note(`관측 기온 재현은 최근 15년의 같은 3개월을, 각각 시작 4개월 전까지 공개된 실적만으로 학습하고 실제 관측 기온을 넣어 맞혀 봅니다. 8개 해 이상에서 오차가 5% 넘게 줄어든 모형을 시장마다 따로 채택합니다. NOAA 예보 재현은 지금과 같은 간격으로 앞서 나온 당시 예보를 넣어 5개 해 이상에서 같은 기준을 넘을 때만 채택 전망에 씁니다. 난방도일 기준 ${payload.conversion.heating_base_c ?? 18}°C · 냉방도일 기준 ${payload.conversion.cooling_base_c ?? 21}°C · 일별 온도 ${gas.temperature_history.from}~${gas.temperature_history.through} · 평년 1991~2020년.`)));
        }
        const flows = Object.entries(gas.latest_flows).map(([key, row]) =>
            [units[key], row.period, fmt(row.value, ' PJ')]);
        if (flows.length) readout.push(details('월별 에너지밸런스 최신 실적', table(['가스 흐름', '기준월', '에너지'], flows)));
    }
    readout.push(annual(region));
    if (power) readout.push(coalScenario(region));
    readout.push(...heating(region));
    if (gas) readout.push(procurement(region, payload.periods, scenario, payload.conversion.lng_ncv_gj_t, inventory, state));
    return readout;
}

export function mountBalance(panel, payload) {
    const inventoryIds = {EU27: 'agsi:EU', USA: 'png.nw2_epg0_swo_r48_bcf.w'};
    let inventories = {};
    const entries = Object.entries(payload.regions);
    const groupNames = payload.groups || {core: '동북아·미국·EU'};
    const groups = Object.keys(groupNames).map(id => [id, entries.filter(([, item]) => (item.group || 'core') === id)])
        .filter(([, members]) => members.length);
    const [regionLabel, region] = select('국가·시장', entries.map(([id, item]) => [id, item.label]), 'JPN');
    const [unitLabel, unitChoice] = select('가스 단위', [['bcf', 'bcf'], ['lng', 'LNG 환산 백만 톤'], ['pj', 'PJ']], 'bcf');
    const scenarioIds = payload.scenarios || ['forecast', 'noaa', 'normal', 'severe10', 'severe20'];
    const window = `${payload.periods[0]}~${payload.periods.at(-1)}`;
    let chosen = 'forecast';
    const options = el('div');
    options.style.cssText = 'display:flex;gap:14px;flex-wrap:wrap;margin-block:8px';
    options.append(unitLabel);
    const conclusion = el('div'), weather = el('div'), byScenario = el('div'), market = el('div');
    const detailOptions = el('div');
    detailOptions.style.cssText = 'display:flex;gap:14px;flex-wrap:wrap;margin-block:8px';
    detailOptions.append(regionLabel);
    const planner = Object.fromEntries(entries.map(([id]) => [id, {inputs: {}}]));
    const sources = el('p', null, 'stock-note');
    for (const [name, url] of Object.values(payload.sources)) {
        if (sources.childNodes.length) sources.append(' · ');
        sources.append(link(name, url));
    }
    panel.replaceChildren(
        el('h3', '석탄·LNG 3개월 수급 전망', 'section-title'),
        note(`${window} · 매월 앞으로 3개월을 다시 계산 · 자료 기준 ${payload.as_of} · NOAA 기준 ${payload.forecast_issue}`),
        options,
        el('h4', `결론 · ${window} 예측`, 'section-title'), conclusion,
        el('h4', '날씨 시나리오 · 골라 보기', 'section-title'), weather,
        el('h4', '시나리오별 수요', 'section-title'), byScenario,
        el('h4', '시장별 세부', 'section-title'), detailOptions, market, details('자료와 방법론', sources),
    );
    const withGas = members => members.filter(([, item]) => item.gas);
    const meanAir = item => {
        const values = (item.gas?.months || []).map(row => row.air_c);
        return values.length && values.every(Number.isFinite) ? values.reduce((a, b) => a + b, 0) / values.length : null;
    };
    const perMarket = text => withGas(entries).map(([, item]) => `${item.label} ${text(item)}`).join(' · ');
    const describe = id => {
        if (id === 'forecast') {
            const noaa = withGas(entries).filter(([, item]) => item.gas.weather_verified).map(([, item]) => item.label);
            return `시장마다 과거 같은 3개월 재현을 통과한 방법을 씁니다. ${noaa.length ? `${noaa.join('·')}은 NOAA 예보 기온, ` : ''}나머지는 평년 기온입니다.`;
        }
        if (id === 'noaa') return `NOAA ${payload.forecast_issue} 계절예보의 ${window} 평균 기온 편차: ${perMarket(item => Number.isFinite(meanAir(item)) ? `${signed.format(meanAir(item))}°C` : '자료 없음')}.`;
        if (id === 'normal') return '1991~2020년 평균 기온(평년)입니다.';
        const share = id === 'severe10' ? '상위 10%' : '상위 5%';
        return `1991~2020년 같은 3개월 중 난방도일(추운 시기) 또는 냉방도일(더운 시기) ${share} 수준: ${perMarket(item => severeText(item.gas, id) || '자료 없음')} (평년 대비, 3개월 내내).`;
    };
    function repaint() {
        const unit = gasUnit(payload.conversion, unitChoice.value);
        const marketButton = (id, item) => {
            const button = el('button', item.label);
            button.type = 'button';
            button.setAttribute('aria-pressed', String(id === region.value));
            button.addEventListener('click', () => { region.value = id; repaint(); });
            return button;
        };
        const counted = (item, part) => item[part] && !(part === 'gas' && item.gas.demand_scope === 'power');
        const sumOf = (members, key, part = 'gas') => {
            const values = members.filter(([, item]) => counted(item, part)).map(([, item]) => total(item[part].months, key));
            return values.length && values.every(Number.isFinite) ? values.reduce((a, b) => a + b, 0) : null;
        };
        const show = value => fmt(scaled(value, unit));
        const change = (value, normal) => Number.isFinite(value) && Number.isFinite(normal)
            ? signed.format(unit.convert(value - normal)) : '자료 없음';
        const coalBasis = item => !item.power ? '—' : item.power.coal_demand?.annual_mt ? '정부 공식 배정량' : item.power.coal_demand?.basis === 'calibrated' ? '추정 · 실제 소비로 보정' : ({official: 'EIA 공식 전망', reported: '발전소 공표 실적 기반'})[item.power.coal_demand?.basis] || '발전량 × 석탄 비중 추정';
        const gasBasis = item => !item.gas ? '자료 없음' : item.gas.demand_scope === 'power' ? '발전용만 추정(합계 제외)' : item.gas.official ? 'EIA 공식 전망' : item.gas.weather_verified ? '모형 · NOAA 예보 기온' : '모형 · 평년 기온';
        const lngCell = (item, scenario) => !item.gas ? '—' : !Number.isFinite(total(item.gas.months, 'lng_export_pj')) && !item.gas.lng_importer ? '자료 없음' : item.gas.lng_importer ? fmt(lngMt(lngTotal(item, scenario), payload.conversion), ' 백만 톤')
            : `수출 ${fmt(lngMt(total(item.gas.months, 'lng_export_pj'), payload.conversion), ' 백만 톤')}`;
        const lngSum = (members, scenario) => {
            const values = members.filter(([, item]) => item.gas?.lng_importer).map(([, item]) => lngTotal(item, scenario));
            return values.length && values.every(Number.isFinite) ? values.reduce((a, b) => a + b, 0) : null;
        };
        const coalOf = item => item.power ? fmt(total(item.power.months, 'coal_demand_mt'), ' 백만 톤') : '자료 없음';

        // 1. Conclusion: the adopted outlook for gas and power coal, one table per group.
        const blocks = [];
        for (const [groupId, members] of groups) {
            const gasTotal = sumOf(members, 'forecast_pj'), gasNormal = sumOf(members, 'normal_pj');
            const coalTotal = sumOf(members, 'coal_demand_mt', 'power');
            const lngTotalNow = lngSum(members, 'forecast');
            const gasMarkets = members.filter(([, item]) => counted(item, 'gas')).length;
            const coalMarkets = members.filter(([, item]) => item.power).length;
            const lead = el('p', [
                Number.isFinite(gasTotal) && Number.isFinite(gasNormal)
                    ? `${groupNames[groupId]} ${gasMarkets}개 시장 가스 수요는 ${fmt(scaled(gasTotal, unit), unit.short)}${Math.abs(unit.convert(gasTotal - gasNormal)) < 0.05 ? '로 평년 기온일 때와 같습니다.' : `로 평년 기온일 때보다 ${fmt(Math.abs(unit.convert(gasTotal - gasNormal)), unit.short)} ${gasTotal < gasNormal ? '적습니다' : '많습니다'}.`}`
                    : `${groupNames[groupId]}: 일부 시장 자료가 없어 가스 합계를 내지 않았습니다.`,
                Number.isFinite(lngTotalNow) ? ` LNG 수입국 필요량은 ${fmt(lngMt(lngTotalNow, payload.conversion), ' 백만 톤')},` : '',
                Number.isFinite(coalTotal) ? ` 발전용 석탄 수요는 ${coalMarkets}개 시장 ${fmt(coalTotal, ' 백만 톤')}입니다.` : '',
            ].join(''));
            lead.style.cssText = 'font-weight:600;margin-block:6px';
            const rows = members.map(([id, item]) => {
                const gas = total(item.gas?.months, 'forecast_pj');
                return [marketButton(id, item), item.gas ? show(gas) : '자료 없음',
                    item.gas ? change(gas, total(item.gas.months, 'normal_pj')) : '—', gasBasis(item),
                    lngCell(item, 'forecast'), coalOf(item), coalBasis(item)];
            });
            rows.push([`${groupNames[groupId]} 합계`, show(gasTotal), change(gasTotal, gasNormal), '—',
                Number.isFinite(lngTotalNow) ? `수입국 ${fmt(lngMt(lngTotalNow, payload.conversion), ' 백만 톤')}` : '—',
                fmt(coalTotal, ' 백만 톤'), '—']);
            blocks.push(el('h5', groupNames[groupId], 'section-title'), lead,
                table(['시장', `가스 수요 (${unit.label})`, '평년 기온 대비', '가스 근거', 'LNG 필요량', '발전용 석탄 수요', '석탄 근거'], rows));
        }
        conclusion.replaceChildren(...blocks,
            note(`${unit.label === 'bcf' ? 'bcf는 EIA 미국 평균 열량 1,037 Btu/cf로 환산했습니다. ' : unit.label === 'PJ' ? '' : 'LNG 환산은 49.2 GJ/톤이며 배관 가스·자국 생산분도 LNG로 바꿔 센 값입니다. '}석탄은 채택 전망(평년 기온 기준)이며, 기온 조건별 석탄은 아래 시나리오별 수요에 있습니다. 중국·태국 등 일부 가스 소비는 공급으로 계산한 내수입니다. 남·동남아시아는 기온 효과가 아직 검증되지 않아 최근 3년 동월 기준이 중심입니다. 인도 가스는 PPAC 월별 자료로 최신화했고, 인도네시아 석탄은 정부 배정량, 가스 실적이 끊긴 나라는 발전용 가스만 추정해 합계에서 뺐습니다.`));

        // 2. Weather scenarios to choose from.
        const cards = el('div');
        cards.style.cssText = 'display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(220px,1fr))';
        for (const id of scenarioIds) {
            const card = el('button');
            card.type = 'button';
            card.setAttribute('aria-pressed', String(id === chosen));
            card.style.cssText = `text-align:left;padding:10px;border-radius:8px;border:1px solid ${id === chosen ? 'currentColor' : 'rgba(127,127,127,.35)'};background:${id === chosen ? 'rgba(127,127,127,.15)' : 'transparent'};color:inherit;cursor:pointer`;
            const title = el('strong', labels[id]);
            title.style.display = 'block';
            const body = el('span', describe(id));
            body.style.cssText = 'display:block;font-size:12px;opacity:.85;margin-top:4px';
            card.append(title, body);
            card.addEventListener('click', () => { chosen = id; repaint(); });
            cards.append(card);
        }
        weather.replaceChildren(cards);

        // 3. Demand under every scenario, the chosen one marked, per group.
        const tables = [];
        for (const [groupId, members] of groups) {
            const gasMembers = withGas(members);
            if (!gasMembers.length) continue;
            const normal = sumOf(gasMembers, 'normal_pj');
            tables.push(el('h5', groupNames[groupId], 'section-title'), table([`가스 수요 · ${unit.label}`, ...gasMembers.map(([, item]) => item.gas.demand_scope === 'power' ? `${item.label}(발전용)` : item.label), '합계', '평년 대비'],
                scenarioIds.map(id => {
                    const values = gasMembers.map(([, item]) => total(item.gas.months, id + '_pj'));
                    const summed = gasMembers.filter(([, item]) => counted(item, 'gas')).map(([, item]) => total(item.gas.months, id + '_pj'));
                    const all = summed.every(Number.isFinite) ? summed.reduce((a, b) => a + b, 0) : null;
                    return [`${id === chosen ? '▶ ' : ''}${labels[id]}`, ...values.map(show), show(all), change(all, normal)];
                })));
            const importers = gasMembers.filter(([, item]) => item.gas.lng_importer);
            if (importers.length) {
                tables.push(table(['LNG 필요량 · 백만 톤', ...importers.map(([, item]) => item.label), '수입국 합계', '평년 대비'],
                    scenarioIds.map(id => {
                        const all = lngSum(importers, id), base = lngSum(importers, 'normal');
                        return [`${id === chosen ? '▶ ' : ''}${labels[id]}`,
                            ...importers.map(([, item]) => fmt(lngMt(lngTotal(item, id), payload.conversion))),
                            fmt(lngMt(all, payload.conversion)),
                            Number.isFinite(all) && Number.isFinite(base) ? signed.format(lngMt(all - base, payload.conversion)) : '자료 없음'];
                    })));
            }
        }
        for (const [groupId, members] of groups) {
            const coalMembers = members.filter(([, item]) => item.power);
            if (!coalMembers.length) continue;
            const coalTotal = id => {
                const values = coalMembers.map(([, item]) => total(item.power.months.map(row => ({value: coalCase(row, id, 'mt')})), 'value'));
                return values.every(Number.isFinite) ? values.reduce((a, b) => a + b, 0) : null;
            };
            tables.push(el('h5', `${groupNames[groupId]} · 발전용 석탄`, 'section-title'),
                table(['발전용 석탄 · 백만 톤', ...coalMembers.map(([, item]) => item.label), '합계', '평년 대비'],
                    scenarioIds.map(id => {
                        const all = coalTotal(id), base = coalTotal('normal');
                        return [`${id === chosen ? '▶ ' : ''}${labels[id]}`,
                            ...coalMembers.map(([, item]) => fmt(total(item.power.months.map(row => ({value: coalCase(row, id, 'mt')})), 'value'))),
                            fmt(all), Number.isFinite(all) && Number.isFinite(base) ? signed.format(all - base) : '자료 없음'];
                    })));
        }
        const unverified = withGas(entries).filter(([, item]) => !item.gas.cold_warm_verified).map(([, item]) => item.label);
        const coalUnverified = entries.filter(([, item]) => item.power && !item.power.weather?.cold_warm_verified).map(([, item]) => item.label);
        byScenario.replaceChildren(...tables,
            note(`석탄의 채택 전망은 평년 기온 기준이고, 다른 조건은 총발전량의 기온 효과만큼 석탄이 늘거나 줄어든 값입니다.${[
                unverified.length ? ` 가스는 ${unverified.join('·')}` : '',
                coalUnverified.length ? ` 석탄은 ${coalUnverified.join('·')}` : '',
            ].filter(Boolean).join(',')}${unverified.length || coalUnverified.length ? '의 기온 효과가 검증되지 않아 시나리오 간 차이가 민감도 수준입니다.' : ''}`));
        market.replaceChildren(...marketPanel(payload.regions[region.value], () => chosen, payload, inventories[inventoryIds[region.value]], planner[region.value], unit));
    }
    region.addEventListener('change', repaint);
    unitChoice.addEventListener('change', repaint);
    repaint();
    return storage => {
        if (storage?.schema_version !== 'gas_storage_v1') return;
        inventories = Object.fromEntries(storage.series
            .filter(item => ['ok', 'partial', 'stale'].includes(item.status)
                && item.latest?.period <= payload.as_of)
            .map(item => [item.id, item]));
        const spot = market.querySelector('[data-balance-inventory]');
        if (spot) spot.textContent = inventoryText(inventories[inventoryIds[region.value]]);
    };
}

const powerMethods = {
    last_year: '전년 동월', seasonal: '최근 동월 평균', recent_trend: '최근 12개월의 발전량·비중 변화',
};

function fuelTable(months) {
    return table(['기간', '총발전 (TWh)', '석탄 발전 (TWh)', '석탄 투입 (PJ)', '가스 발전 (TWh)', '가스 투입 (PJ)'],
        months.map(row => [row.period, fmt(row.generation_twh), fmt(row.coal?.generation_twh), fmt(row.coal?.input_pj),
            fmt(row.gas?.generation_twh), fmt(row.gas?.input_pj)]));
}

function fuelSwitch(rows, efficiency) {
    const coal = rows.reduce((sum, row) => sum + row.coal.generation_twh, 0);
    const gas = rows.reduce((sum, row) => sum + row.gas.generation_twh, 0);
    return details('석탄·가스 발전 전환 계산',
        note('두 연료의 합계 발전량을 고정합니다. 양수는 석탄에서 가스로, 음수는 가스에서 석탄으로 옮기는 발전량입니다.'),
        ...controls([
            ['transfer', '옮길 발전량 (TWh)', -gas, coal, 0],
            ['coalEfficiency', '석탄 발전 효율 (%)', 0.01, 100, efficiency.coal * 100],
            ['gasEfficiency', '가스 발전 효율 (%)', 0.01, 100, efficiency.gas * 100],
            ['lngShare', '가스 투입 중 LNG 공급 비중 (%)', 0, 100],
            ['lngNcv', 'LNG 저위발열량 (GJ/톤)', 0.01, null, 49.2],
        ], values => {
            const {transfer, coalEfficiency, gasEfficiency, lngShare, lngNcv} = values;
            if (![transfer, coalEfficiency, gasEfficiency].every(Number.isFinite)) {
                return '전환량은 각 연료의 전망 발전량 이내로 입력하고 두 효율을 지정하세요.';
            }
            const coalInput = (coal - transfer) * 3.6 / (coalEfficiency / 100);
            const gasInput = (gas + transfer) * 3.6 / (gasEfficiency / 100);
            const result = `석탄 투입 ${fmt(coalInput, ' PJ')} · 가스 투입 ${fmt(gasInput, ' PJ')}`;
            if (!Number.isFinite(lngShare) || !Number.isFinite(lngNcv)) return result;
            const equivalent = gasInput * (lngShare / 100) * 1e6 / lngNcv;
            return `${result} · 입력한 비중의 LNG 환산량 ${fmt(equivalent, ' 톤')}`;
        }));
}

const mixLabels = {coal: '석탄', gas: '천연가스', renewables: '재생에너지', nuclear: '원전', other: '기타'};
const mixFuels = Object.keys(mixLabels);

function mixAllocation(switches, source, blocked = new Set()) {
    const weights = switches[source]?.weights || {};
    const eligible = Object.entries(weights).filter(([key, value]) => key !== source && !blocked.has(key) && value > 0);
    const sum = eligible.reduce((total, [, value]) => total + value, 0);
    return Object.fromEntries(eligible.map(([key, value]) => [key, value / sum]));
}

export function projectPowerMix(base, switches, policies, options) {
    const {year, source, destination, shift, growth, adjustments} = options;
    if (!Number.isInteger(year) || !Number.isFinite(growth) || growth <= -100 ||
        (!adjustments && (!Number.isFinite(shift) || shift < 0))) {
        return {error: '정책 연도, 총발전 증감률, 이동할 비중을 확인하세요.'};
    }
    const blocked = new Set(policies.filter(policy => policy.fuel &&
        (policy.from_year != null ? year >= policy.from_year : year < policy.before_year)).map(policy => policy.fuel));
    const mix = Object.fromEntries(mixFuels.map(fuel => [fuel, base[fuel] * (1 + growth / 100)]));
    const total = Object.values(mix).reduce((sum, value) => sum + value, 0);
    if (!Number.isFinite(total) || total <= 0) return {error: '총발전량을 확인하세요.'};
    const forced = {};
    for (const fuel of blocked) {
        if (mix[fuel] <= 1e-8) continue;
        const rates = mixAllocation(switches, fuel, blocked);
        if (!Object.keys(rates).length) return {error: `${mixLabels[fuel]} 제한량을 배분할 관측 자료가 부족합니다.`};
        forced[fuel] = {amount: mix[fuel], rates};
        mix[fuel] = 0;
        for (const [key, ratio] of Object.entries(rates)) mix[key] += forced[fuel].amount * ratio;
    }
    if (adjustments) {
        const changes = mixFuels.slice(0, -1).map(fuel => adjustments[fuel]);
        if (!changes.every(Number.isFinite)) return {error: '네 전원의 비중 증감을 입력하세요.'};
        changes.push(-changes.reduce((sum, change) => sum + change, 0));
        for (const [index, fuel] of mixFuels.entries()) {
            const value = mix[fuel] + total * changes[index] / 100;
            if (value < -1e-8) return {error: `${mixLabels[fuel]} 비중이 0%보다 작습니다.`};
            if (blocked.has(fuel) && value > 1e-8) return {error: `${mixLabels[fuel]}은 선택 연도에 늘릴 수 없습니다.`};
            mix[fuel] = Math.max(0, value);
        }
        return {mix, total, allocation: {}, forced, blocked};
    }
    const allocation = destination === 'observed' ? mixAllocation(switches, source, blocked)
        : destination !== source && !blocked.has(destination) ? {[destination]: 1} : {};
    const shifted = total * shift / 100;
    if (shifted > mix[source] + 1e-8) {
        return {error: `${mixLabels[source]}에서 이동할 수 있는 비중은 ${fmt(100 * mix[source] / total, '%p')}입니다.`};
    }
    if (shift && !Object.keys(allocation).length) return {error: '선택한 전환에 적용할 수 있는 도착 전원이 없습니다.'};
    mix[source] = Math.max(0, mix[source] - shifted);
    for (const [fuel, ratio] of Object.entries(allocation)) mix[fuel] += shifted * ratio;
    return {mix, total, allocation, forced, blocked};
}

function transitionPanel(transition, efficiency) {
    const {months, switches, policies} = transition;
    const [periodLabel, period] = select('전망 기간', [['winter', '3개월 합계'], ['next', months[1].period]], 'winter');
    const [sourceLabel, source] = select('줄일 전원', Object.entries(mixLabels), 'coal');
    const [targetLabel, target] = select('늘릴 전원', [['observed', '관측 비율로 배분'], ...Object.entries(mixLabels)], 'observed');
    const [modeLabel, mode] = select('조정 방식', [['transfer', '전원 간 이동'], ['direct', '여러 전원 동시 조정']], 'transfer');
    const options = el('div');
    options.style.cssText = 'display:flex;flex-wrap:wrap;gap:8px;margin-block:8px';
    options.append(periodLabel, modeLabel, sourceLabel, targetLabel);
    const result = el('div');
    const rules = policies.length ? details('정책과 설비 기준', table(['정책·설비 근거', '모형 반영'], policies.map(policy => {
        const summary = el('span');
        summary.append(link(policy.label, policy.url), ` · ${policy.kind}`);
        return [summary, policy.fuel ? '시나리오에 적용' : '계획·목표 참고'];
    }))) : note('연도별로 적용할 정책·설비 조건은 확인된 자료가 있는 시장에서 제공합니다.');
    const history = Object.keys(switches).length ? details('관측된 전원 간 전환 비율',
        note(`Ember 월별 실적 ${transition.history_through}까지. 최근 60개 관측월에서 전년 동월 대비 비중이 줄어든 전원의 감소분을 같은 달 증가한 전원에 비례 배분했습니다. 12개 월 이상 관측된 경우만 표시합니다.`),
        table(['감소 전원', '관측 월', ...Object.values(mixLabels)], mixFuels.filter(fuel => switches[fuel]).map(fuel => {
            const ratios = mixAllocation(switches, fuel);
            return [mixLabels[fuel], `${switches[fuel].samples}개월`, ...mixFuels.map(dest =>
                dest === fuel ? '—' : fmt((ratios[dest] || 0) * 100, '%'))];
        }))) : note('관측 전환 비율 산출에 필요한 표본이 부족합니다.');
    let values;
    const change = (previous, next, unit) => `${fmt(previous, unit)} → ${fmt(next, unit)} (${signed.format(next - previous)}${unit})`;
    const ratiosText = rates => Object.entries(rates).map(([fuel, fraction]) => `${mixLabels[fuel]} ${fmt(100 * fraction, '%')}`).join(' · ');
    function repaint() {
        if (!values) return '';
        const usage = period.value === 'next' ? [months[1]] : months;
        const base = Object.fromEntries(mixFuels.map(fuel => [fuel, usage.reduce((sum, row) => sum + row.twh[fuel], 0)]));
        const baseline = Object.values(base).reduce((sum, value) => sum + value, 0);
        const adjustments = mode.value === 'direct' ? Object.fromEntries(mixFuels.slice(0, -1).map(fuel => [fuel, values[fuel]])) : null;
        const projection = projectPowerMix(base, switches, policies,
            {...values, source: source.value, destination: target.value, adjustments});
        if (projection.error) {
            result.replaceChildren();
            return projection.error;
        }
        const {mix, total, forced, allocation, blocked} = projection;
        const demand = ['coal', 'gas'].map(fuel => {
            const coefficient = 3.6 / efficiency[fuel];
            return [`${mixLabels[fuel]} 투입 열량`, change(base[fuel] * coefficient, mix[fuel] * coefficient, ' PJ')];
        });
        if (Number.isFinite(values.coalNcv)) {
            const factor = 3.6 / efficiency.coal * 100 / values.coalNcv;
            demand.push(['석탄 환산량', change(base.coal * factor, mix.coal * factor, '만 톤')]);
        }
        if (Number.isFinite(values.lngShare)) {
            const factor = 3.6 / efficiency.gas * values.lngShare / 49.2;
            demand.push(['LNG 환산량', change(base.gas * factor, mix.gas * factor, '만 톤')]);
        }
        result.replaceChildren(
            table(['전원', '기준 → 시나리오 발전량', '기준 비중', '시나리오 비중'], [
                ...mixFuels.map(fuel => [mixLabels[fuel], change(base[fuel], mix[fuel], ' TWh'),
                    fmt(base[fuel] / baseline * 100, '%'), fmt(mix[fuel] / total * 100, '%')]),
                ['총발전', change(baseline, total, ' TWh'), '100%', '100%'],
            ]),
            table(['발전연료 수요', '기준 → 시나리오'], demand));
        const notes = Object.entries(forced).map(([fuel, {amount, rates}]) =>
            `${mixLabels[fuel]} 제한분 ${fmt(amount, ' TWh')} 재배분 (${ratiosText(rates)})`);
        if (blocked.size) notes.push(`선택 연도의 제외 전원 ${[...blocked].map(fuel => mixLabels[fuel]).join(', ')}`);
        if (!adjustments && values.shift) notes.push(`이동 비율 ${ratiosText(allocation)}`);
        return notes.join(' · ');
    }
    const inputs = controls([
        ['year', '정책 적용 연도', Number(months[0].period.slice(0, 4)), 2050, Number(months[1].period.slice(0, 4))],
        ['shift', '줄일 발전 비중 (%p)', 0, 100, 0],
        ...mixFuels.slice(0, -1).map(fuel => [fuel, `${mixLabels[fuel]} 비중 증감 (%p)`, -100, 100, 0]),
        ['growth', '총발전량 증감 (%)', -99, null, 0],
        ['coalNcv', '석탄 저위발열량 (GJ/톤)', 0.01, null],
        ['lngShare', '가스 투입 중 LNG 비중 (%)', 0, 100],
    ], input => { values = input; return repaint(); });
    const directNote = note('네 전원의 비중 변동 합계만큼 기타 전원 비중에서 조정합니다.');
    function syncMode() {
        const direct = mode.value === 'direct';
        sourceLabel.hidden = targetLabel.hidden = direct;
        for (const field of mixFuels.slice(0, -1)) inputs[0].querySelector(`[data-field="${field}"]`).hidden = !direct;
        inputs[0].querySelector('[data-field="shift"]').hidden = direct;
        directNote.hidden = !direct;
    }
    options.addEventListener('change', () => { syncMode(); inputs[1].textContent = repaint(); });
    syncMode();
    return details('전원 비중과 발전연료 수요',
        note('기존 석탄·가스 전망에 최근 동월 실적의 재생·원전·기타 구성을 결합합니다. 정책 연도 선택 시 같은 규모의 기준 전망에 해당 연도 조건을 적용합니다.'),
        options, directNote, ...inputs, result,
        note(`발전효율 석탄 ${efficiency.coal * 100}%, 가스 ${efficiency.gas * 100}% 적용. LNG 환산에는 사용자가 입력한 공급 비중과 49.2 GJ/톤을 사용합니다. 관측 비율은 동시 변화의 배분값이며 시간대별 급전·설비용량은 별도 검증이 필요합니다.`),
        rules, history);
}

function generationReference(data, month) {
    if (!data?.rows?.length) return null;
    const sources = note('');
    data.sources.forEach((source, index) => {
        if (index) sources.append(' · ');
        sources.append(link(source.label, source.url));
    });
    const panel = details('중국 석탄·가스 발전 공식 발표 대조',
        table(['기간', '지표', '국가에너지국 발표', 'Ember 계열', '차이'], data.rows.map(row => [
            row.period, row.metric, `${row.approximate ? '약 ' : ''}${fmt(row.official, row.unit === '%' ? '%' : ' TWh')}`,
            fmt(row.ember, row.unit === '%' ? '%' : ' TWh'),
            difference(row.ember - row.official, row.unit === '%' ? '%p' : ' TWh'),
        ])),
        note('Ember는 중국 통계국 화력 발전량을 IEA 자료로 연료별 분리하고, 기업 규모에 따른 누락을 보정합니다.'), sources);
    const scenarios = Object.entries(data.next_month ?? {});
    if (month && scenarios.length) {
        panel.append(el('h5', `${month.period} 공식 발표와의 차이가 이어지는 경우`, 'section-title'),
            table(['연료', '대조 기준', '기준 발전량', '조건부 발전량', '조건부 투입 열량', '기준 대비 열량'], scenarios.map(([fuel, row]) => [
                mixLabels[fuel], row.reference_period, fmt(month[fuel].generation_twh, ' TWh'),
                fmt(row.generation_twh, ' TWh'), fmt(row.input_pj, ' PJ'),
                difference(row.input_pj - month[fuel].input_pj, ' PJ'),
            ])),
            note('공식 발표와 Ember의 수준 차이가 이어지는 조건을 연료별로 따로 계산합니다. 기준 전망은 Ember 계열을 사용합니다.'));
    }
    panel.open = true;
    return panel;
}

const stressLabels = {coal: '석탄 발전', gas: '가스 발전', wind: '풍력 발전', load: '전력 수요',
    nuclear_unavailable: 'EDF 원전 정지 공시'};

export function stressFuelDelta(deltaGw, hours, efficiency) {
    return Number.isFinite(deltaGw) && Number.isFinite(hours) && hours > 0 && Number.isFinite(efficiency) && efficiency > 0
        ? deltaGw * hours / 1000 * 3.6 / efficiency : null;
}

function monthlyWeatherPanel(data, month, efficiency, source) {
    if (!data?.monthly_weather || data.monthly_weather.period !== month?.period) return null;
    const signal = data.monthly_weather;
    const fuels = ['coal', 'gas'];
    const result = el('div');
    const scenario = details(`${signal.period} 한파·저풍력 발전연료 시나리오`);
    const cases = [
        ['한파', data.scenario_validation?.cold ?? data.cold_validation],
        ['한파·저풍력', data.scenario_validation?.compound ?? data.fuel_validation],
    ];
    if (Number.isFinite(signal.air_c)) {
        const dated = note(`${signal.released} 발행 · 1월 평균 기온 편차 ${difference(signal.air_c, '°C')} · `);
        if (source) dated.append(link(source.label, source.url));
        scenario.append(dated);
    }
    scenario.append(table(['연료', '순차 검증', '전년 동월 MAE', '기온 반영 MAE', '기온 반영 발전량'], fuels.map(fuel => {
        const checked = signal.fuels[fuel];
        return [mixLabels[fuel], fmt(checked.test_years, '회'), fmt(checked.baseline_mae_twh, ' TWh'),
            fmt(checked.weather_mae_twh, ' TWh'), Number.isFinite(checked.generation_twh)
                ? fmt(checked.generation_twh, ' TWh') : '검증 보류'];
    })), ...controls([['hours', '한파 지속 시간 (시간)', 1, 744, 72]], ({hours}) => {
        result.replaceChildren();
        if (!Number.isFinite(hours)) return '조건 지속 시간을 입력하세요.';
        const rows = [['기준 전망', null], ...cases].map(([label, validation]) => [label, ...fuels.flatMap(fuel => {
            const baseline = month[fuel]?.generation_twh;
            const hourly = validation ? validation[fuel].applied_delta_gw : 0;
            if (!Number.isFinite(hourly) || !Number.isFinite(baseline)) return ['검증 보류', '검증 보류'];
            const generation = Math.max(0, baseline + hourly * hours / 1000);
            const fuelPJ = generation * 3.6 / efficiency[fuel];
            return [`${fmt(generation, ' TWh')} (${difference(generation - baseline, ' TWh')})`,
                `${fmt(fuelPJ, ' PJ')} (${difference(fuelPJ - baseline * 3.6 / efficiency[fuel], ' PJ')})`];
        })]);
        result.append(table(['조건', '석탄 발전', '석탄 투입', '가스 발전', '가스 투입'], rows));
        return '';
    }), result,
    note('시간대별 실측으로 검증된 변화만 입력한 시간 동안 적용합니다. 한파와 한파·저풍력은 각각 기준 전망과 비교합니다.'));
    if (data.scenario_validation) scenario.append(details('연료별 실측 검증',
        table(['조건', '연료', '매칭 실측', '검증 겨울', '변화 모형 MAE', '증감 0 MAE'], cases.flatMap(([label, rows]) =>
            fuels.map(fuel => {
                const record = rows[fuel];
                return [label, mixLabels[fuel], fmt(record.matched_hours, '시간'), fmt(record.tested_winters, '회'),
                    fmt(record.model_mae_gw, ' GW'), fmt(record.zero_delta_mae_gw, ' GW')];
            }))),
        note('2015–16부터 최대 11개 겨울 사용. 연료별 실측을 따로 검증합니다. 저풍력은 해당 겨울 풍력 발전 하위 25%입니다.')));
    return scenario;
}

function dispatchPanel(dataset, region, efficiency) {
    const market = dataset?.markets?.[region];
    if (!market?.winters?.length) return null;
    const {winters, fuel_validation: validation, installed_capacity: capacity} = market;
    const metrics = Object.keys(winters[0].actual_gw);
    const average = (basis, fuel) => total(winters.map(row => ({value: row[basis][fuel]})), 'value') / winters.length;
    const sources = el('p', null, 'stock-note');
    const sourceKeys = region === 'FRA' ? ['france', 'generation', 'weather', 'outages'] : ['generation', 'weather'];
    for (const [index, source] of sourceKeys.map(key => dataset.sources[key]).filter(Boolean).entries()) {
        if (index) sources.append(' · ');
        sources.append(link(source.label, source.url));
    }
    const panel = details('한랭·저풍력 시간대 검증',
        note(`${winters[0].winter}~${winters.at(-1).winter} 겨울 · 조건 충족 ${fmt(total(winters, 'hours'), '시간')} · 겨울별 동일 가중`),
        table(['지표', '한랭·저풍력', '비교 시간대', '평균 차이'], metrics.map(fuel => {
            const actual = average('actual_gw', fuel), control = average('reference_gw', fuel);
            return [stressLabels[fuel], fmt(actual, ' GW'), fmt(control, ' GW'), difference(actual - control, ' GW')];
        })),
        details('겨울별 발전 차이와 검증',
            table(['겨울', '매칭 시간', '한랭 기온 기준', '저풍력 기준', '석탄 차이', '가스 차이'], winters.map(row => [
                row.winter, fmt(row.hours, '시간'), fmt(row.cold_c, '°C'), fmt(row.low_wind_gw, ' GW'),
                difference(row.actual_gw.coal - row.reference_gw.coal, ' GW'),
                difference(row.actual_gw.gas - row.reference_gw.gas, ' GW'),
            ])),
            table(['연료', '검증 겨울', '추정 모형 MAE', '증감 0 기준 MAE', '환산 적용'], ['coal', 'gas'].map(fuel => {
                const row = validation[fuel];
                return [stressLabels[fuel], fmt(row.tested_winters, '개'), fmt(row.model_mae_gw, ' GW'),
                    fmt(row.zero_delta_mae_gw, ' GW'), Number.isFinite(row.applied_delta_gw) ? '적용' : '보류'];
            }))),
        note('한랭은 대표 3개 지점의 일평균 기온 하위 25%입니다. 50m 일평균 풍속이 중앙값 이하이고 시간별 풍력 발전이 하위 25%인 시간만 사용했습니다. 같은 달·시각·평일 여부의 평상 조건과 비교합니다.'),
        ...controls([
            ['hours', '조건 지속 시간', 1, 744, 24],
            ['lngShare', '가스 중 LNG 공급 비중 (%)', 0, 100],
        ], ({hours, lngShare}) => {
            if (!Number.isFinite(hours)) return '조건 지속 시간을 입력하세요.';
            const coal = stressFuelDelta(validation.coal.applied_delta_gw, hours, efficiency.coal);
            const gas = stressFuelDelta(validation.gas.applied_delta_gw, hours, efficiency.gas);
            const change = value => value == null ? '검증 보류' : difference(value, ' PJ');
            const lng = gas != null && Number.isFinite(lngShare)
                ? ` · LNG 환산 ${difference(gas * lngShare / 49.2, '만 톤')}` : '';
            return `${hours}시간 조건부 연료 변화 · 석탄 ${change(coal)} · 가스 ${change(gas)}${lng}`;
        }),
        note('후행 겨울 검증에서 증감 0 기준보다 오차가 5% 이상 낮았던 연료의 변화만 환산합니다. 지속 시간은 시나리오 입력값입니다.'));
    if (capacity) panel.append(note(`${capacity.year}년 보고 명목 설비 · 석탄 ${fmt(capacity.gw.coal, ' GW')} · 가스 ${fmt(capacity.gw.gas, ' GW')} · 풍력 ${fmt(capacity.gw.wind, ' GW')}`));
    for (const row of market.insufficient_winters || []) {
        const count = Number.isFinite(row.hours) ? ` · ${fmt(row.hours, '시간')} / ${fmt(row.days, '일')} 매칭` : '';
        panel.append(note(`${row.winter} 재현 표본 부족 · ${row.reason}${count}`));
    }
    if (region === 'FRA') panel.append(note('EDF 원전 정지 공시는 설비별 최신 개정 기록을 사용하며 중첩 시간은 설비별 최대 정지 용량을 적용합니다.'));
    panel.append(sources);
    return panel;
}

export function powerSupplyRange(base, limits, reductions) {
    const fuels = ['coal', 'gas'];
    if (!fuels.every(fuel => Number.isFinite(base[fuel]) && base[fuel] >= 0 &&
        Number.isFinite(limits[fuel]) && limits[fuel] >= 0 &&
        Number.isFinite(reductions[fuel]) && reductions[fuel] >= 0 && reductions[fuel] <= 100)) return null;
    const lost = Object.fromEntries(fuels.map(fuel => [fuel, base[fuel] * reductions[fuel] / 100]));
    const replacement = (fuel, other) => reductions[fuel] > 0 ? 0
        : Math.min(lost[other], Math.max(0, limits[fuel] - base[fuel]));
    const move = {coal: replacement('coal', 'gas'), gas: replacement('gas', 'coal')};
    const lower = {coal: base.coal - lost.coal, gas: base.gas - lost.gas};
    const upper = {coal: lower.coal + move.coal, gas: lower.gas + move.gas};
    const shortage = lost.coal + lost.gas;
    return {lower, upper, unfilled: [Math.max(0, shortage - move.coal - move.gas), shortage]};
}

function reportedNextMonth(dataset, region, period) {
    const market = dataset?.markets?.[region] ?? dataset?.eu_members?.[region];
    if (!market) return [];
    const previous = `${Number(period.slice(0, 4)) - 1}${period.slice(4)}`;
    const fuels = Object.values(market.fuels);
    const rows = fuels.map(fuel => {
        const row = fuel.months.find(item => item.period === period);
        const prior = fuel.actual.find(item => item.period === previous)?.value;
        return [fuel.label, fuelAmount(row?.point, fuel.unit), yearChange(prior, row?.point),
            Number.isFinite(row?.lo) && Number.isFinite(row?.hi)
                ? `${fuelAmount(row.lo, fuel.unit)}~${fuelAmount(row.hi, fuel.unit)}` : '자료 없음'];
    });
    if (!fuels.some(fuel => fuel.months.some(row => row.period === period))) return [];
    const source = note('');
    source.append(link(market.source.label, market.source.url));
    if (market.source.additional) source.append(' · ', link(market.source.additional.label, market.source.additional.url));
    return [
        el('h5', '발전·열 생산자 연료 전망', 'section-title'),
        table(['지표', '다음 달 전망', '전년 동기', '과거 오차 기반 범위'], rows),
        source,
    ];
}

function europeanCoal(dataset, region, period) {
    const market = dataset?.markets?.[region];
    if (!market || dataset.period !== period) return null;
    const kt = value => Number.isFinite(value) ? fmt(value / 10, '만 톤') : '자료 없음';
    const gradeRows = Object.entries(market.grades).map(([key, grade]) => [
        key === 'hard' ? '경탄' : '갈탄 계열',
        grade.latest ? `${kt(grade.actual_kt)} · ${grade.latest}` : '자료 없음',
        Number.isFinite(grade.point_kt) ? kt(grade.point_kt) : grade.reason,
        yearChange(grade.previous_kt, grade.point_kt),
        Number.isFinite(grade.lo_kt) && Number.isFinite(grade.hi_kt)
            ? `${kt(grade.lo_kt)}~${kt(grade.hi_kt)}` : '자료 없음',
    ]);
    const section = details(`${period} 경탄·갈탄 전망과 경탄 수입 필요량`,
        table(['연료', '최근 인도량', '다음 달 전망', '전년 동기', '과거 오차 기반 범위'], gradeRows),
        note('주사업 전력·열 생산자 인도량입니다. 갈탄 계열은 갈탄과 아역청탄을 포함합니다.'));
    const reconciliation = market.grade_reconciliation;
    if (reconciliation) {
        const method = {previous_mix: '최근 3년 동월 비중', modeled_mix: '품목별 예측 비중',
            reported_zero: '최근 12개월 공표값이 0인 품목에 0 적용'}[reconciliation.method];
        section.append(note(`전체 석탄 전망 ${kt(reconciliation.total_kt)}를 ${method} 기준으로 배분했습니다.`));
        if (reconciliation.same_month_folds) section.append(note(
            `과거 동월 ${reconciliation.same_month_folds}회 검증 · 경탄 비중 평균 오차 ${fmt(reconciliation.share_mae_pp[reconciliation.method], '%p')}`));
    }
    const balance = market.hard_coal;
    if (balance) {
        section.append(el('h5', `${balance.period} 전체 용도 경탄 수급`, 'section-title'),
            table(['지표', 'Eurostat 공표량'], [
                ['국내 생산', balance.kt.production], ['총수입', balance.kt.imports],
                ['총수출', balance.kt.exports], ['순수입', balance.kt.net_imports],
                ['월초 재고', balance.kt.opening], ['월말 재고', balance.kt.closing],
                ['재고 인출(+)', balance.kt.draw],
            ].map(([label, value]) => [label, kt(value)])));
    }
    const hard = market.grades.hard;
    if (Number.isFinite(hard.point_kt)) {
        section.append(el('h5', '발전·열 생산자 추가 수입', 'section-title'),
            ...controls([
                ['domestic', '확정 배정된 국내산 (만 톤)', 0],
                ['opening', '예상 월초 재고 (만 톤)', 0],
                ['closing', '목표 월말 재고 (만 톤)', 0],
                ['arrivals', '기한 내 사용 가능한 확정 수입 (만 톤)', 0],
            ], values => {
                if (!Object.values(values).every(Number.isFinite)) return '같은 발전·열 생산자 범위의 값을 입력하세요. 해당 없는 항목은 0을 입력하세요.';
                const gap = demand => procurementGap(demand / 10, values.opening, values.closing, values.domestic, 0, 0, values.arrivals);
                const extra = fmt(gap(hard.point_kt), '만 톤');
                const range = Number.isFinite(hard.lo_kt) && Number.isFinite(hard.hi_kt)
                    ? ` · 수요 오차 반영 ${fmt(gap(hard.lo_kt))}~${fmt(gap(hard.hi_kt), '만 톤')}` : '';
                return `추가 수입 ${extra}${range}`;
            }));
    }
    section.append(link('Eurostat 월별 고체연료 수급', dataset.sources.coal));
    return section;
}

function europeanFlows(dataset, region, daily) {
    const newest = (base, live) => {
        const baseDate = base?.period ?? base?.through ?? '';
        const liveDate = live?.period ?? live?.through ?? '';
        return live && liveDate >= baseDate ? live : base;
    };
    const markets = Object.fromEntries(Object.entries(dataset?.markets ?? {}).map(([code, row]) => {
        const live = daily?.markets?.[row.geo];
        const latest = Object.fromEntries(['pipe', 'storage', 'power', 'atc', 'atc_initial']
            .map(key => [key, newest(row[key], live?.[key])]));
        const gie = Object.fromEntries(['withdrawal', 'sendout']
            .map(key => [key, newest(row.gie?.[key], live?.gie?.[key])]));
        return [code, {...row, ...latest, gie}];
    }));
    const market = markets[region];
    if (!market) return null;
    const rows = [];
    for (const [key, name] of [['withdrawal', '지하저장 인출'], ['sendout', 'LNG 터미널 송출']]) {
        const item = market.gie[key];
        if (item) rows.push([link(name, dataset.sources[key]), item.period, fmt(item.gwh_day, ' GWh/일'),
            `${fmt(item.week_average, ' GWh/일')} · ${item.days}일`, item.quality || '자료 없음']);
    }
    const points = (region === 'EU27' ? Object.values(markets) : [market]).flatMap(row =>
        ['pipe', 'storage'].filter(kind => row[kind]).map(kind => {
            const point = row[kind];
            return [`${row.label} · ${kind === 'pipe' ? '배관' : '저장'} · ${point.label}`, point.period,
                ...['physical', 'technical', 'available'].map(key => fmt(point.gwh_day[key], ' GWh/일')),
                {Provisional: '잠정', Confirmed: '확정'}[point.flow_status] || '—'];
        }));
    const powerMarkets = (region === 'EU27' ? Object.values(markets) : [market]).filter(row => row.power);
    const content = [];
    if (rows.length) content.push(table(['가스 수급', '실적일', '실측', '최근 7일 중 관측 평균', 'GIE 품질 코드'], rows));
    if (points.length) content.push(table(['ENTSOG 유입 지점', '가스일', '실제 유량', '기술용량', '예약 가능 용량', '실측 상태'], points),
        note('각 행은 표시된 지점의 망 유입값입니다. 저장 지점에서의 망 유입은 저장고 인출에 해당합니다. 용량 지표에는 가스망 운영사의 해당 가스일 계약·보고 기준이 적용됩니다.'),
        link('ENTSOG 가스 투명성 플랫폼', dataset.sources.pipe));
    if (powerMarkets.length) {
        content.push(table(['국경 간 전력', '실적 기간', '순수입 (+) / 순수출 (−)'], powerMarkets.flatMap(row => [
            [`${row.label} 합계`, `${row.power.from}~${row.power.through}`, difference(row.power.net_twh, ' TWh')],
            ...(region === 'EU27' ? [] : row.power.neighbors.map(item =>
                [item.label, `${row.power.from}~${row.power.through}`, difference(item.net_twh, ' TWh')])),
        ])), note('전력 흐름은 실측이며, EU 화면에는 연결된 시장의 개별 실적이 표시됩니다.'),
        link('Energy-Charts 국경 간 물리 전력 흐름', dataset.sources.power));
    }
    const capacityMarkets = (region === 'EU27' ? powerMarkets : [market]).filter(row => row.atc);
    if (capacityMarkets.length) {
        const names = new Intl.DisplayNames(['ko'], {type: 'region'});
        const capacityRows = key => capacityMarkets.flatMap(row => (row[key]?.borders ?? []).map(border => [
            `${names.of(border.from)} → ${row.label}`, row[key].period, fmt(border.minimum_mw, ' MW'),
            fmt(border.average_mw, ' MW'), fmt(border.energy_gwh, ' GWh'),
            `${border.positive_slots}/${row[key].slots}`, border.stages?.join(' · ') ?? 'A',
        ]));
        const columns = ['수입 방향', '거래일', '최저', '평균', '양의 용량 환산', '0 초과 구간', '공표 차수'];
        const initial = capacityRows('atc_initial');
        content.push(details('JAO 전력 수입 가능 용량',
            el('h5', '최종 당일 송전용량', 'section-title'), table(columns, capacityRows('atc')),
            note('각 15분 구간에 가장 늦게 공표된 최종 용량을 적용합니다. 0 이하로 공표된 구간의 추가 수입 여유는 0으로 환산합니다.'),
            ...(initial.length ? [details('운영사 검증 전 초기 용량', table(columns, initial))] : []),
            link('JAO Core 당일 시장 용량 공시', dataset.sources.capacity)));
    }
    if (!content.length) return null;
    content.push(note('다음 달 시나리오에서 공급을 보완하는 물량은 해당 기간에 실제 확보한 물량으로 입력하세요.'));
    const date = daily?.as_of ?? dataset.observed_as_of;
    return details('배관 유량·저장 인출·LNG 송출·전력 수입 실측',
        ...(date ? [note(`운영 자료 수집 기준 ${date}`)] : []), ...content);
}

export function netGasLoss(gross, pipe, storage, lng) {
    return Math.max(0, gross - pipe - storage - lng) * 0.9;
}

function supplyForecast(market, region, efficiency, context, capacity, burn, europe) {
    const supply = market.next_month_supply;
    if (!supply) return null;
    const month = market.months[1];
    const fuels = ['coal', 'gas'];
    const base = Object.fromEntries(fuels.map(fuel => [fuel, month[fuel].generation_twh]));
    const [year, monthNumber] = month.period.split('-').map(Number);
    const hours = 24 * new Date(Date.UTC(year, monthNumber, 0)).getUTCDate();
    const [basisLabel, basis] = select('대체 발전 실적 범위', [
        ['recent', '최근 3년 동월'], ...(supply.extended ? [['extended', '최근 5년 동월']] : []),
    ], 'recent');
    const result = el('div');
    const boundsNote = note('');
    const range = ([from, to], unit) => Math.abs(to - from) < 1e-8 ? fmt(from, unit) : `${fmt(from)}~${fmt(to, unit)}`;
    const isEuropean = Boolean(europe?.markets?.[region]);
    const [gasBasisLabel, gasBasis] = select('가스 차질 입력 방식', [
        ['percent', '발전소 공급 감소율'], ['volume', '차질·확보 물량'],
    ], 'percent');
    let rerender;
    function renderCases({coalCut, gasCut, gross, pipe, storage, lng, powerImports}) {
        const fromVolumes = isEuropean && gasBasis.value === 'volume';
        if (fromVolumes) {
            if (![gross, pipe, storage, lng].every(Number.isFinite)) {
                result.replaceChildren();
                return '차질량과 확보한 배관·저장·LNG 물량을 입력하세요.';
            }
            const fuelPJ = base.gas * 3.6 / efficiency.gas;
            gasCut = fuelPJ > 0 ? Math.min(100, 100 * netGasLoss(gross, pipe, storage, lng) * 0.0036 / fuelPJ) : 0;
        }
        const historical = basis.value === 'extended' ? supply.extended : supply;
        const limits = Object.fromEntries(fuels.map(fuel => {
            const ceiling = historical.limits_twh[fuel];
            const nameplate = capacity?.gw?.[fuel];
            return [fuel, Number.isFinite(nameplate) ? Math.min(ceiling, nameplate * hours / 1000) : ceiling];
        }));
        boundsNote.textContent = `대체 범위는 대체 없음부터 선택한 동월 최고 실적까지입니다. 비교월 ${historical.comparison_months.join(' · ')}${capacity ? ` · ${capacity.year}년 명목 설비 한도도 적용` : ''}. 미대체 전력은 다른 전원·수입·수요 대응으로 충당할 몫입니다.`;
        if (![coalCut, gasCut].every(Number.isFinite) || (isEuropean && !Number.isFinite(powerImports))) {
            result.replaceChildren();
            return isEuropean ? '공급 차질과 추가 전력 수입을 확인하세요. 추가 수입이 없으면 0을 입력하세요.'
                : '발전소에 공급 가능한 석탄·가스의 감소율을 입력하세요.';
        }
        const cases = [
            ['기준 전망', {coal: 0, gas: 0}],
            [`가스 공급 −${fmt(gasCut, '%')}`, {coal: 0, gas: gasCut}],
            [`석탄 공급 −${fmt(coalCut, '%')}`, {coal: coalCut, gas: 0}],
        ];
        if (coalCut && gasCut) cases.push(['동시 제약', {coal: coalCut, gas: gasCut}]);
        const rows = cases.map(([name, reduction]) => {
            const scenario = powerSupplyRange(base, limits, reduction);
            const remainder = isEuropean
                ? [range(scenario.unfilled.map(value => Math.max(0, value - powerImports)), ' TWh')] : [];
            return [name, ...fuels.map(fuel => range([scenario.lower[fuel], scenario.upper[fuel]]
                .map(twh => twh * 3.6 / efficiency[fuel]), ' PJ')), range(scenario.unfilled, ' TWh'), ...remainder];
        });
        result.replaceChildren(table(['공급 조건', '석탄 투입', '가스 투입', '두 연료로 미대체',
            ...(isEuropean ? ['추가 전력 수입 반영 후 부족량'] : [])], rows));
        return fromVolumes ? `순 가스 공급 차질 ${fmt(netGasLoss(gross, pipe, storage, lng), ' GWh')} · 저위발열량 기준` : '';
    }
    const inputs = controls([
        ['gasCut', '발전소 공급 가능 가스 감소 (%)', 0, 100, 10],
        ['coalCut', '발전소 공급 가능 석탄 감소 (%)', 0, 100, 10],
        ...(isEuropean ? [
            ['gross', '발전소 몫의 가스 차질 (GWh)', 0],
            ['pipe', '확보 추가 배관 물량 (GWh)', 0, null, 0],
            ['storage', '확보 추가 저장 인출 (GWh)', 0, null, 0],
            ['lng', '확보 추가 LNG 송출 (GWh)', 0, null, 0],
            ['powerImports', '확보 추가 순수입 전력 (TWh)', 0, null, 0],
        ] : []),
    ], values => {
        rerender = () => renderCases(values);
        return rerender();
    });
    const volumeNote = note('가스 물량은 기간 전체의 고위발열량 기준으로 입력합니다. 동일 물량이 배관·저장·LNG에 중복되면 한 번만 반영하세요.');
    function updateBasis() {
        const fromVolumes = isEuropean && gasBasis.value === 'volume';
        if (isEuropean) {
            for (const field of inputs[0].children) {
                if (field.dataset.field === 'gasCut') field.hidden = fromVolumes;
                if (['gross', 'pipe', 'storage', 'lng'].includes(field.dataset.field)) field.hidden = !fromVolumes;
            }
            volumeNote.hidden = !fromVolumes;
        }
        inputs[1].textContent = rerender();
    }
    basis.addEventListener('change', updateBasis);
    gasBasis.addEventListener('change', updateBasis);
    updateBasis();
    const panel = details(`${month.period} 발전연료 전망과 공급 제약`,
        ...reportedNextMonth(burn, region, month.period),
        el('h5', '발전량 기준과 공급 제약 시나리오', 'section-title'),
        table(['연료', `${market.latest.period} ${region === 'CHN' ? 'Ember 추계' : '실적'} 비중`, '다음 달 기준 비중', '발전량 전망', '투입 열량 추정'],
            fuels.map(fuel => [mixLabels[fuel], fmt(100 * market.latest[fuel] / market.latest.total, '%'),
                fmt(100 * base[fuel] / month.generation_twh, '%'), fmt(base[fuel], ' TWh'),
                fmt(base[fuel] * 3.6 / efficiency[fuel], ' PJ')])),
        ...(supply.extended ? [basisLabel] : []),
        ...(isEuropean ? [gasBasisLabel, volumeNote] : []),
        ...inputs,
        result,
        boundsNote,
        note('감소율은 저장·배관·대체 조달을 반영하고도 발전소에 전달되지 않는 공급 몫입니다. 입력값으로 계산한 조건부 범위입니다.'));
    const coalInventory = market.coal_inventory;
    if (coalInventory) {
        const amount = fmt(coalInventory.million_tonnes / 100, '억 톤');
        const row = note(`통합급전 대상 발전소 석탄 재고 · ${coalInventory.period} 기준 · ${amount}${coalInventory.lower_bound ? ' 초과' : ''} · ${fmt(coalInventory.days, '일')} 사용 가능 · `);
        row.append(link(coalInventory.source.label, coalInventory.source.url));
        panel.append(row);
    }
    if (market.gas_peak_supply) {
        const gas = market.gas_peak_supply;
        panel.append(note(`동절기 전체 용도 천연가스 최대 공급 역량 · 하루 ${fmt(gas.bcm_day_floor * 10, '억 m³')} 초과 · ${gas.published} 발표`));
    }
    if (context?.period === month.period) {
        const signals = [];
        const storage = context.storage.levels[region];
        if (storage) {
            const inventory = el('p', null, 'stock-note');
            inventory.append(link('GIE 지하 가스저장', context.storage.url),
                ` · ${fmt(storage.fill_pct, '%')} / ${fmt(storage.twh, ' TWh')} · ${context.storage.published} 공개 화면`);
            signals.push(inventory);
        }
        const sendout = context.lng_sendout?.gwh_day[region];
        if (Number.isFinite(sendout)) {
            const node = note('');
            node.append(link('GIE LNG 터미널 송출', context.lng_sendout.url),
                ` · ${fmt(sendout, ' GWh/일')} · ${context.lng_sendout.published} 공개 화면`);
            signals.push(node);
        }
        for (const factor of context.factors.filter(item => !item.regions || item.regions.includes(region))) {
            const item = el('p', null, 'stock-note');
            item.append(link(factor.title, factor.url), ` · ${factor.text}`);
            signals.push(item);
        }
        panel.append(details('공급망 확인 사항', note(`${context.checked_at} 확인`), ...signals));
    }
    panel.open = true;
    return panel;
}

const burnMethods = {
    seasonal: '최근 3년 동월', last_year: '전년 동월', short_last_year: '전년 동월 참고치', recent_regime: '설비 변경 이후 실적 기준', recent_change: '최근 12개월 소비 변화', air: '계절 기온예보 반영',
};

function yearChange(previous, forecast) {
    if (!Number.isFinite(previous) || previous <= 0 || !Number.isFinite(forecast)) return '—';
    return `${signed.format(100 * (forecast / previous - 1))}%`;
}

function fuelAmount(value, unit) {
    return unit === 'tonne' ? fmt(value == null ? null : value / 10000, '만 톤')
        : fmt(value, unit === 'million_m3' ? '백만 m³' : ' PJ');
}

function fuelBurnPanel(dataset, region) {
    const market = dataset?.markets?.[region] ?? dataset?.eu_members?.[region];
    if (!market) return null;
    const ordered = Object.values(market.fuels);
    const display = fuelAmount;
    const pointAt = (fuel, period) => fuel.months.find(row => row.period === period)?.point;
    const sumPoints = (fuel, periods) => total(periods.map(period => ({point: pointAt(fuel, period)})), 'point');
    const monthly = dataset.periods.map(period => [period, ...ordered.map(fuel =>
        display(pointAt(fuel, period), fuel.unit))]);
    const summary = ordered.map(fuel => display(sumPoints(fuel, dataset.periods), fuel.unit));
    monthly.push(['3개월 합계', ...summary]);
    const validation = ordered.flatMap(fuel => fuel.months.map(row => [
        fuel.label, row.period, burnMethods[row.method], `${row.validation_months}개월`,
        display(row.mae, fuel.unit),
        row.lo == null || row.hi == null ? '자료 없음' : `${display(row.lo, fuel.unit)}~${display(row.hi, fuel.unit)}`,
    ]));
    const detailsRows = ordered.flatMap(fuel => fuel.months.filter(row => row.weather_validation).map(row => {
        const test = row.weather_validation;
        return [fuel.label, row.period, `${test.months}개월`, display(test.reference_mae, fuel.unit),
            display(test.candidate_mae, fuel.unit), row.method === 'air' ? '채택' : '기존 모형 유지'];
    }));
    const source = el('p', null, 'stock-note');
    source.append(link(market.source.label, market.source.url));
    for (const entry of [market.source.mirror, market.source.additional]) {
        if (entry) source.append(' · ', link(entry.label, entry.url));
    }
    if (market.source.released_at) source.append(` · 원자료 최신 공표 ${market.source.released_at}`);

    const node = el('section', null, 'stock-item');
    const start = ordered[0].actual_from;
    const through = ordered[0].actual_through;
    const coverage = start && ordered.every(fuel => fuel.actual_from === start && fuel.actual_through === through)
        ? `${start}~${through} · ${ordered[0].observations}개월`
        : ordered.map(fuel => `${fuel.label} ${fuel.actual_from ? `${fuel.actual_from}~${fuel.actual_through}` : '자료 없음'}`).join(' · ');
    node.append(el('h5', '발전연료 소비 실측 기반 전망', 'section-title'),
        note(`${market.scope} · 실적 ${coverage}`),
        table(['기간', ...ordered.map(fuel => fuel.label)], monthly));
    for (const fuel of ordered.filter(item => item.outlook_note)) node.append(note(`${fuel.label} · ${fuel.outlook_note}`));
    const tested = ordered.filter(fuel => fuel.winter_validation);
    if (tested.length || dataset.eu_members?.[region]) {
        const periods = [...dataset.periods.map(period => [period, [period]]), ['3개월 합계', dataset.periods]];
        const yoyRows = periods.map(([label, range]) => [label, ...ordered.map(fuel => {
            const previous = range.map(period => {
                const year = Number(period.slice(0, 4)) - 1;
                return {value: fuel.actual.find(row => row.period === `${year}${period.slice(4)}`)?.value};
            });
            const forecast = sumPoints(fuel, range);
            const actual = total(previous, 'value');
            return `${display(actual, fuel.unit)} → ${display(forecast, fuel.unit)} (${yearChange(actual, forecast)})`;
        })]);
        const replayRows = tested.flatMap(fuel => {
            const validation = fuel.winter_validation;
            return [['겨울 합계', 'winter'], ['1월', 'january']].map(([label, key]) => [
                fuel.label, label, `${validation.winters}개 겨울`, fmt(validation[key].model_wape, '%'),
                fmt(validation[key].last_year_wape, '%'),
            ]);
        });
        const adopted = tested.filter(fuel => fuel.winter_baseline_adopted).map(fuel => fuel.label);
        node.append(details('전년 동기 실적 → 전망', table(['기간', ...ordered.map(fuel => fuel.label)], yoyRows)));
        if (tested.length) node.append(details('겨울 합계·1월 재현 검증',
                table(['연료', '기간', '표본', '기존 모형 WAPE', '전년 동월 WAPE'], replayRows),
                note('최신 개정 실적과 3개월 공시 지연 가정으로 과거 12월 전망을 재현했습니다. 오차율이 낮을수록 좋습니다.'),
                ...(adopted.length ? [note(`${adopted.join(' · ')} 전망에는 두 기간의 오차가 더 낮았던 전년 동월 기준을 적용했습니다.`)] : [])));
    }
    node.append(details('최근 소비 실적',
            table(['월', ...ordered.map(fuel => fuel.label)], [...new Set(ordered.flatMap(fuel =>
                fuel.actual.map(row => row.period)))].sort().reverse().map(period => [period, ...ordered.map(fuel =>
                display(fuel.actual.find(item => item.period === period)?.value, fuel.unit))]))));
    if (validation.length) node.append(details('소비량 모형 재현 검증',
            table(['연료', '대상월', '채택 모형', '표본', '월평균 절대오차', '과거 오차 기반 범위'], validation)));
    if (detailsRows.length) {
        const weather = ordered.flatMap(fuel => fuel.months).find(row => row.weather_issue);
        node.append(details('기온예보 보정 평가',
            note(weather ? `사용 가능한 계절예보 발행일 ${weather.weather_issue}` : '과거 계절예보 비교'),
            table(['연료', '대상월', '공통 표본', '기준 MAE', '기온 추가 MAE', '적용'], detailsRows),
            link(dataset.weather_source.label, dataset.weather_source.url)));
    }
    if (ordered.some(fuel => fuel.months.some(row => row.method === 'short_last_year'))) {
        node.append(note('월별 이력이 짧아 전년 동월을 사용한 참고 전망입니다. 모형 검증 오차와 범위는 자료가 더 쌓이면 산출합니다.'));
    }
    if (market.operations && market.regime?.coal) {
        node.append(note(`갈탄은 ${market.regime.coal} 이후 평균 일일 소비량을 적용했습니다. 변경 이후 검증 표본이 짧아 전망 범위는 표시하지 않습니다.`),
            link(market.operations.label, market.operations.url));
    }
    if (market.national_lng) {
        const imported = market.national_lng;
        const importRows = imported.months.map(row => [row.period, display(row.point, 'PJ')]);
        importRows.push(['3개월 합계', display(total(imported.months, 'point'), 'PJ')]);
        node.append(details('태국 전체 LNG 수입 전망',
            note(`전국 모든 용도 · 실적 ${imported.actual_through}까지 · 저위발열량 환산`),
            table(['기간', 'LNG 수입'], importRows), link(imported.source.label, imported.source.url)));
    }
    node.append(source);
    return node;
}

export function mountThermalPower(panel, payload, burn = null, dispatch = null, europe = null) {
    const monthly = Object.entries(payload.markets);
    const annual = Object.entries(payload.annual_markets || {});
    const euMembers = {...burn?.eu_members, ...payload.eu_members};
    const euMemberCodes = Object.keys(euMembers);
    let liveSupply;
    let updateFlows;
    let euScope = 'total';
    let member = euMemberCodes[0];
    const [label, country] = select('발전 시장',
        [...monthly.map(([id, row]) => [id, row.label]), ...annual.map(([id, row]) => [id, row.label + ' · 연간'])], 'KOR');
    const comparison = el('div'), content = el('div');
    const eu = el('div');
    const makePicker = (legend, options, choose) => {
        const group = el('div');
        group.setAttribute('role', 'group');
        group.setAttribute('aria-label', legend);
        group.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px;margin:8px 0';
        for (const [key, name] of options) {
            const button = el('button', name);
            button.type = 'button';
            button.value = key;
            button.addEventListener('click', () => { choose(key); update(); });
            group.append(button);
        }
        return group;
    };
    const scopePicker = makePicker('EU 조회 범위', [['total', 'EU 전체'], ['members', '국가별']], key => { euScope = key; });
    const memberPicker = makePicker('EU 회원국', euMemberCodes.map(code => [code, euMembers[code].label]),
        key => { member = key; });
    eu.append(scopePicker, memberPicker);
    const comparisonRows = monthly.map(([id, row]) => {
        const button = el('button', row.label);
        button.type = 'button';
        button.addEventListener('click', () => {
            country.value = id;
            if (id === 'EU27') euScope = 'total';
            update();
        });
        return [button, row.latest.period,
            ...['coal', 'gas'].map(fuel => fmt(row.months.reduce((sum, item) => sum + item[fuel].input_pj, 0), ' PJ'))];
    });
    const aggregate = ['coal', 'gas'].map(fuel =>
        fmt(monthly.reduce((sum, [, market]) => sum + market.months.reduce((subtotal, row) => subtotal + row[fuel].input_pj, 0), 0), ' PJ'));
    comparisonRows.push([`월별 ${monthly.length}개 시장 합계`, '—', ...aggregate]);
    comparison.append(details('시장별 3개월 전망 비교',
        table(['시장', '최근 발전 실적', '석탄 투입', '가스 투입'], comparisonRows)));
    if (annual.length) {
        comparison.append(details('연간으로 제공하는 시장',
            table(['시장', '월별 자료 상태', '연간 전망'], annual.map(([, row]) => [row.label, row.monthly_gap, row.year]))));
    }
    const source = el('p', null, 'stock-note');
    source.append(link(payload.source.label, payload.source.url), ' · ', link(payload.annual_source.label, payload.annual_source.url));
    panel.replaceChildren(el('h3', '발전용 석탄·가스 수요 전망', 'section-title'),
        note(`자료 기준 ${payload.as_of} · 월별 ${monthly.length}개 시장 · 연간 ${annual.length}개 시장 · 기본 열효율 석탄 ${payload.efficiency.coal * 100}%, 가스 ${payload.efficiency.gas * 100}%`),
        label, eu, content, comparison, source);
    function update() {
        const showEU = country.value === 'EU27' && euMemberCodes.length > 0;
        const showMembers = showEU && euScope === 'members';
        eu.hidden = !showEU;
        memberPicker.hidden = !showMembers;
        memberPicker.style.display = showMembers ? 'flex' : 'none';
        for (const [group, active] of [[scopePicker, euScope], [memberPicker, member]]) {
            for (const button of group.children) {
                const pressed = button.value === active;
                button.setAttribute('aria-pressed', String(pressed));
                button.style.borderColor = pressed ? 'var(--accent, #207191)' : '';
                button.style.fontWeight = pressed ? '700' : '';
            }
        }
        const marketCode = showMembers ? member : country.value;
        const market = showMembers ? payload.eu_members?.[member] : payload.markets[marketCode];
        const reported = fuelBurnPanel(burn, marketCode);
        const nextPeriod = payload.markets.EU27?.months[1]?.period;
        const coalProcurement = europeanCoal(europe, marketCode, nextPeriod);
        const hasFlows = Boolean(europe?.markets?.[marketCode]);
        const flows = el('div');
        updateFlows = () => {
            const previous = flows.firstElementChild;
            const next = hasFlows ? europeanFlows(europe, marketCode, liveSupply) : null;
            if (next && previous?.open) next.open = true;
            flows.replaceChildren(...(next ? [next] : []));
        };
        if (hasFlows) updateFlows();
        if (showMembers && !market?.months) {
            const coverage = market?.latest_total ? ` · 총발전 실적 ${market.latest_total}까지` : '';
            content.replaceChildren(el('h4', `${euMembers[member].label} · 월별 연료 전망`, 'section-title'),
                ...(coalProcurement ? [coalProcurement] : []), ...(hasFlows ? [flows] : []),
                ...(reported ? [reported] : []), note(`월별 석탄·가스 발전량 전망 · ${market?.reason || '자료 부족'}${coverage}`));
            return;
        }
        if (!market) {
            const row = payload.annual_markets[country.value];
            content.replaceChildren(el('h4', `${row.label} · ${row.year}년 발전 전망`, 'section-title'),
                note(`최근 연간 실적 ${row.latest.period}년 · ${row.monthly_gap} · 재현 평가 ${row.backtest_years}년`),
                fuelTable([{...row, period: row.year}]),
                note(`발전량 재현 MAE · 석탄 ${fmt(row.coal.mae_twh, ' TWh')} · 가스 ${fmt(row.gas.mae_twh, ' TWh')}`),
                fuelSwitch([row], payload.efficiency));
            return;
        }
        const evaluation = market.months.map(row => [
            row.period, powerMethods[row.method], `${row.backtest_months}개월`,
            [row.coal, row.gas].map(fuel => fmt(fuel?.mae_twh, ' TWh')).join(' / '),
            ...[row.coal, row.gas].map(fuel => Number.isFinite(fuel?.low_twh)
                ? `${fmt(fuel.low_twh)}~${fmt(fuel.high_twh)} TWh` : '자료 없음'),
        ]);
        const annualReference = burn?.annual_references?.[marketCode];
        const sourceComparison = generationReference(market.generation_reference, market.months[1]);
        const reference = annualReference && details('중국 발전소 연간 연료 투입 실적',
            table(['연도', '연료', 'UN 전환 투입', 'Ember 발전량 환산', '차이'], annualReference.years.flatMap(row => {
                const estimated = market.annual_input_checks_pj?.[row.year];
                return [['1차 석탄·이탄', row.primary_coal_pj, estimated?.coal], ['천연가스', row.natural_gas_pj, estimated?.gas]]
                    .map(([fuel, actual, estimate]) => [row.year, fuel, fmt(actual, ' PJ'),
                        fmt(estimate, ' PJ'), difference(estimate - actual, ' PJ')]);
            })),
            note('UN 발전소 전환 투입과 Ember 발전량에 고정 효율을 적용한 연간 환산을 비교합니다. 집계 범위와 실제 효율 차이가 포함됩니다.'),
            link(annualReference.source.label, annualReference.source.url));
        const priorPower = market.months.some(row =>
            ['coal', 'gas'].some(fuel => Number.isFinite(row[fuel]?.previous_year_twh)));
        const yoyPower = priorPower && details('전년 동기 발전량과 비교',
            table(['기간', '석탄 발전량', '가스 발전량'], [
                ...market.months.map(row => [row.period, [row]]), ['3개월 합계', market.months],
            ].map(([period, rows]) => [period, ...['coal', 'gas'].map(fuel => {
                const series = rows.map(row => row[fuel] || {});
                const actual = total(series, 'previous_year_twh');
                const forecast = total(series, 'generation_twh');
                return `${fmt(actual, ' TWh')} → ${fmt(forecast, ' TWh')} (${yearChange(actual, forecast)})`;
            })])));
        const partialPower = market.forecast_fuels?.length === 1;
        const missingFuel = market.forecast_fuels?.includes('gas') ? '석탄' : '가스';
        const dispatchStress = dispatchPanel(dispatch, marketCode, payload.efficiency);
        const winterWeather = monthlyWeatherPanel(dispatch?.markets?.[marketCode], market.months[1],
            payload.efficiency, dispatch?.sources?.forecast);
        const supply = supplyForecast(market, marketCode, payload.efficiency, payload.supply_context,
            dispatch?.markets?.[marketCode]?.installed_capacity, burn, europe);
        content.replaceChildren(el('h4', `${market.label} · 월별 발전 전망`, 'section-title'),
            ...(coalProcurement ? [coalProcurement] : []),
            ...(supply ? [supply] : []),
            ...(hasFlows ? [flows] : []),
            ...(winterWeather ? [winterWeather] : []),
            ...(sourceComparison ? [sourceComparison] : []),
            ...(reported ? [reported] : []), ...(reference ? [reference] : []),
            note(`전국 발전량 모형 · ${marketCode === 'CHN' ? 'Ember 월별 추계' : '공통 월 실적'} ${market.history_from}~${market.latest.period} · ${market.history_months}개월 · 모형 입력은 ${market.train_through}까지`),
            ...(partialPower ? [note(`${missingFuel} 발전량은 월별 실적이 부족해 전망을 표시하지 않습니다.`)] : []),
            fuelTable(market.months),
            ...(yoyPower ? [yoyPower] : []),
            ...(market.transition ? [transitionPanel(market.transition, payload.efficiency)] : []),
            ...(dispatchStress ? [dispatchStress] : []),
            note(partialPower ? '가스 투입은 모든 공급원의 발전용 천연가스입니다.'
                : '가스 투입은 모든 공급원의 발전용 천연가스입니다. LNG 환산은 아래에 실제 LNG 공급 비중을 입력해 계산합니다.'),
            details('순차 재현 검증과 발전량 범위',
                table(['기간', '채택 모형', '검증 표본', '석탄 / 가스 MAE', '석탄 범위', '가스 범위'], evaluation),
                note('발전량 범위는 과거 같은 예측기간의 오차 10~90분위입니다. 연료 투입량은 발전량에 효율 가정을 적용한 추정값입니다.')),
            ...(!partialPower ? [fuelSwitch(market.months, payload.efficiency)] : []));
    }
    country.addEventListener('change', update);
    update();
    return storage => {
        if (storage?.schema_version !== 'gas_storage_v1' || !storage.europe_supply?.markets) return;
        liveSupply = storage.europe_supply;
        updateFlows?.();
    };
}
