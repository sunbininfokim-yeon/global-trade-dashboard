// 전통 유·가스전: one field's life from discovery to shutdown, on the resource
// monitor's map, one country at a time. Rows are the facilities already in
// countries/<ISO>.json (Global Energy Monitor); a register file adds the regulator's
// own record of the same field, joined by name. Where both speak, the regulator's
// dated figure leads and a different GEM figure is shown beside it.
//   NOR  norway_fields_sodir.json (norway_sodir.py): stage, dates, output, reserves.
//        Fields only the regulator lists (register.extra) are drawn here and nowhere else.
//   Every other country goes through OFFICIAL below: one record shape, its own units.
//   GBR  uk_fields_nsta.json (uk_nsta.py): status, dates and monthly output. Reserves stay GEM's.
// The two countries define and date these differently, so nothing here adds or ranks across them.
// Same interface as ResourceStudy; resource-monitor.js draws whichever is active.
(() => {
    const STAGES = {
        discovered: ['발견 · 미개발', [148, 91, 220]],
        development: ['개발 중', [29, 142, 210]],
        operating: ['생산 중', [0, 140, 104]],
        ended: ['중단 · 해체', [125, 135, 148]],
        // Only where a source gives no usable status. Not shown for a country that has none.
        unknown: ['상태 미확인', [196, 164, 74]],
    };
    // cols: the output columns of annual and monthly rows, after the year or month. Each keeps its own unit;
    // liquids and gas are drawn apart because the sources convert gas to oil equivalent differently.
    const COUNTRIES = {
        NOR: { name: '노르웨이', title: '노르웨이 전통 유·가스전', file: 'norway_fields_sodir.json', locale: 'nb', suffix: / \(Norway\)$/ },
        GBR: {
            name: '영국', title: '영국 유·가스전', file: 'uk_fields_nsta.json', locale: 'en', suffix: / \(United Kingdom\)$/, agency: 'NSTA',
            cols: [['원유', 'oil'], ['콘덴세이트', 'liquid'], ['수반가스', 'gas'], ['건성가스', 'gas']], scale: { oil: 1e-3, gas: 1e-3 },
            units: { oil: '천 m³', gas: '백만 Sm³' }, volume: '유전에서 생산한 양입니다. 가스에는 현장에서 쓰거나 태운 양이 들어 있을 수 있습니다.',
            compare: '연간 생산량은 GEM의 m³ 값과 비교했습니다.', extraNote: 'NSTA 등록 경계 안의 한 점',
            status: { PRODUCING: '생산 중', 'PRODUCTION CEASED': '생산 종료', 'POST-COP': '생산 종료 후 정리', 'PRODUCTION CEASED - VENT CONSENT NEEDED': '생산 종료 · 배기 허가 필요', 'PRODUCTION SUSPENDED': '생산 중단', 'PRODUCTION SUSPENDED - POSSIBLE RESERVES REMAIN': '생산 중단 · 남은 매장량 가능성', 'CONSTRUCTION-FDP APPROV': '개발 승인 · 건설 중' },
            source: '<a href="https://open-data-ukcs-transition.hub.arcgis.com/" target="_blank" rel="noopener noreferrer">영국 NSTA</a> 유전 등록부와 월별 생산량(NSTA Open User Licence)을 가공했습니다. <span lang="en">Contains information provided by the North Sea Transition Authority and/or other third parties.</span>',
            differ: '생산량은 영국이 유전에서 생산한 양(원유 m³), 노르웨이가 판매 가능한 순생산량(Sm³)입니다. 개발 승인 제도와 단계 분류도 다릅니다.',
        },
    };
    COUNTRIES.AUS = {
        name: '호주', title: '호주 유·가스전', file: 'au_fields_official.json', locale: 'en', suffix: / \([^()]*Australia\)$/, agency: '호주 정부',
        cols: [['원유', 'oil'], ['콘덴세이트', 'liquid'], ['가스', 'gas'], ['탄층가스', 'gas']], scale: { oil: 1e3, gas: 1 }, units: { oil: '천 배럴', gas: '백만 m³' },
        volume: '퀸즐랜드 정부가 반기마다 받는 생산량입니다. 2024년까지는 회사가 낸 그대로이고 정부가 고치는 중입니다. LPG는 넣지 않았습니다.',
        status: { Producing: '생산 중', 'Shut in': '생산 중단', Depleted: '고갈', Undeveloped: '미개발' },
        source: '<a href="https://www.data.qld.gov.au/dataset/petroleum-gas-production-and-reserve-statistics" target="_blank" rel="noopener noreferrer">퀸즐랜드 정부</a>, <a href="https://catalogue.data.wa.gov.au/dataset/oil-and-gas-fields-dmirs-089" target="_blank" rel="noopener noreferrer">서호주 정부</a>(모두 CC BY 4.0), <a href="https://public.neats.nopta.gov.au/" target="_blank" rel="noopener noreferrer">호주 연방 NOPIMS</a> 자료를 가공했습니다. <span lang="en">© State of Queensland; © State of Western Australia; © Commonwealth of Australia</span>',
        differ: '호주는 주마다 자료가 달라 주끼리도 비교하지 않습니다. 생산량은 퀸즐랜드만 반기 단위로 있고, 서호주의 상태는 2019년 4월 기준입니다.',
        caution: '생산량은 퀸즐랜드만 공개돼 있어 정렬 순위가 호주 전체 순위는 아닙니다.',
    };
    COUNTRIES.BRA = {
        name: '브라질', title: '브라질 유·가스전', file: 'br_fields_anp.json', locale: 'pt', suffix: / \([^()]*Brazil\)$/, agency: 'ANP',
        cols: [['원유', 'oil'], ['콘덴세이트', 'liquid'], ['수반가스', 'gas'], ['비수반가스', 'gas']], scale: { oil: 1e-3, gas: 1e-3 }, units: { oil: '천 m³', gas: '백만 m³' },
        volume: 'ANP에 보고된 시추공별 생산량을 유전별로 더한 값입니다. 가스에는 지하에 다시 넣은 양과 현장에서 쓰거나 태운 양이 들어 있습니다.',
        status: { 'Produção': '생산 단계', Desenvolvimento: '개발 단계', 'Em Devolução': '반납 중', 'Em devolução, licitado': '반납 중 · 재입찰됨', Devolvido: '반납됨' },
        basis: 'ANP의 ‘생산 단계’는 계약 단계라 실제 생산과 다를 수 있습니다. 그래서 최근 12개월 안에 생산했는지로 판단했습니다.',
        source: '<a href="https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao" target="_blank" rel="noopener noreferrer">브라질 석유청(ANP)</a> 공개 자료의 유전 목록, 등록 경계, 시추공별 월 생산량을 가공했습니다.',
        differ: '브라질의 가스 생산량에는 지하에 다시 넣은 가스가 들어 있고, 노르웨이는 판매 가능한 순생산량입니다. 계약 단계와 개발 승인 제도도 다릅니다.',
        kindNote: '비전통형은 Global Energy Monitor의 분류입니다. ANP는 전통형과 비전통형을 나누지 않아 공식 자료로 확인하지 못했습니다.',
        caution: '생산 유형은 Global Energy Monitor 분류입니다. 비전통형 29곳은 대부분 심해 암염층 아래 유전이며, ANP는 전통형과 비전통형을 나누지 않습니다.',
    };
    COUNTRIES.USA = {
        name: '미국 멕시코만', title: '미국 멕시코만 연방 해역 유·가스전', file: 'us_gulf_fields_bsee.json', locale: 'en', suffix: / \(Federal offshore, United States\)$/, agency: 'BSEE',
        shared: true,
        only: (f) => f.name.includes('(Federal offshore, United States)'),
        cols: [['원유 · 콘덴세이트', 'oil'], ['가스', 'gas']], scale: { oil: 1e-3, gas: 1e-3 }, units: { oil: '천 배럴', gas: '백만 세제곱피트' },
        volume: '운영사가 BSEE에 매달 낸 시추공별 생산량(OGOR-A)을 유전별로 더한 값입니다. 1947년부터 있습니다.', status: {},
        basis: 'BSEE 공개 자료에 단계가 없어 최근 12개월 안에 생산했는지로 판단했습니다. 중단이 폐쇄를 뜻하지는 않습니다.', noStatus: '',
        history: { title: '매장량 이력(BOEM)', head: ['연말', '처음 원유', '처음 가스', '남은 원유', '남은 가스'], note: '원유는 백만 배럴, 가스는 십억 세제곱피트입니다. 처음 양은 이미 생산한 양까지 넣은 회수 가능량, 남은 양은 그해 말에 남은 양입니다. 2020~2022년 값은 공개 파일에 없습니다. 2024년 보고서는 확률 방식으로 추정해 앞선 해와 바로 비교하면 안 됩니다.' },
        source: '<a href="https://www.data.bsee.gov/Main/FieldReserves.aspx" target="_blank" rel="noopener noreferrer">미국 BSEE · BOEM</a>의 월별 생산량, 유전별 매장량 이력, 시추공 좌표(미국 연방정부 공개 자료)를 가공했습니다.',
        differ: '미국은 배럴과 세제곱피트로, 노르웨이는 Sm³로 적습니다. 매장량을 추정하는 방식과 단계 분류도 다릅니다.',
        caution: '연방 해역만 있습니다. 육상과 주 정부 해역은 없습니다. 생산 유형은 Global Energy Monitor가 적은 곳만 표시합니다.',
    };
    const KIND = { conventional: '전통형', unconventional: '비전통형', none: '유형 미기재' };
    const kindOf = (f) => (iso !== 'NOR' && f.reg?.kind) || f.detail?.production_type || 'none';
    // Straddles the border and is in the Norwegian list too, by name.
    const SHARED = { GBR: new Set(['Blane', 'Enoch', 'Flyndre', 'Frigg', 'Islay', 'Murchison', 'Statfjord', 'Tommeliten A', 'Utgard']) };
    const WHERE = { all: '전체', offshore: '해상', onshore: '육상', unknown: '구분 없음' };
    const SORTS = { name: '이름순', found: '최근 발견순', oil: '원유 생산량순', gas: '가스 생산량순', left: '잔여 매장량순' };
    const COMMODITY = { oil: '원유', gas: '천연가스', NGL: 'NGL', condensate: '콘덴세이트', hydrocarbons: '탄화수소 합계', 'gas condensate': '가스 콘덴세이트', 'associated gas': '수반가스', 'dry gas': '건성가스', 'nonassociated gas': '비수반가스', 'sales gas': '판매 가스', 'coal seam gas': '탄층가스', LPG: 'LPG', 'oil and condensate': '원유 · 콘덴세이트', 'crude oil and condensate': '원유 · 콘덴세이트' };
    const BASIS = {
        production: '생산량', 'remaining reserves': '잔여 매장량', 'remaining recoverable reserves': '잔여 회수 가능 매장량',
        'original recoverable reserves': '최초 회수 가능 매장량', '1P reserves': '확인 매장량(1P)', reserves: '매장량', recoverable: '회수 가능량',
        'recoverable resources': '회수 가능 자원량', 'estimated recoverable resources': '추정 회수 가능 자원량', 'gross recoverable': '회수 가능량(전체 지분)',
        estimated: '추정 매장량', 'Estimated resources': '추정 자원량',
        '2P reserves': '확인+추정 매장량(2P)', 'gross reserves': '매장량(전체 지분)', 'proved reserves': '확인 매장량', 'recoverable reserves': '회수 가능 매장량', 'estimated reserves': '추정 매장량',
        'gross undeveloped 2P reserves': '미개발 2P 매장량(전체 지분)', 'Remaining reserves': '잔여 매장량', 'Remaining recoverable reserves': '잔여 회수 가능 매장량',
        'remaining economically recoverable volumes': '경제적으로 회수 가능한 잔여량', EUR: '총회수량 추정치(EUR)', 'in place reserves': '땅속에 있는 전체 양(회수 가능량 아님)',
        'recoverable cushion gas': '회수 가능 쿠션가스', 'Recoverable resources': '회수 가능 자원량', 'remaining recoverable resource': '잔여 회수 가능 자원량',
        'estimated resources': '추정 자원량', resources: '자원량', 'contingent resources': '조건부 자원량', '2C Contingent Resources': '조건부 자원량(2C)',
        'P50 Prospective Resources': '탐사 자원량(P50) · 발견 전 추정', 'P50 recoverable resources': '회수 가능 자원량(P50)', P50: '추정량(P50)',
        '2p reserves': '확인+추정 매장량(2P)', 'gas in place': '땅속에 있는 전체 양(회수 가능량 아님)', 'gas initially in place': '처음 땅속에 있던 전체 양(회수 가능량 아님)',
        proven: '확인 매장량', '1P': '확인 매장량(1P)', '2P': '확인+추정 매장량(2P)', '3P': '확인+추정+가능 매장량(3P)', 'volume in place': '땅속에 있는 전체 양(회수 가능량 아님)', 'oil in place': '땅속에 있는 전체 양(회수 가능량 아님)', 'original oil in place': '처음 땅속에 있던 전체 양(회수 가능량 아님)',
        '2C resources': '조건부 자원량(2C)', '2C': '조건부 자원량(2C)', '2C contingent resources': '조건부 자원량(2C)', 'initial estimated reserves': '최초 추정 매장량', 'initial reserves': '최초 매장량',
        'mean prospective resources': '탐사 자원량(평균) · 발견 전 추정', 'unrisked prospective resources': '탐사 자원량(위험 미반영) · 발견 전 추정', 'gross resources': '자원량(전체 지분)',
        // Classes 4 to 7 of the Norwegian register are contingent resources, not reserves.
        '4F': '조건부 자원량(4F 등급)', '5F': '조건부 자원량(5F 등급)', '5F resources': '조건부 자원량(5F 등급)', '7F': '조건부 자원량(7F 등급)', '2F': '출처 표기 2F 등급',
    };
    // The register's wording, translated. A discovery's class says how likely development is, not how certain the volume.
    const STATUS = {
        Producing: '생산 중', 'Shut down': '생산 종료', 'Approved for production': '생산 승인', 'Included in other discovery': '다른 곳에 포함',
        'Production in clarification phase': '개발 여부 검토 중', 'Production likely but unclarified': '개발 가능성 있음 · 계획 미정',
        'Production not evaluated': '평가 전', 'Production is unlikely': '개발 가능성 낮음',
    };
    const CLASS = { '4F': '개발 검토 중', '5F': '개발 가능성 있음', '7F': '평가 전' };
    const PLAN = { PDO: '개발 계획 승인', 'Changed PDO': '계획 변경 승인', 'PDO Exemption': '계획 제출 면제' };
    const FLOWS = [['원유', '#338ced', (a) => a[2]], ['가스', '#e76624', (a) => a[3]], ['NGL · 콘덴세이트', '#00a888', (a) => a[4] + a[5]]];
    const GEM = 'Global Energy Monitor';
    const PAGE = 15;
    const sets = {}; // iso -> { register, rows, wells }
    let iso = 'NOR', where = 'all', kind = 'all';
    let register = null, rows = null, wells = [], active = false, stage = 'operating', sort = 'oil', picked = '', limit = PAGE;

    const esc = (x) => String(x ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    // A small figure must not round to a zero the source did not give.
    const num = (v, digits = 2) => v.toLocaleString('ko-KR', v && Math.abs(v) < 5 / 10 ** digits ? { maximumSignificantDigits: 1 } : { maximumFractionDigits: digits });
    const unit = (u) => ({ 'million Sm³/y': '백만 Sm³/년', 'billion Sm³/y': '십억 Sm³/년', 'million Sm³': '백만 Sm³', 'billion Sm³': '십억 Sm³', 'million tonnes': '백만 톤', 'bbl/d': '배럴/일', 'million boe': '백만 boe', 'million Sm³ o.e.': '백만 Sm³ 석유환산',
        'm³/y': 'm³/년', 'thousand m³/y': '천 m³/년', 'thousand Sm³/y': '천 Sm³/년', 'million bbl/y': '백만 배럴/년', 'tons/y': '톤/년', 'boe/d': 'boe/일', 'thousand bbl': '천 배럴', 'million bbl': '백만 배럴',
        'million m³': '백만 m³', bcm: '십억 m³', 'million cubic feet': '백만 세제곱피트', bcf: '십억 세제곱피트', 'billion scf': '십억 세제곱피트', tcf: '조 세제곱피트',
        'petajoules/y': 'PJ/년', petajoules: 'PJ', 'tj/d': 'TJ/일', 'STB/d': '배럴/일', 'thousand scf/d': '천 세제곱피트/일', 'bbl/y': '배럴/년', 'giga m³': '십억 m³', 'million m³/y': '백만 m³/년',
        'million boe/y': '백만 boe/년', 'thousand cubic feet/y': '천 세제곱피트/년', 'billion cubic feet': '십억 세제곱피트', 'million tons': '백만 톤', 'billion boe': '십억 boe', 'billion bbl': '십억 배럴', 'million m³/d': '백만 m³/일', 'thousand m³/d': '천 m³/일', 'thousand boe/d': '천 boe/일', megalitres: '백만 리터', 'megalitres/y': '백만 리터/년', 'kilotonnes/y': '천 톤/년', 'thousand tonnes': '천 톤' }[u] || u);
    // A cancelled project never produced, so it is an undeveloped discovery, not a closed field.
    const stageOf = (f) => (['discovered', 'development', 'operating'].includes(f.status) ? f.status : iso !== 'NOR' && f.status === 'unknown' && f.status_raw !== 'cancelled' ? 'unknown' : f.status_raw === 'cancelled' ? 'discovered' : 'ended');
    const cleanName = (s) => s.trim().replace(COUNTRIES[iso].suffix, '').replace(/ (Oil and Gas|Oil|Gas and Condensate|Gas) (Field|Asset|Phase)$/, '');
    const ORDER = ['oil', 'gas', 'NGL', 'condensate'];
    const rank = (m) => (ORDER.indexOf(split(m)[0]) + 9) % 9;
    const split = (m) => { const i = m.basis.indexOf(' / '); return [m.basis.slice(0, i), m.basis.slice(i + 3)]; };
    const yearly = (f, what) => f.metrics.filter((m) => m.kind === 'production' && m.basis === `${what} / production` && m.unit.endsWith('Sm³/y')).sort((a, b) => b.year - a.year)[0];

    // The regulator's last finished year, or the running one for a field that has just started.
    const COL = { oil: 2, gas: 3 };
    // Brazil's ECO rows are a second contract on a field whose own row already holds their output.
    const inside = (f) => iso === 'BRA' && f.reg?.how === 'part' && / Eco\b/.test(f.label);
    const output = (f, what) => {
        if (iso !== 'NOR') {
            const { cols, scale, shared } = COUNTRIES[iso], a = f.reg?.annual;
            // The figure of a part is the whole field's, which has its own row.
            if (!a || (shared && f.reg.how === 'part') || inside(f)) return null;
            const of = (y) => { const v = cols.map(([, g], i) => (g === what ? y[i + 2] : null)).filter((x) => x != null); return v.length ? v.reduce((p, x) => p + x, 0) * scale[what] : null; };
            const best = f.stage === 'ended' || f.stage === 'unknown', rowsOf = a.map((y) => [y, of(y)]).filter(([, v]) => v != null);
            if (!rowsOf.length) return null;
            const [y, v] = best ? rowsOf.reduce((x, z) => (z[1] > x[1] ? z : x)) : rowsOf.filter(([z]) => z[1] === 12).at(-1) || rowsOf.at(-1);
            return { value: v, when: y[1] === 12 ? `${y[0]}` : `${y[0]} · ${y[1]}개월` };
        }
        const now = +register?.output_through.slice(0, 4), a = f.reg?.annual;
        if (a) {
            // A closed field's last trickle says nothing of its size, so it is ranked by its best year.
            const y = f.stage === 'ended' ? a.reduce((x, z) => (z[COL[what]] > x[COL[what]] ? z : x)) : a.filter((z) => z[0] < now).at(-1) || a.at(-1);
            return { value: y[COL[what]], when: y[1] === 12 ? `${y[0]}` : `${y[0]} · ${y[1]}개월` };
        }
        if (f.reg?.gem_output_is_host) return null;
        const m = yearly(f, what);
        return m ? { value: m.value, when: `${m.year}` } : null;
    };
    const left = (f) => f.reg?.reserves?.remaining.oe ?? null;
    const yearIn = (s) => (s ? +s.slice(0, 4) : null);
    const startOf = (f) => (iso !== 'NOR' ? yearIn(f.reg?.first) ?? f.detail.start_year ?? null : f.reg?.kind === 'field' ? +(f.reg.producing_from || '').slice(0, 4) || null : f.detail.start_year);
    const foundIn = (f) => (iso !== 'NOR' ? yearIn(f.reg?.discovered) : f.reg?.discovery_year) ?? f.detail.discovery_year;

    const load = (country = 'NOR') => fetch('/public/data/' + COUNTRIES[country].file, { cache: 'no-cache' })
        .then((r) => { if (!r.ok) throw Error(r.status); return r.json(); })
        .catch((e) => { console.error('[Fields] register', country, e); return null; });
    /** NSTA and others write names in capitals. */
    const title = (s) => (s === s.toUpperCase() ? s.toLowerCase().replace(/(^|[\s([/-])(\p{L})/gu, (_, a, b) => a + b.toUpperCase()) : s);
    const seen = (f) => (where === 'all' || f.location.setting === where) && (kind === 'all' || kindOf(f) === kind);
    /** Switch country. Its filters start over, since the stages and the sorts differ. */
    const open = (country) => {
        if (country !== iso) { stage = 'operating'; sort = 'oil'; where = 'all'; kind = 'all'; limit = PAGE; picked = ''; }
        iso = country;
        ({ register, rows, wells } = sets[iso] || { register: null, rows: null, wells: [] });
    };
    const install = (facilities, areas = [], reg = null, country = 'NOR') => {
        open(country);
        register = reg?.version === (iso === 'NOR' ? 1 : 2) ? reg : null;
        if (register && iso === 'NOR') register.fields_as_of = Object.values(register.fields).map((r) => r.reserves?.as_of || '').sort().at(-1);
        const only = COUNTRIES[iso].only || (() => true);
        rows = facilities.filter((f) => f.facility_type === 'oil_gas_field' && only(f) && (iso !== 'NOR' || f.detail?.production_type === 'conventional') && (Number.isFinite(f.location?.lon) || reg?.fields?.[f.id]?.pos))
            .map((f) => {
                const rec = register?.fields[f.id], own = rec?.how === 'none' ? undefined : rec;
                // The US list is too long to carry GEM's detail, so the register file brings it.
                return { ...f, metrics: f.metrics || [], owners: f.owners || [], detail: f.detail || {}, ...rec?.gem, reg: own, label: cleanName(f.name), stage: own?.stage || stageOf(f), location: own?.pos ? { ...f.location, lon: own.pos[0], lat: own.pos[1] } : f.location };
            });
        for (const [id, own] of Object.entries(register?.extra || {})) {
            rows.push({
                id, reg: own, label: own.label || title(own.name), stage: own.stage, extra: true, commodities: own.products || ({ OIL: ['oil'], GAS: ['gas'], CONDENSATE: ['condensate'] }[own.type] || []), operator: own.operator,
                owners: [], metrics: [], detail: {}, location: { lon: own.pos[0], lat: own.pos[1], setting: own.setting || 'offshore' },
            });
        }
        wells = iso === 'NOR' ? areas.filter((a) => a.iso === 'NOR' && a.theme === 'ep') : [];
        sets[iso] = { register, rows, wells, left: facilities.filter((f) => f.facility_type === 'oil_gas_field' && only(f)).length - rows.filter((f) => !f.extra).length };
    };
    const list = () => {
        const by = {
            name: (a, b) => a.label.localeCompare(b.label, COUNTRIES[iso].locale),
            found: (a, b) => (foundIn(b) || 0) - (foundIn(a) || 0),
            // A field with no figure goes last; it is not a zero.
            oil: (a, b) => (output(b, 'oil')?.value ?? -1) - (output(a, 'oil')?.value ?? -1),
            gas: (a, b) => (output(b, 'gas')?.value ?? -1) - (output(a, 'gas')?.value ?? -1),
            left: (a, b) => (left(b) ?? -1) - (left(a) ?? -1),
        };
        return rows.filter((f) => f.stage === stage && seen(f)).sort((a, b) => by[sort](a, b) || by.name(a, b));
    };
    const current = () => { const f = rows?.find((r) => r.id === picked); return f ? { ...f, pos: [f.location.lon, f.location.lat] } : null; };
    const pick = (id) => { const f = rows.find((r) => r.id === id); if (f) { picked = id; stage = f.stage; if (!seen(f)) { where = 'all'; kind = 'all'; } } };
    const setWhere = (w) => { if (WHERE[w]) { where = w; picked = ''; limit = PAGE; } };
    const setKind = (k) => { if (k === 'all' || KIND[k]) { kind = k; picked = ''; limit = PAGE; } };
    const sortsFor = (s) => Object.keys(SORTS).filter((k) => ({ oil: ['operating', 'ended', 'unknown'], gas: ['operating', 'ended', 'unknown'], left: register && iso === 'NOR' ? ['operating', 'development'] : [] }[k] || [s]).includes(s));
    const setStage = (s) => { if (STAGES[s]) { stage = s; picked = ''; limit = PAGE; if (!sortsFor(s).includes(sort)) sort = 'found'; } };
    const more = () => { limit += PAGE * 3; };
    const bounds = () => {
        const shown = rows.filter(seen), xs = shown.map((f) => f.location.lon), ys = shown.map((f) => f.location.lat);
        return [[Math.min(...xs) - 1, Math.min(...ys) - 0.5], [Math.max(...xs) + 1, Math.max(...ys) + 0.5]];
    };
    const dot = (s) => `<i class="rm-dot" style="--c:rgb(${STAGES[s][1].join(',')})"></i>`;
    const legend = () => Object.entries(STAGES).filter(([k]) => k !== 'unknown' || rows?.some((f) => f.stage === k)).map(([k, [l]]) => `<span>${dot(k)}${l}</span>`).join('');

    const day = (d) => (d ? d.replaceAll('-', '.') : '');
    const timeline = (f) => {
        const d = f.detail, g = f.reg, plan = g?.pdo_first || g?.plan?.[0], start = startOf(f), found = foundIn(f);
        const waiting = ['discovered', 'development'].includes(f.stage);
        const steps = [['발견', found, '미확인'], ['개발 승인', plan ? +plan.slice(0, 4) : null, g ? '기록 없음' : '미확인'], ['생산 개시', start, waiting ? '생산 전' : g && f.stage === 'ended' ? '생산 없음' : '미확인']];
        const lines = [];
        if (start) lines.push(`발견부터 생산 개시까지 ${start - found}년.`);
        if (g?.first && g.producing_from && g.first < g.producing_from.slice(0, 7) && !g.start_diff?.gem) lines.push(`생산량은 그보다 앞선 ${day(g.first)}부터 기록돼 있습니다.`);
        if (g && f.stage === 'development' && start) lines.push('예전에 생산했고 지금은 다시 개발하고 있습니다.');
        if (plan) lines.push(`첫 개발·운영 계획(PDO) 승인 ${day(plan)}.`);
        else if (g?.plan) lines.push('개발·운영 계획 기록은 있으나 승인일이 비어 있습니다.');
        if (plan && g.producing_from && plan > g.producing_from) lines.push('생산 상태가 계획 승인보다 먼저 기록돼 있습니다.');
        if (d.fid_year) lines.push(`투자 결정(FID) ${d.fid_year}년은 ${GEM} 값이며 정부의 개발 승인과 다른 사건입니다.`);
        const stops = (g?.history || []).filter((h, i, a) => h[2] !== 'Producing' && h[1] && a.slice(0, i).some((x) => x[2] === 'Producing'));
        if (stops.length) lines.push(`생산 중단 이력 ${stops.map((h) => `${day(h[0])}~${day(h[1])}`).join(', ')}.`);
        return `<ol class="rm-life">${steps.map(([l, y, none]) => `<li class="${y ? 'is-on' : ''}"><span>${l}</span><b>${y ? `${y}년` : none}</b></li>`).join('')}
            <li class="is-on"><span>상태</span><b>${STAGES[f.stage][0]}</b></li></ol>
            <p class="rm-small">${lines.join(' ')}</p>
            <p class="rm-small rm-dim">${g ? `해양청 상태 ${STATUS[g.status]}${g.status_from ? ` · ${day(g.status_from)}부터` : ''} · ${day(register.synced)} 기준` : `출처 상태 표기 ${esc(f.status_raw)} · ${d.status_year ? `${d.status_year}년 확인` : '확인 연도 미상'}`}</p>
            ${!g && f.stage === 'development' && d.start_year ? `<p class="rm-small">${d.start_year}년에 생산한 이력이 있고, 출처의 현재 상태는 개발 중입니다.</p>` : ''}`;
    };

    /** What a reader must know before trusting the page: disagreement, absorbed discoveries, a moved point. */
    const notices = (f) => {
        const g = f.reg, out = [];
        if (!g) {
            const u = register?.unlinked.find((x) => x.id === f.id);
            if (u) out.push(`해양청 기록과 연결하지 못했습니다. ${esc(u.why)}. 아래 값은 모두 ${GEM} 자료입니다.`);
            return out;
        }
        if (g.norwegian_share) out.push(`국경에 걸친 유·가스전이며 노르웨이 몫은 ${num(g.norwegian_share)}%입니다.${g.also_uk ? ' 영국 자료에도 같은 이름의 시설이 있어 두 값을 더하면 안 됩니다.' : ''}`);
        if (f.stage === 'development' && g.reserves?.remaining.oe === 0) out.push(`남은 매장량이 0으로 적혀 있습니다. ${day(g.reserves.as_of)} 기준 추정치라 그 뒤의 개발 계획이 반영되지 않았을 수 있습니다.`);
        if (g.gem_stage) out.push(`단계가 출처마다 다릅니다. ${GEM} 2026년 3월판은 ‘${STAGES[g.gem_stage][0]}’, 해양청은 ‘${STAGES[f.stage][0]}’입니다.`);
        if (g.note) out.push(esc(g.note));
        if (g.host) {
            const host = rows.find((r) => r.id === g.host.gem);
            out.push(`해양청은 이 발견을 ${host ? `<button type="button" class="rm-link" data-field-pick="${esc(host.id)}">${esc(host.label)}</button>` : esc(g.host.name)}에 포함해 관리합니다. 단계는 ${GEM} 표기이고, 이 발견만의 생산량은 없습니다.`);
        }
        if (g.gem_output_is_host) out.push(`${GEM}의 ${g.gem_output_is_host}년 생산량은 포함된 유전 전체의 값과 같아 이곳 실적으로 표시하지 않습니다.`);
        if (g.pos && !f.extra) out.push(`${GEM} 위치가 발견 시추공 ${esc(g.discovery_well)}에서 ${num(g.well_km)} km 떨어져 있어 지도에는 해양청 시추공 위치를 썼습니다.`);
        if (g.discovery_diff) out.push(`발견 연도는 해양청 ${g.discovery_diff.sodir}년, ${GEM} ${g.discovery_diff.gem}년입니다.`);
        if (g.start_diff?.gem && g.start_diff.sodir) out.push(`생산 개시는 해양청 상태 기록으로 ${g.start_diff.sodir}년, ${GEM}는 ${g.start_diff.gem}년입니다. 생산량이 처음 기록된 달은 ${g.start_diff.first_output}입니다.`);
        return out;
    };

    const W = 320, H = 132, L = 34, B = 16, T = 6;
    const niceTop = (v) => { const p = 10 ** Math.floor(Math.log10(v)); return [1, 2, 3, 4, 5, 6, 8, 10].map((k) => k * p).find((k) => k >= v); };
    const chart = (f) => {
        const a = f.reg.annual, top = niceTop(Math.max(...a.map((y) => y[6]))), y0 = a[0][0], n = a.at(-1)[0] - y0 + 1;
        const slot = (W - L) / Math.max(n, 8), wide = Math.min(24, slot - Math.min(2, slot * 0.25)), y = (v) => T + (1 - v / top) * (H - T - B);
        const step = Math.ceil(n / 5);
        const bars = a.map((r) => {
            let base = 0;
            const x = L + (r[0] - y0) * slot, part = r[0] === +register.output_through.slice(0, 4) && r[1] < 12;
            const segs = FLOWS.map(([, c, get]) => {
                const v = Math.max(0, get(r)), h = (v / top) * (H - T - B);
                base += v;
                return h < 0.2 ? '' : `<rect x="${x.toFixed(1)}" y="${y(base).toFixed(1)}" width="${wide.toFixed(1)}" height="${Math.max(0.4, h - (h > 3 ? 1 : 0)).toFixed(1)}" fill="${c}"/>`;
            }).join('');
            return `<g${part ? ' opacity=".5"' : ''}>${segs}<rect x="${x.toFixed(1)}" y="${T}" width="${slot.toFixed(1)}" height="${H - T - B}" fill="transparent"><title>${r[0]}년${r[1] < 12 ? ` (${r[1]}개월)` : ''} 합계 ${num(r[6])}\n원유 ${num(r[2])} · 가스 ${num(r[3])} · NGL ${num(r[4])} · 콘덴세이트 ${num(r[5])}</title></rect></g>`;
        }).join('');
        return `<div class="rm-chart"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(f.label)} 연간 생산량 ${y0}~${a.at(-1)[0]}년, 최고 ${f.reg.peak.year}년 ${num(f.reg.peak.oe)} 백만 Sm³ 석유환산">
            ${[0, top / 2, top].map((v) => `<line class="rm-c-grid" x1="${L}" x2="${W}" y1="${y(v)}" y2="${y(v)}"/><text class="rm-c-t" x="${L - 4}" y="${y(v) + 3}" text-anchor="end">${v.toLocaleString('ko-KR', { maximumFractionDigits: 4 })}</text>`).join('')}
            ${bars}${Array.from({ length: Math.ceil(n / step) }, (_, i) => y0 + i * step).map((v) => `<text class="rm-c-t" x="${(L + (v - y0) * slot + wide / 2).toFixed(1)}" y="${H - 3}" text-anchor="${v === y0 ? 'start' : 'middle'}"${v === y0 ? ` dx="${(-wide / 2).toFixed(1)}"` : ''}>${v}</text>`).join('')}
        </svg></div><p class="rm-field-key">${FLOWS.map(([l, c]) => `<span><i style="background:${c}"></i>${l}</span>`).join('')}</p>`;
    };
    const cells = (r) => r.map((v) => `<td class="rm-num">${v == null ? '미보고' : num(v, 3)}</td>`).join('');
    const HEAD = '<th>원유</th><th>가스</th><th>NGL</th><th>콘덴<br>세이트</th><th>합계</th>';
    const flowTable = (label, head, list) => `<details class="rm-table"><summary>${label}</summary><div class="rm-table-box"><table class="rm-metrics rm-field-flow"><thead><tr><th>${head}</th>${HEAD}</tr></thead><tbody>${list}</tbody></table></div></details>`;
    const outputHtml = (f) => {
        const g = f.reg;
        if (!g?.peak) return `<h4>생산량</h4><p class="rm-small">${f.stage === 'operating' && g?.kind === 'field' ? '해양청 표에 이곳만의 생산량이 아직 없습니다(0이 아님).' : g?.kind === 'field' || f.stage === 'discovered' ? '생산 기록이 없습니다.' : '이 발견만의 생산량은 없습니다(0이 아님).'}</p>`;
        const r = g.recent, now = +register.output_through.slice(0, 4), lines = [];
        lines.push(`가장 많이 생산한 해는 <b>${g.peak.year}년</b>, ${num(g.peak.oe)} 백만 Sm³ 석유환산입니다.${g.peak.year === now ? ` ${now}년은 ${+register.output_through.slice(5)}월까지의 값이라 정점인지 아직 알 수 없습니다.` : ''}`);
        if (r && f.stage === 'operating') {
            const [a, b] = [r.now[4], r.before[4]], pct = b >= 0.01 ? (a / b - 1) * 100 : null;
            lines.push(`${day(r.to)}까지 최근 12개월은 ${num(a)}, 그 전 12개월은 ${num(b)}입니다${pct == null ? '' : Math.abs(pct) < 0.05 ? '(변화 없음)' : `(<b>${Math.abs(pct).toFixed(1)}% ${pct < 0 ? '감소' : '증가'}</b>)`}.`);
        } else if (f.stage === 'operating') lines.push('생산 기간이 24개월이 되지 않아 1년 전과 비교하지 않았습니다.');
        const partial = g.annual.at(-1);
        return `<h4>${f.stage === 'discovered' ? '시험 생산량' : '연간 생산량'}</h4><p class="rm-small">${lines.join(' ')}</p>${chart(f)}
            <p class="rm-small rm-dim">판매 가능한 순생산량, 백만 Sm³ 석유환산(가스 십억 Sm³ = 백만 Sm³ 석유환산).${partial[0] === now && partial[1] < 12 ? ` 흐린 막대는 ${now}년 ${+g.last.slice(5)}월까지입니다.` : ''} 증감에는 정비, 생산 조정, 추가 시추가 섞여 있어 자연 감퇴율이 아닙니다.</p>
            ${flowTable('연도별 표', '연도', [...g.annual].reverse().map((y) => `<tr><td>${y[0]}${y[1] < 12 ? `<br><small class="rm-dim">${y[1]}개월</small>` : ''}</td>${cells(y.slice(2))}</tr>`).join(''))}
            ${flowTable(`월별 표 · ${day(g.monthly[0][0])}~${day(g.last)}`, '월', [...g.monthly].reverse().map((m) => `<tr><td>${m[0]}</td>${cells(m.slice(1))}</tr>`).join(''))}`;
    };
    const GOODS = [['oil', '원유', '백만 Sm³'], ['gas', '천연가스', '십억 Sm³'], ['NGL', 'NGL', '백만 톤'], ['condensate', '콘덴세이트', '백만 Sm³'], ['oe', '합계', '백만 Sm³ 석유환산']];
    const reservesHtml = (f) => {
        const g = f.reg;
        if (g.kind === 'field' && !g.reserves) return '<h4>매장량</h4><p class="rm-small">해양청 표에 값이 없습니다(0이 아님).</p>';
        if (g.kind === 'field') {
            const { original: o, remaining: r, as_of } = g.reserves;
            return `<h4>매장량 · ${day(as_of)} 기준</h4><table class="rm-metrics"><thead><tr><th></th><th>남은 양</th><th>처음 회수 가능량</th></tr></thead><tbody>${GOODS.map(([k, l, u]) => `<tr><td>${l}<br><small class="rm-dim">${u}</small></td><td>${r[k] == null ? '미보고' : num(r[k])}</td><td>${o[k] == null ? '미보고' : num(o[k])}</td></tr>`).join('')}</tbody></table>
                <p class="rm-small rm-dim">노르웨이 몫의 해양청 추정치입니다. 남은 양을 한 해 생산량으로 나눈 값은 생산이 끝나는 해를 뜻하지 않습니다.</p>`;
        }
        if (!g.resources.length) return `<h4>자원량</h4><p class="rm-small">${g.host ? '포함된 곳에 합쳐져 이 발견만의 값은 없습니다.' : '해양청 공개 표에 값이 없습니다(0이 아님).'}</p>`;
        return `<h4>조건부 자원량 · ${day(g.resources[0].as_of)} 기준</h4>${g.resources.map((c) => `<p class="rm-small"><b>${esc(c.rc)} 등급</b>${CLASS[c.rc] ? ` · ${CLASS[c.rc]}` : ''}</p><table class="rm-metrics"><tbody>${GOODS.map(([k, l, u]) => `<tr><td>${l}</td><td>${c[k] == null ? '미보고' : num(c[k])} ${u}</td></tr>`).join('')}</tbody></table>`).join('')}
            <p class="rm-small rm-dim">개발이 확정되지 않아 매장량과 다릅니다.${g.resources.length > 1 ? ' 등급이 다른 값은 더하지 않습니다.' : ''}</p>`;
    };
    const plansHtml = (f) => {
        const p = f.reg?.pdo || [], none = f.reg?.pdo_undated || [];
        return p.length + none.length < 2 ? '' : `<details class="rm-refs"><summary>개발 계획 기록 ${p.length + none.length}건</summary><table class="rm-metrics rm-field-plans"><tbody>${[...p].reverse().map((x) => `<tr><td>${day(x[0])}</td><td>${PLAN[x[1]]}<br><small class="rm-dim" lang="no">${esc(x[2])}</small></td></tr>`).join('')}${none.map((x) => `<tr><td>승인일 없음</td><td>${PLAN[x[0]].replace(' 승인', '')}<br><small class="rm-dim" lang="no">${esc(x[1])}</small></td></tr>`).join('')}</tbody></table></details>`;
    };
    const NAMES = (basis) => { const [c, b] = split({ basis }); return `${COMMODITY[c] || c} ${BASIS[b] || b}`; };
    const compareHtml = (f) => {
        const g = f.reg, ms = f.metrics;
        if (!ms.length) return '';
        const n = g.same + g.diff.length;
        return `<details class="rm-refs"><summary>${GEM} 값과 대조${g.diff.length ? ` · ${g.diff.length}개 다름` : ''}</summary>
            <p class="rm-small">${n ? `뜻, 연도, 단위가 같은 값 ${n}개 중 ${g.same}개가 소수 둘째 자리까지 같습니다.` : '뜻, 연도, 단위가 같아 비교할 수 있는 값이 없습니다.'}</p>
            ${g.diff.length ? `<table class="rm-metrics"><thead><tr><th>항목</th><th>해양청</th><th>GEM</th></tr></thead><tbody>${g.diff.map((x) => `<tr><td>${esc(NAMES(x.item))}<br><small class="rm-dim">${x.year}년 · ${esc(unit(x.unit))}</small></td><td>${num(x.sodir)}</td><td>${num(x.gem)}</td></tr>`).join('')}</tbody></table><p class="rm-small rm-dim">다른 이유는 확인하지 못했습니다. 해양청 값은 나중에 고쳐질 수 있습니다.</p>` : ''}
            ${metricTable(f, 'production', `${GEM} 생산량`, '값이 없습니다.')}${metricTable(f, 'reserves', `${GEM} 매장량 · 자원량`, '값이 없습니다.')}</details>`;
    };
    const metricTable = (f, kind, title, none) => {
        const ms = f.metrics.filter((m) => m.kind === kind).sort((a, b) => rank(a) - rank(b));
        if (!ms.length) return `<h4>${title}</h4><p class="rm-small">${none}</p>`;
        return `<h4>${title}</h4><table class="rm-metrics"><tbody>${ms.map((m) => {
            const [c, b] = split(m);
            return `<tr><td>${esc(COMMODITY[c] || c)}<br><small class="rm-dim">${kind === 'production' ? '' : `${esc(BASIS[b] || b)} · `}${m.year || '연도 미상'}${m.year ? '년' : ''}</small></td><td>${num(m.value)} ${esc(unit(m.unit))}</td></tr>`;
        }).join('')}</tbody></table>`;
    };
    // The register names the discovery a well belongs to. Distance is never used to link them.
    const wellsOf = (f) => wells.filter((w) => w.discovery && [f.label, f.reg?.name].includes(w.discovery));
    const detail = (f) => {
        const own = f.owners || [];
        const drilled = wellsOf(f), off = iso !== 'NOR';
        const g = f.reg, CC = window.ResourceMonitorCCUS, operator = g?.operator || f.operator;
        // The CCUS overlay repeats thirteen of the months above; keep it only where it adds storage evidence.
        const overlay = g?.monthly && CC?.site(f.id)?.theme === 'E&P' ? '' : CC?.siteHtml(f.id) || '';
        return `<section class="rm-study-detail"><button type="button" class="ec-back" data-field-list>← ${STAGES[f.stage][0]} 목록</button>
            <h3>${dot(f.stage)} ${esc(f.label)}</h3>
            <p class="rm-small">${off ? KIND[kindOf(f)] : f.extra ? '해양청 등록' : '전통형'} · ${(f.commodities || []).map((c) => COMMODITY[c] || esc(c)).join('·')} · ${f.location.setting === 'unknown' ? '육상·해상 미상' : WHERE[f.location.setting]}${operator ? ` · 운영사 ${esc(operator)}` : ''}</p>
            ${(off ? offNotices : notices)(f).map((t) => `<p class="rm-field-note">${t}</p>`).join('')}
            ${f.extra && off ? `<p class="rm-small rm-dim">${GEM}에 없어 ${by(f)} 자료만 표시합니다. 위치는 ${esc(g.placed || COUNTRIES[iso].extraNote)}입니다.</p>` : f.extra ? `<p class="rm-small rm-dim">${GEM}에 없어 해양청 자료만 표시합니다. 위치는 ${g.pos_from === 'area' ? '등록된 유·가스전 경계 안의 한 점' : `발견 시추공 ${esc(g.discovery_well)}`}입니다. 자원 모니터의 다른 지도에는 나오지 않습니다.</p>` : ''}
            ${(off ? offTimeline : timeline)(f)}
            ${off ? offBody(f) : g ? `${outputHtml(f)}${reservesHtml(f)}${plansHtml(f)}${compareHtml(f)}
            <p class="rm-small"><a href="${esc(g.url)}" target="_blank" rel="noopener noreferrer">해양청 원본 · ${esc(g.name)} ↗</a></p>` : `
            ${metricTable(f, 'production', '연간 생산량', f.stage === 'operating' || f.stage === 'ended' ? '생산량을 확보하지 못했습니다(0이 아님).' : '생산을 시작하기 전입니다.')}
            ${metricTable(f, 'reserves', '매장량 · 자원량', '매장량을 확보하지 못했습니다(0이 아님).')}
            ${f.metrics.length ? '<p class="rm-small rm-dim">0은 출처가 적은 값입니다. 생산량과 매장량은 기준 연도가 달라 나눠서 남은 기간을 계산할 수 없습니다. 조건부 자원량은 개발이 확정되지 않아 매장량과 다릅니다.</p>' : ''}`}
            ${overlay}
            ${window.ResourceEP?.fieldHtml(f.id, [f.location.lon, f.location.lat]) || ''}
            ${drilled.length ? `<h4>2026년 시추</h4>${drilled.map((w) => `<button type="button" class="rm-link" data-area-pick="${esc(w.id)}">${esc(w.name)} · ${esc(w.reason)}</button>`).join('')}` : ''}
            ${own.length ? `<details class="rm-refs"><summary>지분 보유 ${own.length}곳</summary>${own.map((o) => `<div class="rm-kv"><span>${esc(o.name)}</span><span>${o.share_pct == null ? '미확인' : `${num(o.share_pct)}%`}</span></div>`).join('')}</details>` : ''}
            ${f.extra ? '' : `<p><button type="button" class="rm-link" data-field-site="${esc(f.id)}">시설 상세 보기 →</button></p>`}</section>`;
    };
    // ---- Countries with a register of the shape uk_nsta.py writes.
    const by = (f) => esc(f.reg?.agency || COUNTRIES[iso].agency);
    const ym = (s) => (s ? s.replace('-', '.') : '');
    const offTimeline = (f) => {
        const C = COUNTRIES[iso], d = f.detail, g = f.reg, granted = g?.consents?.[0], start = startOf(f), found = foundIn(f);
        const waiting = ['discovered', 'development'].includes(f.stage), lines = [];
        const steps = [['발견', found, '미확인'], ...(iso === 'GBR' ? [['개발 승인', yearIn(granted?.[0]), waiting && !g ? '기록 없음' : '미확인']] : []), ['생산 개시', start, waiting ? '생산 전' : '미확인']];
        if (start && found && start >= found) lines.push(`발견부터 생산 개시까지 ${start - found}년.`);
        if (g?.well) lines.push(`발견 시추공 ${esc(g.well)}.`);
        if (granted) lines.push(`첫 개발 승인 ${day(granted[0])}${granted[1] ? `(당시 운영사 ${esc(granted[1])})` : ''}.`);
        if (g?.first_output) lines.push(`생산 기록은 ${ym(g.first_output)}부터 ${ym(g.last_output)}까지 있습니다.`);
        if (d.fid_year) lines.push(`투자 결정(FID) ${d.fid_year}년은 ${GEM} 값이며 정부의 개발 승인과 다른 사건입니다.`);
        const basis = g?.stage_from === 'output' ? C.basis ? `${C.basis}${g.status ? ` 계약 상태는 ${esc(C.status[g.status] || g.status)}입니다.` : C.noStatus ?? ' ANP 유전 목록에는 이 이름이 없습니다.'}` : `${by(f)} 자료에 이곳의 상태가 없어, 최근 12개월 안에 생산했는지로 판단했습니다.`
            : g?.stage && g.status ? `${by(f)} 상태 ${esc(C.status[g.status] || g.status)}${g.as_of ? `(${day(g.as_of)} 기준. 그 뒤 바뀌었을 수 있습니다)` : ''}${f.stage === 'ended' && g.last_output && !g.as_of && register.output_through.slice(0, 4) === g.last_output.slice(0, 4) ? '. 올해 생산 기록도 있어 최근에 끝난 것으로 보입니다' : ''}.`
                : f.extra ? '지금 상태를 알 수 있는 자료가 없습니다.' : `상태는 ${GEM} 표기 ${esc(f.status_raw || '없음')}${d.status_year ? ` · ${d.status_year}년 확인` : ''}입니다.`;
        return `<ol class="rm-life">${steps.map(([l, y, none]) => `<li class="${y ? 'is-on' : ''}"><span>${l}</span><b>${y ? `${y}년` : none}</b></li>`).join('')}
            <li class="is-on"><span>상태</span><b>${STAGES[f.stage][0]}</b></li></ol>
            <p class="rm-small">${lines.join(' ')}</p><p class="rm-small rm-dim">${basis}</p>`;
    };
    const offNotices = (f) => {
        const C = COUNTRIES[iso], g = f.reg, d = f.detail, out = [];
        if (!register) return out;
        if (!g) out.push(`${by(f)} 자료에 이 이름이 없습니다. 아래 값은 모두 ${GEM} 자료입니다.`);
        else if (g.how === 'part') out.push(`${by(f)}는 ${g.name ? `‘${esc(g.name)}’ ` : ''}한 유전으로 관리합니다. 이곳은 그 유전의 단계나 지분이라 상태와 연도를 따로 적지 않았습니다.`);
        if (g?.gem_stage) out.push(`단계가 출처마다 다릅니다. ${GEM} 2026년 3월판은 ‘${STAGES[g.gem_stage][0]}’, ${by(f)} 자료로는 ‘${STAGES[f.stage][0]}’입니다.`);
        if (g?.discovery_diff) out.push(`발견 연도는 ${by(f)} ${g.discovery_diff[1]}년, ${GEM} ${g.discovery_diff[0]}년입니다.`);
        if (g?.start_diff) out.push(`생산 개시는 ${by(f)} ${g.start_diff[1]}년, ${GEM} ${g.start_diff[0]}년입니다.`);
        if (SHARED[iso]?.has(f.label)) out.push('국경에 걸친 유·가스전입니다. 다른 나라 자료의 같은 이름과 더하면 안 됩니다.');
        if (g?.gem_kind) out.push(`생산 유형이 출처마다 다릅니다. ${GEM}는 ‘${KIND[g.gem_kind]}’, ${by(f)} 자료는 ‘${KIND[g.kind]}’입니다.`);
        if (g?.pos && !f.extra && g.bore) out.push(`${GEM}에 좌표가 없어 ${by(f)} 시추공 ${esc(g.bore.name)} 위치를 썼습니다. 유전의 중심은 아닙니다.`);
        if (g?.pos && !f.extra && !g.bore) out.push(`${GEM}에 좌표가 없어 ${by(f)} 등록 경계 안의 한 점을 썼습니다.`);
        if (d.location_source_key === 'anp_outline') out.push(`${GEM} 위치가 옆 유전 안이라 ${by(f)} 등록 경계 안의 한 점으로 옮겼습니다.`);
        else if (d.location_raw) out.push(`${GEM} 위치가 다른 곳이라 ${by(f)} 시추공 ${esc(d.location_name)} 위치를 썼습니다.`);
        if (C.kindNote && f.detail.production_type === 'unconventional') out.push(C.kindNote);
        for (const n of g?.notes || []) out.push(esc(n));
        return out;
    };
    const TINT = ['#338ced', '#00a888', '#e76624', '#d9a021', '#955bdc'];
    const offChart = (f, group) => {
        const C = COUNTRIES[iso], a = f.reg.annual, set = C.cols.map(([l, g], i) => [l, g === 'gas' ? 'gas' : 'oil', i]).filter(([, g, i]) => g === group && a.some((y) => y[i + 2]));
        if (!set.length) return '';
        const k = C.scale[group], sum = (y) => set.reduce((p, [, , i]) => p + (y[i + 2] || 0), 0) * k, high = a.reduce((x, y) => (sum(y) > sum(x) ? y : x));
        const top = niceTop(sum(high)), y0 = a[0][0], n = a.at(-1)[0] - y0 + 1, h = 96, slot = (W - L) / Math.max(n, 8), wide = Math.min(24, slot - Math.min(2, slot * 0.25)), at = (v) => T + (1 - v / top) * (h - T - B), step = Math.ceil(n / 5);
        const now = +register.output_through.slice(0, 4), name = group === 'gas' ? '가스' : set.length > 1 ? '원유 · 콘덴세이트' : set[0][0];
        const bars = a.map((y) => {
            let base = 0;
            const x = L + (y[0] - y0) * slot;
            return `<g${y[0] === now && y[1] < 12 ? ' opacity=".5"' : ''}>${set.map(([, , i]) => { const v = Math.max(0, (y[i + 2] || 0) * k), t = (v / top) * (h - T - B); base += v; return t < 0.2 ? '' : `<rect x="${x.toFixed(1)}" y="${at(base).toFixed(1)}" width="${wide.toFixed(1)}" height="${Math.max(0.4, t).toFixed(1)}" fill="${TINT[i]}"/>`; }).join('')}<rect x="${x.toFixed(1)}" y="${T}" width="${slot.toFixed(1)}" height="${h - T - B}" fill="transparent"><title>${y[0]}년${y[1] < 12 ? ` (${y[1]}개월)` : ''}\n${set.map(([l, , i]) => `${l} ${y[i + 2] == null ? '미보고' : num(y[i + 2] * k)}`).join(' · ')} ${C.units[group]}</title></rect></g>`;
        }).join('');
        return `<p class="rm-small"><b>${name}</b> · ${C.units[group]}/년 · 가장 많았던 해 ${high[0]}년 ${num(sum(high))}</p>
            <div class="rm-chart"><svg viewBox="0 0 ${W} ${h}" role="img" aria-label="${esc(f.label)} ${name} 연간 생산량 ${y0}~${a.at(-1)[0]}년, 최고 ${high[0]}년 ${num(sum(high))} ${C.units[group]}">
            ${[0, top / 2, top].map((v) => `<line class="rm-c-grid" x1="${L}" x2="${W}" y1="${at(v)}" y2="${at(v)}"/><text class="rm-c-t" x="${L - 4}" y="${at(v) + 3}" text-anchor="end">${v.toLocaleString('ko-KR', { maximumFractionDigits: 4 })}</text>`).join('')}
            ${bars}${Array.from({ length: Math.ceil(n / step) }, (_, i) => y0 + i * step).map((v) => `<text class="rm-c-t" x="${(L + (v - y0) * slot).toFixed(1)}" y="${h - 3}">${v}</text>`).join('')}</svg></div>
            ${set.length > 1 ? `<p class="rm-field-key">${set.map(([l, , i]) => `<span><i style="background:${TINT[i]}"></i>${l}</span>`).join('')}</p>` : ''}`;
    };
    const offOutput = (f) => {
        const C = COUNTRIES[iso], g = f.reg, a = g?.annual;
        if (!a) return `<h4>생산량</h4><p class="rm-small">${g ? `공개된 자료에 이곳의 생산량이 없습니다(0이 아님).` : ['discovered', 'development'].includes(f.stage) ? '생산을 시작하기 전입니다.' : '공식 생산량과 연결하지 못했습니다(0이 아님).'}</p>`;
        const now = register.output_through.slice(0, 4), part = a.at(-1)[0] === +now && a.at(-1)[1] < 12, scale = ([, x]) => C.scale[x === 'gas' ? 'gas' : 'oil'];
        const table = (label, head, list) => `<details class="rm-table"><summary>${label}</summary><div class="rm-table-box"><table class="rm-metrics rm-field-flow"><thead><tr><th>${head}</th>${C.cols.map((c) => `<th>${c[0]}<br><small>${C.units[c[1] === 'gas' ? 'gas' : 'oil']}</small></th>`).join('')}</tr></thead><tbody>${list}</tbody></table></div></details>`;
        const tds = (v) => C.cols.map((c, i) => `<td class="rm-num">${v[i] == null ? '미보고' : num(v[i] * scale(c), 3)}</td>`).join('');
        return `<h4>연간 생산량</h4>${offChart(f, 'oil')}${offChart(f, 'gas')}
            <p class="rm-small rm-dim">${C.volume}${part ? ` 흐린 막대는 ${now}년 ${+g.last_output.slice(5)}월까지입니다.` : ''} 증감에는 정비, 생산 조정, 추가 시추가 섞여 있어 자연 감퇴율이 아닙니다.</p>
            ${table('연도별 표', '연도', [...a].reverse().map((y) => `<tr><td>${y[0]}${y[1] < 12 ? `<br><small class="rm-dim">${y[1]}개월</small>` : ''}</td>${tds(y.slice(2))}</tr>`).join(''))}
            ${g.monthly ? table(`월별 표 · ${ym(g.monthly[0][0])}~${ym(g.monthly.at(-1)[0])}`, '월', [...g.monthly].reverse().map((m) => `<tr><td>${m[0]}</td>${tds(m.slice(1))}</tr>`).join('')) : ''}`;
    };
    const offCompare = (f) => {
        const g = f.reg, C = COUNTRIES[iso];
        if (!f.metrics.some((m) => m.kind === 'production')) return '';
        const n = g ? g.same + g.diff.length : 0;
        return `<details class="rm-refs"><summary>${GEM} 생산량과 대조${g?.diff.length ? ` · ${g.diff.length}개 다름` : ''}</summary>
            <p class="rm-small">${n ? `뜻, 연도, 단위가 같은 값 ${n}개 중 ${g.same}개가 같습니다.` : '뜻, 연도, 단위가 같아 비교할 수 있는 값이 없습니다.'}</p>
            ${g?.diff.length ? `<table class="rm-metrics"><thead><tr><th>항목</th><th>${by(f)}</th><th>GEM</th></tr></thead><tbody>${g.diff.map(([w, y, theirs, ours]) => `<tr><td>${esc(COMMODITY[w] || w)}<br><small class="rm-dim">${y}년</small></td><td>${num(ours)}</td><td>${num(theirs)}</td></tr>`).join('')}</tbody></table>` : ''}
            ${g?.diff_note ? `<p class="rm-small">${esc(g.diff_note)}</p>` : ''}
            ${metricTable(f, 'production', `${GEM} 생산량`, '')}</details>`;
    };
    const offRecord = (f) => {
        const g = f.reg, kv = (k, v) => (v ? `<div class="rm-kv"><span>${k}</span><span>${v}</span></div>` : '');
        if (!g) return '';
        const inside = kv('최근 12개월 생산 운영사', g.producers?.map(esc).join(', ')) + kv('블록', g.blocks?.map(esc).join(', ')) + kv('개발 승인', g.consents?.map(([d, o]) => `${day(d)}${o ? ` · ${esc(o)}` : ''}`).join('<br>')) + (g.facts || []).map(([k, v]) => kv(esc(k), esc(v))).join('');
        return `${inside ? `<details class="rm-refs"><summary>${by(f)} 기록${g.name ? ` · ${esc(g.name)}` : ''}</summary>${inside}</details>` : ''}<p class="rm-small"><a href="${esc(g.url || register.page)}" target="_blank" rel="noopener noreferrer">${by(f)} 원본 ↗</a></p>`;
    };
    const offBody = (f) => `${offOutput(f)}
            ${f.extra ? '' : metricTable(f, 'reserves', `매장량 · 자원량(${GEM})`, '매장량을 확보하지 못했습니다(0이 아님).')}
            ${f.metrics.some((m) => m.kind === 'reserves') ? '<p class="rm-small rm-dim">출처가 적은 값, 단위, 연도입니다. 조건부 자원량과 탐사 자원량은 매장량이 아닙니다.</p>' : ''}
            ${[...(f.reg?.reserves_history ? [{ ...COUNTRIES[iso].history, rows: f.reg.reserves_history.map(([y, ...v]) => [`${y}년`, ...v]) }] : []), ...(f.reg?.tables || [])].map((t) => `<details class="rm-table" open><summary>${esc(t.title)}</summary><div class="rm-table-box"><table class="rm-metrics rm-field-flow"><thead><tr>${t.head.map((h) => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${t.rows.map((x) => `<tr>${x.map((v) => (typeof v === 'number' ? `<td class="rm-num">${num(v)}</td>` : `<td>${v == null ? '미보고' : esc(v)}</td>`)).join('')}</tr>`).join('')}</tbody></table></div><p class="rm-small rm-dim">${esc(t.note)}</p></details>`).join('')}
            ${offCompare(f)}${offRecord(f)}`;
    const offAbout = () => {
        const C = COUNTRIES[iso], own = rows.filter((r) => !r.extra), more = rows.length - own.length, none = own.filter((r) => !r.reg);
        if (!register) return `<p class="rm-small">${C.agency} 자료를 불러오지 못해 ${GEM} 값만 표시합니다.</p>`;
        const apart = own.filter((r) => r.reg?.gem_stage);
        return `${apart.length ? `<details class="rm-refs"><summary>${GEM}와 단계가 다른 곳 ${apart.length}곳</summary><p class="rm-small">${apart.map((f) => `<button type="button" class="rm-link" data-field-pick="${esc(f.id)}">${esc(f.label)}</button>`).join(', ')}</p></details>` : ''}
            <details class="rm-refs"><summary>자료 연결 상태</summary>
            <p class="rm-small">${GEM}의 ${own.length}곳 중 ${own.length - none.length}곳을 ${C.agency} 자료와 이름으로 연결했습니다.${sets[iso].left ? ` 어디에도 좌표가 없는 ${sets[iso].left}곳은 뺐습니다.` : ''}${none.length ? ` 연결하지 못한 곳: ${none.map((f) => `<button type="button" class="rm-link" data-field-pick="${esc(f.id)}">${esc(f.label)}</button>`).join(', ')}.` : ''}</p>
            ${more ? `<p class="rm-small">${C.shared ? '' : `${GEM}에 없는 `}${more}곳은 ${C.agency} 자료만으로 더했습니다. 자원 모니터의 다른 지도에는 나오지 않습니다.</p>` : ''}</details>
            <details class="rm-refs"><summary>노르웨이와 바로 비교하지 않는 이유</summary><p class="rm-small">${C.differ}</p></details>`;
    };
    const offSource = () => `<p class="rm-small rm-dim">시설 목록, 유형, 매장량, 지분은 <a href="https://globalenergymonitor.org/projects/global-oil-gas-extraction-tracker" target="_blank" rel="noopener noreferrer">${GEM}</a> 2026년 3월판(CC BY 4.0)입니다.${register ? ` 단계, 연도, 생산량은 ${COUNTRIES[iso].source}` : ''}</p>`;

    const side = (f) => {
        if (sort === 'left') return left(f) == null ? '<small>미확보</small>' : `${num(left(f))}${f.reg.reserves.as_of < register.fields_as_of ? ` <small>${f.reg.reserves.as_of.slice(0, 4)}</small>` : ''}`;
        if (sort === 'oil' || sort === 'gas') { const m = output(f, sort); return inside(f) ? '<small>본 유전에 포함 · 상세</small>' : COUNTRIES[iso].shared && f.reg?.how === 'part' && f.reg.annual ? '<small>유전 일부 · 상세</small>' : m ? `${num(m.value)} <small>${m.when}</small>` : f.metrics.some((x) => x.kind === 'production' && split(x)[0] === sort) ? '<small>단위 다름 · 상세</small>' : '<small>미확보</small>'; }
        return `<small>발견</small> ${foundIn(f) || '<small>미확인</small>'}`;
    };
    const median = () => {
        const g = rows.filter((f) => seen(f) && startOf(f) && foundIn(f)).map((f) => startOf(f) - foundIn(f)).sort((a, b) => a - b);
        const h = g.length >> 1;
        return { n: g.length, years: !g.length ? null : g.length % 2 ? g[h] : (g[h - 1] + g[h]) / 2 };
    };
    const listHtml = () => {
        const all = list(), m = median();
        const sorts = sortsFor(stage).map((k) => [k, SORTS[k]]), apart = rows.filter((f) => f.reg?.gem_stage), off = iso !== 'NOR';
        return `${m.n ? `<p class="rm-small">발견부터 첫 생산까지 걸린 기간의 중앙값은 <b>${m.years}년</b>입니다. 두 연도가 모두 있는 ${m.n}곳을 계산했고, 아직 개발하지 못한 발견지는 빠져 있습니다.</p>` : ''}
            ${apart.length && !off ? `<p class="rm-small">단계는 해양청 ${day(register.synced)} 기준입니다. ${GEM}와 단계가 다른 곳: ${apart.map((f) => `<button type="button" class="rm-link" data-field-pick="${esc(f.id)}">${esc(f.label)}</button>`).join(', ')}</p>` : ''}
            <div class="rm-study-choices"><label>정렬 <select data-field-sort>${sorts.map(([k, l]) => `<option value="${k}"${k === sort ? ' selected' : ''}>${l}</option>`).join('')}</select></label></div>
            ${['oil', 'gas'].includes(sort) ? `<p class="rm-small rm-dim">${off ? `${sort === 'oil' ? '원유' : '가스'} ${COUNTRIES[iso].units[sort]}/년` : sort === 'oil' ? '원유 백만 Sm³/년' : '가스 십억 Sm³/년'} · ${['ended', 'unknown'].includes(stage) ? '가장 많이 생산한 해의 값과 그 연도입니다.' : '오른쪽 작은 숫자는 실적 연도입니다. 연도가 다른 값도 함께 정렬합니다.'}${off && COUNTRIES[iso].caution ? ` ${COUNTRIES[iso].caution}` : ''}</p>` : ''}
            ${sort === 'left' ? `<p class="rm-small rm-dim">남은 양, 백만 Sm³ 석유환산 · ${day(register.fields_as_of)} 기준. 다른 유·가스전에 포함된 발견은 값이 없습니다.</p>` : ''}
            ${all.length ? '' : '<p class="ec-empty">해당하는 유·가스전이 없습니다.</p>'}<ol class="rm-rank">${all.slice(0, limit).map((f, i) => `<li><button type="button" class="ec-country" data-field-pick="${esc(f.id)}"><span class="rm-rank-n">${i + 1}</span><span class="ec-name">${esc(f.label)}</span><span class="rm-count">${side(f)}</span></button></li>`).join('')}</ol>
            ${all.length > limit ? `<button type="button" class="ec-filter" data-field-more>더 보기 · ${all.length - limit}곳 남음</button>` : ''}`;
    };
    const panel = () => {
        if (!rows) return '<p class="ec-empty">유·가스전을 불러오는 중…</p>';
        const f = current();
        const count = (s) => rows.filter((r) => r.stage === s && seen(r)).length, off = iso !== 'NOR', kinds = Object.keys(KIND).filter((k) => rows.some((r) => kindOf(r) === k)), settings = Object.keys(WHERE).filter((w) => w === 'all' || rows.some((r) => r.location.setting === w));
        const only = rows.filter((r) => r.extra), listed = rows.filter((r) => !r.extra);
        const about = off ? offAbout() : register ? `<details class="rm-refs"><summary>자료 연결 상태</summary>
            <p class="rm-small">${GEM}의 전통형 ${listed.length}곳 중 ${listed.filter((r) => r.reg).length}곳을 해양청 기록과 이름 또는 발견 시추공 번호로 연결했습니다. 연결하지 못한 곳: ${rows.filter((r) => !r.reg).map((r) => `<button type="button" class="rm-link" data-field-pick="${esc(r.id)}">${esc(r.label)}</button>`).join(', ') || '없음'}.</p>
            <p class="rm-small">${GEM}에 없는 ${only.length}곳은 해양청 자료만으로 더했습니다(${Object.entries(STAGES).map(([k, [l]]) => [l, only.filter((r) => r.stage === k).length]).filter(([, n]) => n).map(([l, n]) => `${l} ${n}`).join(', ')}). 이미 생산이 끝난 곳이 많습니다.</p></details>` : '<p class="rm-small">해양청 자료를 불러오지 못해 Global Energy Monitor 값만 표시합니다.</p>';
        return `<h3>${COUNTRIES[iso].title}</h3>
            <div class="rm-field-pickers">
            <div class="rm-field-seg" role="group" aria-label="나라">${Object.entries(COUNTRIES).map(([k, c]) => `<button type="button" class="ec-filter" data-field-open="${k}" aria-pressed="${k === iso}">${c.name}</button>`).join('')}</div>
            ${settings.length > 2 ? `<div class="rm-field-seg" role="group" aria-label="육상과 해상">${settings.map((w) => `<button type="button" class="ec-filter" data-field-where="${w}" aria-pressed="${w === where}">${WHERE[w]} ${rows.filter((r) => w === 'all' || r.location.setting === w).length}</button>`).join('')}</div>` : ''}
            ${off && kinds.length > 1 ? `<div class="rm-field-seg" role="group" aria-label="생산 유형">${['all', ...kinds].map((k) => `<button type="button" class="ec-filter" data-field-kind="${k}" aria-pressed="${k === kind}">${k === 'all' ? '모든 유형' : KIND[k]} ${rows.filter((r) => k === 'all' || kindOf(r) === k).length}</button>`).join('')}</div>` : ''}</div>
            <div class="rm-stages" role="group" aria-label="사업 단계">
                ${off ? '' : `<button type="button" data-area-open="NOR"><span>탐사 시추</span><b>${wells.length}</b><small>2026년 시추공</small></button>`}
                ${Object.entries(STAGES).filter(([k]) => k !== 'unknown' || rows.some((r) => r.stage === k)).map(([k, [l]]) => `<button type="button" data-field-stage="${k}" aria-pressed="${k === stage}"><span>${dot(k)}${l}</span><b>${count(k)}</b><small>유·가스전</small></button>`).join('')}</div>
            ${f ? detail(f) : listHtml()}
            ${f ? '' : about}
            ${off ? offSource() : `<p class="rm-small rm-dim">유·가스전 ${rows.filter((r) => !r.extra).length}곳의 목록, 유형, 지분, 위치${register ? '' : ', 연도, 생산량, 매장량'}는 <a href="https://globalenergymonitor.org/projects/global-oil-gas-extraction-tracker" target="_blank" rel="noopener noreferrer">Global Energy Monitor</a> 2026년 3월판(CC BY 4.0)입니다. ${register ? `단계, 연도, 생산량, 매장량과 탐사 시추는 노르웨이 해양청 <a href="https://factpages.sodir.no/" target="_blank" rel="noopener noreferrer">FactPages</a> 자료를 가공했습니다. ${only.length}곳은 해양청에만 있어 목록과 위치도 해양청 자료입니다. 이용 조건은 <a href="https://data.norge.no/nlod/en" target="_blank" rel="noopener noreferrer">NLOD</a>입니다. <span lang="en">${esc(register.source.attribution)}</span>` : '탐사 시추는 노르웨이 해양청 공개 자료(NLOD)를 가공했습니다.'} 시추공과 유·가스전은 세는 단위가 달라 더할 수 없습니다.</p>`}`;
    };
    const layer = (h) => {
        const shown = (rows || []).filter(seen);
        return new h.ScatterplotLayer({
            id: 'rm-study-fields', data: shown, pickable: true, radiusUnits: 'pixels', lineWidthUnits: 'pixels', stroked: true,
            getPosition: (f) => [f.location.lon, f.location.lat],
            getRadius: (f) => (f.id === picked ? 10 : f.stage === stage ? 6 : 3.5),
            getFillColor: (f) => [...STAGES[f.stage][1], f.stage === stage || f.id === picked ? 255 : 110],
            getLineColor: [245, 250, 252], getLineWidth: (f) => (f.stage === stage || f.id === picked ? 1.4 : 0),
            updateTriggers: { getRadius: [picked, stage], getFillColor: [picked, stage], getLineWidth: [picked, stage] },
        });
    };
    const change = (t) => { if (!t.matches('[data-field-sort]')) return false; sort = t.value; limit = PAGE; return true; };
    window.ResourceFields = {
        load, install, open, country: () => iso, countries: Object.keys(COUNTRIES), ready: (country = 'NOR') => !!sets[country], active: () => active, toggle: (v) => { active = v; if (!v) picked = ''; },
        basisLabel: (b) => BASIS[b], bounds, panel, legend, layer, change, current, pick, setStage, stage: () => stage, setWhere, setKind, more, unpick: () => { picked = ''; },
        tooltip: (f) => `<div class="tooltip-title">${esc(f.label)}</div><div class="tooltip-stat"><span>${STAGES[f.stage][0]}</span><span>${foundIn(f) ? `발견 ${foundIn(f)}년` : '발견 연도 미확인'}</span></div>`,
    };
})();
