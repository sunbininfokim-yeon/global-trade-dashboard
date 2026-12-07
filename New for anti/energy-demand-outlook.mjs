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
    const display = (value, unit) => Number.isFinite(value) ? `${numbers.format(value)} ${unit}` : '예보 없음';
    const total = (rows, key) => rows.every(row => Number.isFinite(row.values[key]))
        ? rows.reduce((sum, row) => sum + row.values[key], 0) : null;
    const heading = el('h3', '겨울 난방·공정열 수요 시나리오 · 한국', 'section-title');
    const time = el('p', `${data.periods[0]} ~ ${data.periods.at(-1)} · 산출일 ${data.as_of}`, 'stock-note');
    const fresh = data.as_of <= today && today <= data.valid_until;
    panel.replaceChildren(heading, time);
    if (fresh) {
        const weatherRows = data.periods.map(period => {
            const signal = data.signals[period];
            return [period, temp(signal?.air_c), temp(signal?.nino34_c), signal?.released_at || '자료 없음'];
        });
        panel.append(dataTable(['대상 월', '지상기온 평년 대비', 'Niño 3.4 수온 편차', 'NOAA 발행일'], weatherRows));
    } else {
        panel.append(el('p', '최근 겨울 시나리오 갱신 대기', 'stock-note'));
    }
    for (const series of data.series) {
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
            const monthly = rows.map(row => [row.period, ...keys.map(key => display(row.values[key], series.unit))]);
            card.append(dataTable(conditions, [...monthly, ['겨울 합계', ...summary.map(value => display(value, series.unit))]]));
            const check = rows[0];
            if (check.method === 'baseline' || check.method === 'last_year') {
                const baseline = check.method === 'last_year' ? '전년 동월' : '최근 4년 동월 평균';
                card.append(el('p', `기상 모델이 과거 오차 개선 기준을 충족하지 못해 ${baseline} 기준값을 적용했습니다.`, 'stock-note'));
            } else {
                const result = check.with_observed_weather;
                const archived = check.with_archived_forecast;
                const score = `실제 기온으로 검증 ${result.months}개월 · 월평균 절대오차 ${display(result.reference_mae, series.unit)} → ${display(result.mae, series.unit)}`;
                const operational = archived ? ` · 당시 NOAA 예보 적용 ${archived.months}개월 오차 ${display(archived.mae, series.unit)} (계절 기준 ${display(archived.reference_mae, series.unit)})` : '';
                card.append(el('p', score + operational, 'stock-note'));
                if (check.method === 'weather') {
                    card.append(el('p', '기온의 영향으로 계산했습니다. Niño 3.4의 추가 효과는 과거 비교에서 채택 기준을 충족하지 못했습니다.', 'stock-note'));
                }
            }
            if (rows.every(row => Number.isFinite(row.trend_sensitivity))) {
                const trendTotal = rows.reduce((sum, row) => sum + row.trend_sensitivity, 0);
                const trend = el('details');
                const comparison = check.trend_validation;
                trend.append(el('summary', `최근 사용량의 선형 추세를 더하면 겨울 ${display(trendTotal, series.unit)}`));
                trend.append(dataTable(['대상 월', '추세 적용 수요'], rows.map(row => [row.period, display(row.trend_sensitivity, series.unit)])));
                if (comparison) {
                    trend.append(el('p', `과거 예보 검증 ${comparison.from} ~ ${comparison.through} 중 ${comparison.months}개월 · 월평균 절대오차 ${display(comparison.reference_mae, series.unit)} → ${display(comparison.mae, series.unit)}`, 'stock-note'));
                    if (comparison.blocks?.length > 1) {
                        const blockRows = comparison.blocks.map(block => [`${block.from} ~ ${block.through}`, display(block.reference_mae, series.unit), display(block.mae, series.unit)]);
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
                    output.textContent = ` ${signed.format(change)}% · 겨울 ${display(summary[1] * (1 + change / 100), series.unit)}`;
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
            [...series.history].reverse().map(row => [row.period, temp(row.air_c), temp(row.nino34), display(row.value, series.unit)])));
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

function init() {
    const news = document.getElementById('news-content');
    const title = document.getElementById('current-view-title');
    if (!news || !title || document.querySelector('[data-energy-demand-outlook]')) return;
    const panel = el('section', null, 'stock-card');
    panel.dataset.energyDemandOutlook = '';
    panel.hidden = true;
    news.before(panel);
    let pending;
    let mounted = false;
    let lastCommodity;
    let switchMetric;
    async function sync() {
        const active = typeof currentCommodity !== 'undefined' && ['gas', 'thermal_coal'].includes(currentCommodity);
        panel.hidden = !active;
        if (active && currentCommodity !== lastCommodity) {
            lastCommodity = currentCommodity;
            switchMetric?.(currentCommodity === 'gas' ? 'lng_import' : 'coal_power');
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
                ? await import('./energy-balance-outlook.mjs').catch(() => null) : null;
            if (hasGlobal || hasHeat || balanceRenderer) {
                const nav = el('label', '보기 ');
                const view = el('select');
                nav.append(view);
                const today = koreanDay();
                const panes = [];
                panel.replaceChildren(nav);
                const addView = (label) => {
                    const pane = el('div');
                    pane.hidden = panes.length > 0;
                    panes.push(pane);
                    view.append(el('option', label));
                    panel.append(pane);
                    return pane;
                };
                const inventories = balanceRenderer && (hasPower || hasBalance)
                    ? fetch('/public/data/gas_storage_v1.json', {cache: 'no-cache'})
                        .then(response => response.ok ? response.json() : null).catch(() => null)
                    : null;
                if (balanceRenderer && hasPower) {
                    const measured = burn?.schema_version === 'power_fuel_burn_v1' ? burn : null;
                    const stress = dispatch?.schema_version === 'dispatch_stress_v1' ? dispatch : null;
                    const supply = europe?.schema_version === 'europe_supply_v1' ? europe : null;
                    const updateSupply = balanceRenderer.mountThermalPower(
                        addView('발전용 석탄·가스 수요 전망'), power, measured, stress, supply);
                    inventories.then(updateSupply).catch(() => {});
                }
                if (balanceRenderer && hasBalance) {
                    const balancePane = addView('석탄·LNG 겨울 수급 전망');
                    const updateInventories = balanceRenderer.mountBalance(balancePane, balance);
                    inventories.then(updateInventories).catch(() => {});
                }
                if (hasHeat) mountHeat(addView('겨울 난방·공정열 시나리오'), heat, today);
                if (hasGlobal) {
                    switchMetric = mountMarkets(addView('글로벌·국가 비교'), global, today, lastCommodity === 'gas' ? 'lng_import' : 'coal_power');
                }
                if (hasLegacy) mount(addView('한국 발전·도시가스 공급'), payload, today, weekly);
                view.addEventListener('change', () => {
                    panes.forEach((pane, index) => { pane.hidden = view.selectedIndex !== index; });
                });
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
