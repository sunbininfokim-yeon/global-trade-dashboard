const path = '/public/data/energy_demand_outlook_v1.json';
const weeklyPath = '/public/data/energy_demand_weekly_v1.json';
const globalPath = '/public/data/energy_demand_global_v1.json';
const heatPath = '/public/data/energy_heat_outlook_v1.json';
const balancePath = '/public/data/energy_balance_outlook_v1.json';
const powerPath = '/public/data/thermal_power_outlook_v1.json';
const fuelBurnPath = '/public/data/power_fuel_burn_v1.json';
const dispatchPath = '/public/data/dispatch_stress_v1.json';
const europeSupplyPath = '/public/data/europe_supply_v1.json';
const numbers = new Intl.NumberFormat('ko-KR', {maximumFractionDigits: 1});
const signed = new Intl.NumberFormat('ko-KR', {maximumFractionDigits: 1, signDisplay: 'exceptZero'});
const ton = (value) => `${numbers.format(value / 10000)}만 톤`;
const delta = (value) => `${signed.format(value / 10000)}만 톤`;
const temp = (value) => Number.isFinite(value) ? `${signed.format(value)}°C` : '자료 없음';
const labels = {
    last_year: '전년 동월 기준',
    seasonal_mean: '최근 동월 평균 기준',
    air: '계절 기온예보 반영',
    air_sst: '계절 기온·해수면온도 예보 반영',
};

function el(tag, value, className) {
    const node = document.createElement(tag);
    if (value != null) node.textContent = value;
    if (className) node.className = className;
    return node;
}

function source(url, name) {
    const link = el('a', name);
    const target = new URL(url);
    if (target.protocol === 'https:') link.href = target.href;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    return link;
}

function monthControl(periods, active) {
    const label = el('label', '전망 대상 월 ');
    const select = document.createElement('select');
    for (const period of periods) {
        const option = el('option', period);
        option.value = period;
        select.append(option);
    }
    select.value = active;
    label.append(select);
    return {label, select};
}

function trend(series, showForecast, format = ton) {
    const points = [...series.actuals.map(p => ({...p, type: 0})),
        ...(showForecast ? series.estimates.map(p => ({...p, type: 1})) : []),
        ...(showForecast ? series.forecast.map(p => ({...p, tonnes: p.p50_t, type: 2})) : [])];
    const canvas = el('canvas');
    canvas.style.cssText = 'display:block;width:100%;height:88px';
    canvas.setAttribute('aria-hidden', 'true');
    const months = el('div', null, 'stock-note');
    months.style.cssText = 'display:flex;justify-content:space-between';
    months.append(el('span', points[0].period), el('span', points.at(-1).period));
    const detail = el('details');
    detail.append(el('summary', '월별 물량 보기'));
    const table = el('table');
    const header = table.createTHead().insertRow();
    for (const label of ['월', '구분', '물량']) header.append(el('th', label));
    const body = table.createTBody();
    for (const point of points) {
        const row = body.insertRow();
        for (const label of [point.period, ['실적', '실적 발표 전 추정', '전망'][point.type], format(point.tonnes)]) {
            row.insertCell().textContent = label;
        }
    }
    detail.append(table);
    function draw() {
        const w = canvas.clientWidth;
        if (!w || !canvas.isConnected) return;
        const scale = Math.min(globalThis.devicePixelRatio || 1, 2);
        canvas.width = w * scale;
        canvas.height = 88 * scale;
        const ctx = canvas.getContext('2d');
        ctx.scale(scale, scale);
        const values = points.flatMap(p => [p.tonnes, p.p10_t, p.p90_t].filter(Number.isFinite));
        const min = Math.min(...values);
        const span = Math.max(...values) - min || 1;
        const toY = (value) => 80 - ((value - min) / span) * 72;
        const monthIndex = (period) => Number(period.slice(0, 4)) * 12 + Number(period.slice(5));
        const start = monthIndex(points[0].period);
        const end = monthIndex(points.at(-1).period);
        const toX = (index) => 3 + (w - 6) * (monthIndex(points[index].period) - start) / Math.max(1, end - start);
        const band = points.map((point, index) => ({...point, index}))
            .filter(p => p.type === 2 && Number.isFinite(p.p10_t) && Number.isFinite(p.p90_t));
        if (band.length > 1) {
            ctx.beginPath();
            for (const p of band) ctx.lineTo(toX(p.index), toY(p.p90_t));
            for (const p of [...band].reverse()) ctx.lineTo(toX(p.index), toY(p.p10_t));
            ctx.fillStyle = 'rgba(56, 189, 248, 0.20)';
            ctx.fill();
        }
        for (let i = 1; i < points.length; i += 1) {
            if (monthIndex(points[i].period) - monthIndex(points[i - 1].period) > 1) continue;
            ctx.beginPath();
            ctx.strokeStyle = ['#a3b6cc', '#a3b6cc', '#38bdf8'][points[i].type];
            ctx.lineWidth = 2;
            ctx.setLineDash(points[i].type === 1 ? [3, 4] : []);
            ctx.moveTo(toX(i - 1), toY(points[i - 1].tonnes));
            ctx.lineTo(toX(i), toY(points[i].tonnes));
            ctx.stroke();
        }
    }
    return {nodes: [canvas, months, detail], draw};
}

function seriesCard(series, period, fresh) {
    const card = el('article', null, 'stock-item');
    card.style.cssText = 'min-width:0;padding:9px 0';
    card.append(el('h4', series.label, 'section-title'));
    const forecast = fresh && series.forecast.find(row => row.period === period);
    const scope = el('p', `${series.scope} · 실적 ${series.actual_through}까지 · `, 'stock-note');
    scope.append(source(series.actuals_source.url, '공식 실적'));
    if (forecast) {
        card.append(el('strong', ton(forecast.p50_t)));
        if (forecast.p10_t != null) {
            card.append(el('p', `예측구간 (목표 80%) ${ton(forecast.p10_t)} ~ ${ton(forecast.p90_t)}`, 'stock-note'));
        }
        const adjusted = forecast.weather_delta_t != null;
        const diff = adjusted && forecast.normal_t > 0
            ? ` · 평년 기상 시나리오 대비 ${delta(forecast.weather_delta_t)} (${signed.format(forecast.weather_delta_t / forecast.normal_t * 100)}%)` : '';
        card.append(el('p', (labels[forecast.method] || forecast.method) + diff, 'stock-note'));
        if (!adjusted) card.append(el('p', '기상 보정 물량 산출 기준 미충족', 'stock-note'));
        const metrics = forecast.validation;
        if (metrics) {
            const coverage = metrics.coverage != null
                ? ` · 80% 구간 적중률 ${numbers.format(100 * metrics.coverage)}% (${metrics.interval_n}개월)` : '';
            card.append(el('p', `과거 검증 ${metrics.n}개월 · 평균절대오차 ${ton(metrics.mae_t)} · 편향 ${delta(metrics.bias_t)}${coverage}`, 'stock-note'));
        }
    } else {
        card.append(el('p', '이 달에 표시할 전망이 없습니다.', 'stock-note'));
    }
    card.append(scope);
    const graph = trend(series, fresh);
    card.append(...graph.nodes);
    return {card, draw: graph.draw};
}

function weeklyCard(data, today) {
    if (data?.schema_version !== 'energy_demand_weekly_v1' || today < data.run_at.slice(0, 10)) return null;
    if (today > data.valid_through) {
        return el('p', `단기 기상예보 갱신 대기 · 최종 발행일 ${data.run_at.slice(0, 10)}`, 'stock-note');
    }
    const block = el('div', null, 'stock-item');
    block.append(el('h4', '향후 2주 냉난방 신호', 'section-title'));
    for (const week of data.weeks) {
        block.append(el('div', `${week.from.slice(5)} ~ ${week.through.slice(5)} · 기온 ${numbers.format(week.mean_c)}°C · 난방도일 ${numbers.format(week.hdd)} · 냉방도일 ${numbers.format(week.cdd)}`, 'stock-note'));
    }
    const note = el('p', `${data.run_at.slice(0, 10)} 예보 · 난방 18°C, 냉방 24°C 기준 · `, 'stock-note');
    note.append(source(data.source, 'NOAA GEFS'));
    block.append(note);
    return block;
}

const koreanDay = () => new Intl.DateTimeFormat('sv-SE', {timeZone: 'Asia/Seoul'}).format(new Date());

function dataTable(headers, rows) {
    const wrap = el('div');
    wrap.style.overflowX = 'auto';
    const table = el('table');
    const heading = table.createTHead().insertRow();
    for (const title of headers) heading.append(el('th', title));
    const body = table.createTBody();
    for (const entries of rows) {
        const line = body.insertRow();
        for (const value of entries) line.insertCell().textContent = value;
    }
    wrap.append(table);
    return wrap;
}

export function mountHeat(panel, data, today) {
    const display = (value, unit) => Number.isFinite(value) ? `${numbers.format(value)}${unit.startsWith('만') ? '' : ' '}${unit}` : '예보 없음';
    const total = (rows, key) => rows.every(row => Number.isFinite(row.values[key]))
        ? rows.reduce((sum, row) => sum + row.values[key], 0) : null;
    // Coal is reported in 천 톤; show it in 만 톤 like every other tonnage on this panel.
    const unitOf = (series) => series.unit === '천 톤' ? '만 톤' : series.unit;
    const scaleOf = (series) => series.unit === '천 톤' ? 0.1 : 1;
    const heading = el('h3', '겨울 난방·공정열 수요 시나리오 · 한국', 'section-title');
    const time = el('p', `${data.periods[0]} ~ ${data.periods.at(-1)} 겨울`, 'stock-note');
    const fresh = data.as_of <= today && today <= data.valid_until;
    panel.replaceChildren(heading, time);
    if (fresh) {
        const winter = (series, key) => {
            const value = total(series.scenarios, key);
            return value == null ? null : value * scaleOf(series);
        };
        const gas = data.series.find(row => row.id === 'gas_heat');
        const coal = data.series.find(row => row.id === 'coal');
        const cards = [];
        if (gas) {
            const forecast = winter(gas, 'forecast');
            const normal = winter(gas, 'normal');
            const change = forecast != null && normal ? (forecast / normal - 1) * 100 : null;
            cards.push({label: '난방용 도시가스 · 계절예보', value: display(forecast, unitOf(gas)),
                sub: change == null ? null : `평년 대비 ${signed.format(change)}%`});
            cards.push({label: '난방용 도시가스 · 한랭 −2°C', value: display(winter(gas, 'cold'), unitOf(gas)),
                sub: `온난 +2°C면 ${display(winter(gas, 'warm'), unitOf(gas))}`});
        }
        if (coal) {
            const basis = coal.scenarios[0]?.method === 'last_year' ? '전년 동월 기준' : '날씨 반영';
            cards.push({label: '시멘트 등 공정열 유연탄', value: display(winter(coal, 'forecast'), unitOf(coal)), sub: basis});
        }
        panel.append(summaryCards(cards));
        // The ENSO signal is only trustworthy inside the range the model has seen.
        const history = data.series.flatMap(row => row.history.map(point => point.nino34)).filter(Number.isFinite);
        const [low, high] = [Math.min(...history), Math.max(...history)];
        const usesEnso = data.series.some(row => row.scenarios.some(s => s.method === 'weather_enso'));
        let outside = false;
        const weatherRows = data.periods.map(period => {
            const signal = data.signals[period];
            const nino = signal?.nino34_c;
            const beyond = Number.isFinite(nino) && (nino < low || nino > high);
            outside ||= beyond;
            return [period, temp(signal?.air_c), temp(nino) + (beyond ? ' *' : ''), signal?.released_at || '자료 없음'];
        });
        const weather = el('details', null, 'eo-details');
        weather.append(el('summary', `계절예보 입력 · NOAA ${data.signals[data.periods[0]]?.released_at || ''} 발행`),
            dataTable(['대상 월', '기온 평년 대비', 'Niño 3.4', 'NOAA 발행일'], weatherRows));
        if (outside) {
            weather.append(el('p', `* 과거 학습 범위(${temp(low)} ~ ${temp(high)}) 밖의 수온 예보입니다. `
                + (usesEnso ? '이 값으로 외삽한 결과라 해석에 주의하세요.' : '이번 전망 계산에는 쓰이지 않았습니다.'), 'stock-note'));
        }
        panel.append(weather);
    } else {
        panel.append(el('p', '최근 겨울 시나리오 갱신 대기', 'stock-note'));
    }
    for (const series of data.series) {
        const show = (value) => display(Number.isFinite(value) ? value * scaleOf(series) : value, unitOf(series));
        const card = el('article', null, 'stock-item');
        const dataset = series.dataset;
        const inputRange = dataset ? `${dataset.from} ~ ${dataset.through} · ${dataset.months}개월` : `입력 실적 ${series.actual_through}까지`;
        const scope = el('p', `${series.scope} · ${inputRange} · `, 'stock-note');
        scope.append(source(series.source.url, '에너지통계월보'));
        if (series.id === 'gas_heat') scope.append(' · ', source(data.cooking_source, '산업부 취사·난방 통계'));
        card.append(el('h4', series.label, 'section-title'), scope);
        if (fresh) {
            const rows = series.scenarios;
            const keys = ['forecast', 'normal', 'cold', 'warm'];
            const conditions = ['대상 월', '계절예보 조건', '평년', '한랭 −2°C', '온난 +2°C'];
            const summary = keys.map(key => total(rows, key));
            const monthly = rows.map(row => [row.period, ...keys.map(key => show(row.values[key]))]);
            card.append(dataTable(conditions, [...monthly, ['겨울 합계', ...summary.map(value => show(value))]]));
            const check = rows[0];
            if (check.method === 'baseline' || check.method === 'last_year') {
                const baseline = check.method === 'last_year' ? '전년 동월' : '최근 4년 동월 평균';
                card.append(el('p', `기상 모델이 과거 오차 개선 기준을 충족하지 못해 ${baseline} 기준값을 적용했습니다.`, 'stock-note'));
            } else {
                const result = check.with_observed_weather;
                const archived = check.with_archived_forecast;
                const score = `실제 기온으로 검증 ${result.months}개월 · 월평균 절대오차 ${show(result.reference_mae)} → ${show(result.mae)}`;
                const operational = archived ? ` · 당시 NOAA 예보 적용 ${archived.months}개월 오차 ${show(archived.mae)} (계절 기준 ${show(archived.reference_mae)})` : '';
                card.append(el('p', score + operational, 'stock-note'));
                if (check.method === 'weather') {
                    card.append(el('p', '기온의 영향으로 계산했습니다. Niño 3.4의 추가 효과는 과거 비교에서 채택 기준을 충족하지 못했습니다.', 'stock-note'));
                }
            }
            if (rows.every(row => Number.isFinite(row.trend_sensitivity))) {
                const trendTotal = rows.reduce((sum, row) => sum + row.trend_sensitivity, 0);
                const trend = el('details');
                const comparison = check.trend_validation;
                trend.append(el('summary', `최근 사용량의 선형 추세를 더하면 겨울 ${show(trendTotal)}`));
                trend.append(dataTable(['대상 월', '추세 적용 수요'], rows.map(row => [row.period, show(row.trend_sensitivity)])));
                if (comparison) {
                    trend.append(el('p', `과거 예보 검증 ${comparison.from} ~ ${comparison.through} 중 ${comparison.months}개월 · 월평균 절대오차 ${show(comparison.reference_mae)} → ${show(comparison.mae)}`, 'stock-note'));
                    if (comparison.blocks?.length > 1) {
                        const blockRows = comparison.blocks.map(block => [`${block.from} ~ ${block.through}`, show(block.reference_mae), show(block.mae)]);
                        trend.append(dataTable(['검증 구간', '기본 오차', '추세 적용 오차'], blockRows));
                    }
                }
                card.append(trend);
            }
            if (series.id === 'coal') {
                const operations = el('details');
                operations.append(el('summary', '조업량이 바뀌면 필요한 연료탄'));
                const input = el('input');
                input.type = 'range';
                input.min = -20;
                input.max = 20;
                input.value = 0;
                const label = el('label', '기준 대비 조업량 변화 ');
                label.append(input);
                const output = el('output');
                function updateOperations() {
                    const change = Number(input.value);
                    output.textContent = ` ${signed.format(change)}% · 겨울 ${show(summary[1] * (1 + change / 100))}`;
                }
                input.addEventListener('input', updateOperations);
                updateOperations();
                operations.append(label, output, el('p', '단위 생산량당 연료탄 투입량을 일정하게 둔 가정입니다.', 'stock-note'));
                card.append(operations);
            }
        }
        const history = el('details');
        history.append(el('summary', '과거 같은 달의 날씨·수요 보기'));
        history.append(dataTable(['월', '기온 편차', 'Niño 3.4', series.id === 'gas_heat' ? '난방 수요 추정' : '공정열 연료탄 사용량'],
            [...series.history].reverse().map(row => [row.period, temp(row.air_c), temp(row.nino34), show(row.value)])));
        card.append(history);
        panel.append(card);
    }
    const links = el('p', '과거 기온은 1991~2020년 평년 기준입니다. 평년·한랭·온난은 같은 조업 조건과 중립 수온을 가정합니다. · ', 'stock-note');
    links.append(source(data.observed_weather, 'NASA 재분석 기온'), ' · ', source(data.enso_source, 'NOAA 관측 수온'));
    panel.append(links);
}

export function mountMarkets(panel, data, today, defaultMetric) {
    const control = (title, entries) => {
        const wrapper = el('label', title + ' ');
        const field = el('select');
        for (const [value, name] of entries) {
            const option = el('option', name);
            option.value = value;
            field.append(option);
        }
        wrapper.append(field);
        return {wrapper, field};
    };
    const heading = el('h3', '글로벌 에너지 수요 전망 · 주요국 합계', 'section-title');
    const metric = control('지표', Object.entries(data.metrics).map(([id, row]) => [id, row.label]));
    metric.field.value = defaultMetric in data.metrics ? defaultMetric : Object.keys(data.metrics)[0];
    const period = monthControl(data.periods, data.periods[0]);
    const filters = el('div');
    filters.style.cssText = 'display:flex;flex-wrap:wrap;align-items:center;gap:12px';
    const marketControl = el('span');
    filters.append(metric.wrapper, period.label, marketControl);
    const content = el('div');
    panel.replaceChildren(heading, filters, content);
    let draw = () => {};
    new ResizeObserver(() => draw()).observe(content);

    function update() {
        const group = data.metrics[metric.field.value];
        const periodId = period.select.value;
        const previous = marketControl.querySelector('select')?.value;
        const market = control('국가·시장', [['all', '포함 시장 전체'], ...group.countries.map(row => [row.id, row.label])]);
        market.field.value = group.countries.some(row => row.id === previous) ? previous : 'all';
        marketControl.replaceChildren(market.wrapper);
        market.field.addEventListener('change', update);
        const unit = group.unit;
        const amount = (value) => `${numbers.format(value)} ${unit}`;
        const chosen = group.countries.find(row => row.id === market.field.value);
        const record = (chosen?.forecast || group.forecast).find(row => row.period === periodId);
        const last = (chosen?.actuals || group.actuals).at(-1);
        const stamp = new Date(data.as_of + 'T00:00:00Z');
        stamp.setUTCDate(stamp.getUTCDate() + 35);
        const fresh = data.as_of <= today && today <= stamp.toISOString().slice(0, 10);
        const scopeText = chosen?.label || `포함 시장 ${group.countries.length}곳 합계`;
        const summary = el('p');
        summary.append(el('strong', fresh ? `${scopeText} · ${amount(record.p50)}` : `${scopeText} · 전망 갱신 대기`));
        if (fresh && record.p10 != null) {
            summary.append(el('span', ` · 예측구간 (목표 80%) ${amount(record.p10)} ~ ${amount(record.p90)}`, 'stock-note'));
        }
        const coverage = group.coverage;
        const status = el('p', `전망 기준일 ${data.as_of}${last ? ` · 최신 ${chosen ? '실적' : '공통 실적'} ${last.period} ${amount(last.value)}` : ''}`, 'stock-note');
        const scope = el('p', unit === 'TWh'
            ? '전력 생산량 기준입니다.'
            : '페타줄(PJ) 기준입니다. JODI 비교성 미평가 보고값을 포함합니다.', 'stock-note');
        scope.append(' · ', source(group.source, unit === 'TWh' ? 'Ember' : 'JODI'));
        content.replaceChildren(summary, status, scope);
        if (!chosen && coverage) {
            content.append(el('p', `포함 시장은 같은 기간 세계 ${group.label}의 ${coverage.percent}% (${coverage.from} ~ ${coverage.through})`, 'stock-note'));
        }
        if (fresh && record.weather_delta != null) {
            const detail = chosen ? '평년 기온·수온 가정 대비' : `기상 모델 채택 ${record.weather_markets}개 시장의 평년 대비 효과 합계`;
            content.append(el('p', `${detail} ${signed.format(record.weather_delta)} ${unit}`, 'stock-note'));
        }
        if (fresh && chosen && record.temperature_anomaly_c != null) {
            content.append(el('p', `${record.climate_issued_at} 발행 · 대표 도시 기온 편차 ${temp(record.temperature_anomaly_c)} · Niño 3.4 ${temp(record.nino34_c)}`, 'stock-note'));
        }
        if (fresh && !chosen) {
            const signal = group.countries.map(row => row.forecast.find(r => r.period === periodId))
                .find(row => row.nino34_c != null);
            if (signal) content.append(el('p', `NOAA ${signal.climate_issued_at} 발행 · Niño 3.4 수온 편차 ${temp(signal.nino34_c)}`, 'stock-note'));
        }
        if (last) {
            const graph = trend({
                actuals: (chosen?.actuals || group.actuals).map(row => ({period: row.period, tonnes: row.value})),
                estimates: [],
                forecast: (chosen?.forecast || group.forecast).map(row => ({
                    period: row.period, p50_t: row.p50, p10_t: row.p10, p90_t: row.p90,
                })),
            }, fresh, amount);
            content.append(...graph.nodes);
            draw = graph.draw;
            draw();
        } else {
            draw = () => {};
        }
        if (fresh) {
            const scroll = el('div');
            scroll.style.overflowX = 'auto';
            const table = el('table');
            const head = table.createTHead().insertRow();
            for (const label of ['국가·시장', '전망', '최신 실적월', '산출 방식']) head.append(el('th', label));
            const rows = (chosen ? [chosen] : group.countries).map(row => ({row, value: row.forecast.find(r => r.period === periodId)}));
            rows.sort((a, b) => b.value.p50 - a.value.p50);
            const body = table.createTBody();
            for (const {row, value} of rows) {
                const bar = body.insertRow();
                for (const entry of [row.label, amount(value.p50), value.actual_through,
                    value.method === 'air_sst' ? '기온·Niño 3.4 예보 반영' : labels[value.method]]) {
                    bar.insertCell().textContent = entry;
                }
            }
            scroll.append(table);
            content.append(scroll);
        }
        if (group.excluded.length) {
            const missing = el('details', null, 'stock-note');
            missing.append(el('summary', `이 지표의 미포함 시장 ${group.excluded.length}곳`));
            for (const row of group.excluded) {
                missing.append(el('div', `${row.label} · ${row.reason}${row.actual_through ? ` (${row.actual_through})` : ''}`));
            }
            content.append(missing);
        }
    }
    metric.field.addEventListener('change', update);
    period.select.addEventListener('change', update);
    update();
    return (value) => {
        if (!(value in data.metrics)) return;
        metric.field.value = value;
        update();
    };
}

export function mount(panel, payload, today = koreanDay(), weekly = null) {
    if (payload.schema_version !== 'energy_demand_outlook_v1' || !payload.countries?.length) {
        throw Error('Unrecognized energy demand data');
    }
    const fresh = payload.as_of <= today && today <= payload.valid_until;
    const title = el('h3', 'LNG·연료탄 기상 수요 전망', 'section-title');
    const status = el('p', fresh ? `전망 기준일 ${payload.as_of}` : `최종 발행일 ${payload.as_of} · 전망 갱신 대기`, 'stock-note');
    const filters = el('div');
    filters.style.cssText = 'display:flex;flex-wrap:wrap;align-items:center;gap:12px';
    const countries = el('label', '국가 ');
    const country = el('select');
    for (const item of payload.countries) {
        const option = el('option', item.label);
        option.value = item.id;
        country.append(option);
    }
    countries.append(country);
    country.value = payload.countries.some(row => row.id === 'KR') ? 'KR' : payload.countries[0].id;
    const month = el('span');
    const scope = el('label', ' 발전용끼리 비교');
    const powerOnly = el('input');
    powerOnly.type = 'checkbox';
    scope.prepend(powerOnly);
    filters.append(countries, month, scope);
    const climate = el('div', null, 'stock-note');
    const shortTerm = el('div');
    const grid = el('div');
    grid.style.cssText = 'display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:12px';
    const notes = el('p', '그래프의 회색 실선은 실적, 점선은 실적 발표 전 추정, 파란색은 전망입니다. 과거 검증은 개정 실적에 보수적인 발표 지연을 적용했습니다.', 'stock-note');
    panel.replaceChildren(title, status, filters, climate, shortTerm, grid, notes);
    let selectedPeriod;
    let draws = [];
    function repaint() {
        const market = payload.countries.find(row => row.id === country.value);
        shortTerm.replaceChildren();
        const week = weekly?.country === market.id ? weeklyCard(weekly, today) : null;
        if (week) shortTerm.append(week);
        const signal = fresh && market.climate.find(row => row.period === selectedPeriod);
        climate.replaceChildren();
        if (signal) {
            climate.append(el('span', `NOAA ${signal.released_at} 발행 · 한국 지상기온 ${temp(signal.air_c)} · Niño 3.4 수온 ${temp(signal.nino34_c)} · 한반도 남동 해역 수온 ${temp(signal.local_sst_c)} (각각 모델 평년 대비) · `));
            climate.append(source(market.climate_source, '계절예보'), ' · ', source(
                'https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.html', '공식 ENSO 전망'));
        } else if (fresh) {
            climate.append(el('span', '최근 계절 기상예보 자료 없음'));
        }
        const cards = market.series.filter(row => !powerOnly.checked || row.id !== 'city_lng')
            .map(row => seriesCard(row, selectedPeriod, fresh));
        grid.replaceChildren(...cards.map(row => row.card));
        draws = cards.map(row => row.draw);
        draws.forEach(draw => draw());
    }
    function chooseCountry() {
        const market = payload.countries.find(row => row.id === country.value);
        selectedPeriod = market.periods.includes(selectedPeriod) ? selectedPeriod : market.periods[0];
        const control = monthControl(market.periods, selectedPeriod);
        month.replaceChildren(control.label);
        control.select.disabled = !fresh;
        control.select.addEventListener('change', () => {
            selectedPeriod = control.select.value;
            repaint();
        });
        repaint();
    }
    country.addEventListener('change', chooseCountry);
    powerOnly.addEventListener('change', repaint);
    new ResizeObserver(() => draws.forEach(draw => draw())).observe(grid);
    chooseCountry();
}

function addDays(day, count) {
    const stamp = new Date(day + 'T00:00:00Z');
    stamp.setUTCDate(stamp.getUTCDate() + count);
    return stamp.toISOString().slice(0, 10);
}

// Monthly files are shown for 35 days after their as-of date unless they say otherwise.
function freshness(asOf, validUntil, today) {
    const until = validUntil || (asOf ? addDays(asOf, 35) : null);
    const stale = !asOf || !until || today > until;
    const node = el('p', asOf ? `기준일 ${asOf}` : '기준일 없음', 'eo-chip');
    if (stale) {
        node.classList.add('is-stale');
        node.textContent += ` · 갱신 지연 (${until || '만료일 없음'} 만료) — 수치는 참고용`;
    } else {
        node.textContent += ` · ${until}까지 유효`;
    }
    return {node, stale};
}

function summaryCards(items) {
    const grid = el('div', null, 'eo-cards');
    for (const item of items.filter(Boolean)) {
        const card = el('div', null, 'eo-card');
        card.append(el('span', item.label, 'eo-card-label'), el('strong', item.value, 'eo-card-value'));
        if (item.sub) card.append(el('span', item.sub, 'eo-card-sub'));
        grid.append(card);
    }
    return grid;
}

const LNG_GJ_PER_TONNE = 49.2; // same net calorific value the balance outlook converts with

// Korea's next-month power fuel at a glance, and why the two LNG numbers differ: KEPCO's
// subsidiaries report their own burn, while Ember's gas generation covers every plant.
function powerSummary(power, burn, today) {
    const market = power?.markets?.KOR;
    const month = market?.months?.[0];
    if (!month) return null;
    const fuels = burn?.markets?.KOR?.fuels;
    const burnFresh = burn && today <= addDays(burn.as_of, 35);
    const kepco = (fuel) => burnFresh ? fuels?.[fuel]?.months?.find(row => row.period === month.period) : null;
    const lng = kepco('gas');
    const coal = kepco('coal');
    const national = month.gas?.input_pj;
    const nationalTonnes = Number.isFinite(national) ? national * 1e6 / LNG_GJ_PER_TONNE : null;
    const wrap = el('div');
    wrap.append(el('p', `한국 · ${month.period} 전망`, 'eo-kicker'), summaryCards([
        lng && {label: '발전용 LNG · 한전 자회사', value: ton(lng.point),
            sub: Number.isFinite(lng.lo) ? `범위 ${ton(lng.lo)} ~ ${ton(lng.hi)}` : null},
        coal && {label: '발전용 유연탄 · 한전 자회사', value: ton(coal.point),
            sub: Number.isFinite(coal.lo) ? `범위 ${ton(coal.lo)} ~ ${ton(coal.hi)}` : null},
        nationalTonnes && {label: '가스 발전 연료 · 전국 추정', value: ton(nationalTonnes),
            sub: `${numbers.format(national)} PJ · 발전량 ${numbers.format(month.gas.generation_twh)} TWh`},
    ]));
    if (lng && nationalTonnes) {
        const share = Math.round(lng.point / nationalTonnes * 100);
        wrap.append(el('p', `한전 자회사 LNG(${ton(lng.point)})는 전국 가스 발전 연료 추정(${ton(nationalTonnes)})의 약 ${share}%입니다. `
            + `나머지는 민간 발전사 등 한전 자회사 집계 밖입니다. 전국 추정은 Ember 발전량 ÷ 효율 50%, LNG ${LNG_GJ_PER_TONNE} GJ/톤 환산입니다.`, 'eo-note'));
    }
    return wrap;
}

function init() {
    const news = document.getElementById('news-content');
    const title = document.getElementById('current-view-title');
    if (!news || !title || document.querySelector('[data-energy-demand-outlook]')) return;
    const panel = el('section', null, 'stock-card eo');
    panel.dataset.energyDemandOutlook = '';
    panel.hidden = true;
    news.before(panel);
    let pending;
    let mounted = false;
    let lastCommodity;
    let switchMetric;
    let switchView;
    async function sync() {
        const active = typeof currentCommodity !== 'undefined' && ['gas', 'thermal_coal'].includes(currentCommodity);
        panel.hidden = !active;
        if (active && currentCommodity !== lastCommodity) {
            lastCommodity = currentCommodity;
            switchMetric?.(currentCommodity === 'gas' ? 'lng_import' : 'coal_power');
            switchView?.();
        }
        if (!active || mounted || pending) return;
        panel.textContent = '기상 수요 전망을 불러오는 중…';
        const routes = [path, weeklyPath, globalPath, heatPath, balancePath, powerPath, fuelBurnPath, dispatchPath, europeSupplyPath];
        pending = Promise.all(routes.map(url =>
            fetch(url, {cache: 'no-cache'}).then(response => response.ok ? response.json() : null).catch(() => null)));
        try {
            const [payload, weekly, global, heat, balance, power, burn, dispatch, europe] = await pending;
            const hasLegacy = payload?.schema_version === 'energy_demand_outlook_v1';
            const hasGlobal = global?.schema_version === 'energy_demand_global_v1';
            const hasHeat = heat?.schema_version === 'energy_heat_outlook_v1';
            const hasBalance = balance?.schema_version === 'energy_balance_outlook_v1';
            const hasPower = power?.schema_version === 'thermal_power_outlook_v1';
            const balanceRenderer = hasBalance || hasPower
                ? await import('./energy-balance-outlook.mjs?v=11').catch(() => null) : null;
            if (hasGlobal || hasHeat || balanceRenderer) {
                const today = koreanDay();
                const header = el('div', null, 'eo-head');
                header.append(el('h3', '에너지 수요 전망', 'eo-title'));
                const tabs = el('div', null, 'eo-tabs');
                tabs.setAttribute('role', 'tablist');
                panel.replaceChildren(header, tabs);
                const panes = [];
                const select = (index) => {
                    panes.forEach((entry, i) => {
                        entry.pane.hidden = i !== index;
                        entry.tab.setAttribute('aria-selected', String(i === index));
                    });
                    try { localStorage.setItem('eo-view-' + lastCommodity, panes[index].key); } catch (_) {}
                    window.dispatchEvent(new Event('resize'));
                };
                // `asOf`/`validUntil` drive the freshness chip; no validUntil means 35 days.
                const addView = (key, label, asOf, validUntil) => {
                    const pane = el('div', null, 'eo-pane');
                    const tab = el('button', label, 'eo-tab');
                    tab.type = 'button';
                    tab.setAttribute('role', 'tab');
                    const index = panes.length;
                    tab.addEventListener('click', () => select(index));
                    tabs.append(tab);
                    const chip = freshness(asOf, validUntil, today);
                    pane.append(chip.node);
                    if (chip.stale) pane.classList.add('eo-stale');
                    const body = el('div');
                    pane.append(body);
                    panes.push({key, pane, tab});
                    panel.append(pane);
                    return body;
                };
                const showDefault = () => {
                    let saved = null;
                    try { saved = localStorage.getItem('eo-view-' + lastCommodity); } catch (_) {}
                    const preferred = saved || (lastCommodity === 'gas' ? 'heat' : 'thermal');
                    const index = panes.findIndex(entry => entry.key === preferred);
                    select(index >= 0 ? index : 0);
                };
                switchView = showDefault;
                const inventories = balanceRenderer && (hasPower || hasBalance)
                    ? fetch('/public/data/gas_storage_v1.json', {cache: 'no-cache'})
                        .then(response => response.ok ? response.json() : null).catch(() => null)
                    : null;
                if (balanceRenderer && hasPower) {
                    const measured = burn?.schema_version === 'power_fuel_burn_v1' ? burn : null;
                    const stress = dispatch?.schema_version === 'dispatch_stress_v1' ? dispatch : null;
                    const supply = europe?.schema_version === 'europe_supply_v1' ? europe : null;
                    const body = addView('thermal', '발전 연료', power.as_of);
                    const cards = powerSummary(power, measured, today);
                    const host = el('div');
                    body.append(...(cards ? [cards] : []), host);
                    const updateSupply = balanceRenderer.mountThermalPower(host, power, measured, stress, supply);
                    inventories.then(updateSupply).catch(() => {});
                }
                if (balanceRenderer && hasBalance) {
                    const balancePane = addView('balance', '3개월 수급', balance.as_of);
                    const updateInventories = balanceRenderer.mountBalance(balancePane, balance);
                    inventories.then(updateInventories).catch(() => {});
                }
                if (hasHeat) mountHeat(addView('heat', '난방·공정열', heat.as_of, heat.valid_until), heat, today);
                if (hasGlobal) {
                    switchMetric = mountMarkets(addView('global', '국가 비교', global.as_of), global, today, lastCommodity === 'gas' ? 'lng_import' : 'coal_power');
                }
                if (hasLegacy) mount(addView('korea', '한국 공급', payload.as_of, payload.valid_until), payload, today, weekly);
                showDefault();
            } else if (hasLegacy) {
                mount(panel, payload, koreanDay(), weekly);
            } else {
                throw Error('Outlook unavailable');
            }
            mounted = true;
        } catch (_) {
            const retry = el('button', '기상 수요 전망 다시 불러오기');
            retry.addEventListener('click', sync, {once: true});
            panel.replaceChildren(retry);
        } finally {
            pending = null;
        }
    }
    const observer = new MutationObserver(sync);
    observer.observe(news, {childList: true});
    observer.observe(title, {childList: true});
    sync();
}

if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init, {once: true});
    else init();
}
