import { escapeHtml } from '../../ui.js';
import { card, orgBox, noteLine } from './org-chart.js?v=4';
import { usaPoliticsInstitutionSlot, usaPoliticsNewsButton, usaPoliticsPersonSlot } from './usa-politics-news.js?v=usgeo9';
import { usaPresidentVoiceSlot } from './usa-president-voice.js?v=1';

// The EOP org chart (대통령 → 비서실 → 위원회 → 실·국) is institutional
// structure, not a synced dataset: which councils and offices exist changes
// with statute and executive order, not with today's roster. So the boxes are
// editorial content kept in public/data/elections_us_eop_v1.json -- editable
// without touching code, the way docs/ui-screens.md already says 제도 설명 is
// handled -- and only the *people* come from executive_live.
//
// Data contract (all optional; add to countries[USA].executive_live):
//
//   "eop_councils":      [{ "abbr": "NEC", "head_title_ko": "위원장",
//                           "name_en": "...", "name_ko": "", "party_abbr": "",
//                           "status": "", "note_ko": "" }, ...]
//   "special_assistants":[{ "domain": "economy", "title_ko": "국가경제 보좌관",
//                           "name_en": "...", "status": "" }, ...]
//   "eop_offices":       [{ "abbr": "OMB", "head_title_ko": "국장",
//                           "name_en": "...", "status": "" }, ...]
//
// `name_ko`/`name_en` are always the *person*; an entry the scaffold doesn't
// know yet names its own box with `org_ko`/`org_en` (and a 보좌관 with
// `domain_ko`). Councils/offices join the scaffold by `abbr`, special
// assistants by `domain`. An entry with no match is listed after the
// scaffold rather than dropped, so a newly created office shows up without a
// code change. A scaffold box with no person renders "명단 수집 예정" -- never
// a guess, and never read as "이 자리는 공석".

// prefillTitle keeps a prefilled box reading like a data-filled one
// ("역할 이름"); the source row's own label is often long and repeats the box
// it now sits in ("국가안보보좌관 (NSC 실무 책임)" inside the NSC box).
//
// These are the fallback copy of the chart. The live one is
// public/data/elections_us_eop_v1.json so the org skeleton can be edited
// without touching code; if that file is missing or unreadable the screen
// still draws from here rather than coming up empty.
let COUNCILS = [
    { abbr: 'NSC', ko: '국가안전보장회의', en: 'National Security Council', prefillCore: '국가안보보좌관 (NSC 실무 책임)', prefillTitle: '국가안보보좌관' },
    { abbr: 'NEC', ko: '국가경제위원회', en: 'National Economic Council' },
    { abbr: 'DPC', ko: '국내정책위원회', en: 'Domestic Policy Council' },
    { abbr: 'CEA', ko: '경제자문위원회', en: 'Council of Economic Advisers' },
    { abbr: 'CEQ', ko: '환경위원회', en: 'Council on Environmental Quality' },
    { abbr: 'USTR', ko: '미국무역대표부', en: 'Office of the U.S. Trade Representative', prefillCabinet: '미국무역대표', prefillTitle: '대표' },
];

// The user's brief: 보좌관이 많으면 주요 정책 영역만. These six are the
// domains they named, not a roster -- one line each, filled from data.
let ADVISOR_DOMAINS = [
    { domain: 'security', ko: '안보' },
    { domain: 'economy', ko: '경제' },
    { domain: 'politics', ko: '정치' },
    { domain: 'industry', ko: '산업·통상' },
    { domain: 'military', ko: '군사' },
    { domain: 'economic_security', ko: '경제안보' },
];

let OFFICES = [
    { abbr: 'OMB', ko: '예산관리국', en: 'Office of Management and Budget', prefillCabinet: '관리예산처장', prefillTitle: '국장' },
    { abbr: 'OSTP', ko: '과학기술정책국', en: 'Office of Science and Technology Policy' },
    { abbr: 'ONDCP', ko: '국가마약통제국', en: 'Office of National Drug Control Policy' },
    { abbr: 'OA', ko: '행정국', en: 'Office of Administration' },
    { abbr: 'WHMO', ko: '백악관 군사실', en: 'White House Military Office' },
    { abbr: 'PIAB', ko: '대통령 정보자문위원회', en: "President's Intelligence Advisory Board" },
    { abbr: 'PCLOB', ko: '사생활·시민자유 감독위원회', en: 'Privacy and Civil Liberties Oversight Board' },
];

// Only replaces a list the file actually carries, so a partial or malformed
// file degrades box by box instead of blanking the screen.
export const applyEopChart = (chart) => {
    if (Array.isArray(chart?.councils) && chart.councils.length) COUNCILS = chart.councils;
    if (Array.isArray(chart?.advisor_domains) && chart.advisor_domains.length) ADVISOR_DOMAINS = chart.advisor_domains;
    if (Array.isArray(chart?.offices) && chart.offices.length) OFFICES = chart.offices;
};

const partyKo = (abbr) => ({ GOP: '공화당', DEM: '민주당', IND: '무소속' }[abbr] || abbr || '');

// executive_live.white_house (usa_eop.json -> tier12_executives.json) is keyed
// and shaped for its own consumers -- councils carry the head under whichever
// of staff_director/director/advisor/executive_director the body actually
// uses, and office/assistant rows are keyed by `id`, not the `abbr` this
// scaffold joins on. This turns that shape into the {abbr, head_title_ko,
// name_en, note_ko} rows scaffoldRows()/orgBox() already know how to draw,
// rather than teaching the scaffold two data shapes.
const councilHead = (council) => council.staff_director || council.director
    || council.advisor || council.executive_director || null;

const whCouncilRows = (whiteHouse) => (whiteHouse?.councils || []).map((council) => {
    const head = councilHead(council);
    return {
        abbr: String(council.id || '').toUpperCase(),
        // org_ko only matters for a council the scaffold doesn't already have a
        // box for (HSC/NEDC today) -- scaffoldRows() ignores it for a matched
        // abbr and uses the scaffold's own ko/en instead.
        org_ko: council.name_ko || null,
        org_en: council.name_en || null,
        head_title_ko: head?.office_ko || '',
        name_en: head?.name_en || null,
        official_url: head?.official_url || null,
        note_ko: council.note_ko || null,
    };
});

const whOfficeRows = (whiteHouse) => (whiteHouse?.eop_office_heads || []).map((office) => ({
    abbr: String(office.id || '').toUpperCase(),
    head_title_ko: office.office_ko || '',
    name_en: office.name_en || null,
    official_url: office.official_url || null,
    status: office.status || null,
    note_ko: office.note_ko || null,
}));

// Partitions the combined council+office rows by which scaffold actually
// declares that abbr, instead of feeding the same list to both scaffoldRows()
// calls -- each call treats everything it doesn't recognise as an "extra" box
// for its own section, so an unpartitioned list would draw every row twice.
const partitionByScaffold = (rows, scaffold) => {
    const abbrs = new Set(scaffold.map((box) => box.abbr));
    const matched = [];
    const rest = [];
    rows.forEach((row) => (abbrs.has(row.abbr) ? matched : rest).push(row));
    return [matched, rest];
};

// wh_counsel/press_secretary/communications_director are real West Wing
// offices with no council or EOP-office box in the scaffold at all (nsa/
// nec_director/dpc_director/homeland_security_advisor duplicate the council
// heads above and are dropped here to avoid showing the same person twice).
// Synthetic abbrs that can't collide with a real scaffold box route them
// through scaffoldRows()'s own "extra" path.
const WH_STAFF_ORG_KO = {
    wh_counsel: '법률고문실',
    press_secretary: '대변인실',
    communications_director: '홍보실',
};
const whStaffExtraRows = (whiteHouse) => {
    const assistants = (whiteHouse?.assistants_to_the_president || [])
        .filter((row) => WH_STAFF_ORG_KO[row.id])
        .map((row, index) => ({
            abbr: `WH_STAFF_${index}`,
            scope_key: row.id.toUpperCase(),
            org_ko: WH_STAFF_ORG_KO[row.id],
            head_title_ko: row.office_ko || '',
            name_en: row.name_en || null,
            official_url: row.official_url || null,
            note_ko: row.note_ko || null,
            ...(row.status === '공석' ? { display_person: '공석', vacant: true } : { status: row.status || null }),
        }));
    const deputies = (whiteHouse?.deputy_chiefs_of_staff || []).map((row, index) => ({
        abbr: `WH_DCOS_${index}`,
        scope_key: 'DEPUTY_CHIEF',
        org_ko: row.office_ko || '부비서실장',
        name_en: row.name_en || null,
        official_url: row.official_url || null,
        status: row.status || null,
        note_ko: row.note_ko || null,
    }));
    return [...assistants, ...deputies];
};

// The chart components escape this label and link it using the official URL.
const personText = (row) => {
    if (!row) return '';
    const name = row.name_ko || row.name_en;
    if (!name) return '';
    return [name, partyKo(row.party_abbr), row.status].filter(Boolean).join(' · ');
};

// Exact-string prefill against rows the pipeline already publishes. A wording
// change in the source breaks the match into "명단 수집 예정" rather than into
// the wrong person, which is the failure mode worth having.
const findBy = (rows, key, value) => (rows || []).find((row) => row[key] === value) || null;

const scaffoldRows = (scaffold, supplied, live, consumed) => {
    const byAbbr = new Map((supplied || []).map((row) => [row.abbr, row]));
    const rows = scaffold.map((box) => {
        const data = byAbbr.get(box.abbr);
        byAbbr.delete(box.abbr);
        // office_status rows (whOfficeStatusRows) carry display_person already
        // formatted for their display type ("공석"/"미확인 (공석 아님)"/name) --
        // personText() only knows how to format an actual person, so it would
        // return '' for those and fall through to "명단 수집 예정", collapsing
        // "confirmed vacant" and "we haven't found the page yet" into the same
        // text. Use display_person first when the row supplies one.
        let personName = data?.name_en;
        let person = data?.display_person ?? personText(data);
        let personUrl = data?.official_url || null;
        let title = data?.head_title_ko || '';
        if (!person && box.prefillCore) {
            const core = findBy(live.core, 'office_ko', box.prefillCore);
            if (core) { personName = core.name_en; person = personText(core); personUrl = core.official_url || null; title = title || box.prefillTitle; consumed.add(box.prefillCore); }
        }
        if (!person && box.prefillCabinet) {
            const seat = findBy(live.cabinet, 'portfolio_ko', box.prefillCabinet);
            if (seat) { personName = seat.name_en; person = personText(seat); personUrl = seat.official_url || null; title = title || box.prefillTitle; consumed.add(box.prefillCabinet); }
        }
        return orgBox({
            abbr: box.abbr, ko: box.ko, en: box.en, title, person, personUrl, vacant: data?.vacant === true, note: data?.note_ko,
            action: usaPoliticsInstitutionSlot({ office: box.abbr }) + usaPoliticsPersonSlot(personName),
        });
    });
    // Anything the data carries that the scaffold doesn't know about yet.
    const extra = [...byAbbr.values()].map((row) => orgBox({
        abbr: row.abbr,
        ko: row.org_ko || row.abbr,
        en: row.org_en || '',
        title: row.head_title_ko,
        person: row.display_person ?? personText(row),
        personUrl: row.official_url || null,
        vacant: row.vacant === true,
        note: row.note_ko,
        action: usaPoliticsInstitutionSlot({ office: row.scope_key || row.abbr }) + usaPoliticsPersonSlot(row.name_en),
    }));
    return [...rows, ...extra].join('');
};

// white_house.office_status (usa_wh_office_status_v1) answers a narrower
// question than "who holds this seat": whether an empty-looking box is
// confirmed vacant, or just not yet officially findable. Only PCLOB chair
// is display:"show_vacant" today -- pclob.gov's own board page says so.
// Everything else that has no confirmed name is "unconfirmed_not_vacant":
// WHO's payroll doesn't cover it, or the office's own About page doesn't
// name a head, but the White House has never declared the seat empty.
// Conflating "we don't have it" with "vacant" would assert a fact the
// source doesn't -- that's why this has its own display string per office
// rather than reusing orgBox()'s generic "명단 수집 예정" for both.
const OFFICE_STATUS_TITLE = {
    cea: '의장', ceq: '의장', ondcp: '국장', whmo: '실장', piab: '의장', pclob_chair: '의장',
};
const OFFICE_STATUS_ABBR = {
    cea: 'CEA', ceq: 'CEQ', ondcp: 'ONDCP', whmo: 'WHMO', piab: 'PIAB', pclob_chair: 'PCLOB',
};
const officeStatusPerson = (office) => {
    if (office.display === 'show_vacant') return office.ui_ko || '공석';
    if (office.display === 'unconfirmed_not_vacant') return office.ui_ko || '미확인 (공석 아님)';
    if (office.display === 'show_name_with_as_of') {
        return [office.name_en, office.as_of ? `${office.as_of} 임명` : ''].filter(Boolean).join(' · ');
    }
    return office.name_en || '';
};
const whOfficeStatusRows = (whiteHouse) => (whiteHouse?.office_status?.offices || [])
    .filter((office) => OFFICE_STATUS_ABBR[office.id])
    .map((office) => ({
        abbr: OFFICE_STATUS_ABBR[office.id],
        head_title_ko: OFFICE_STATUS_TITLE[office.id] || '',
        display_person: officeStatusPerson(office),
        vacant: office.vacant === true,
        official_url: office.source_url || null,
        note_ko: office.note_ko || null,
    }));

// white_house.topical_advisors (usa_wh_topical_advisors_v1) is a separate,
// flatter WHO-payroll extract from the curated ADVISOR_DOMAINS scaffold above:
// no fixed six domains, no single person per box -- some domains carry up to
// three names (신앙, 무역·제조). Grouped by domain_ko into one card per topic,
// reusing card()'s existing escaping/grid rather than a new box shape.
// office_en is the payroll title verbatim, never translated or guessed.
// unscoped_senior_advisors deliberately never enters this map -- the handoff
// doc requires it stay out of the topical roster, not folded in as "기타".
const executiveNewsAction = (rows) => {
    if (rows.some((row) => row.domain === 'faith')) {
        return usaPoliticsNewsButton('종교·신앙 뉴스', { topic: 'religion' });
    }
    return rows.map((row) => usaPoliticsPersonSlot(row.name_en)).join('');
};

const topicalAdvisorRows = (topical) => {
    const byDomain = new Map();
    (topical?.members || []).forEach((row) => {
        const key = row.domain_ko || row.domain || '기타';
        if (!byDomain.has(key)) byDomain.set(key, []);
        byDomain.get(key).push(row);
    });
    return [...byDomain.entries()].map(([domainKo, rows]) => card(
        domainKo,
        rows.map((row) => row.name_en || '불명').join(' · '),
        rows.map((row) => row.office_en || '').filter(Boolean).join(' · '),
        null, executiveNewsAction(rows),
    )).join('');
};

const advisorRows = (supplied) => {
    const byDomain = new Map((supplied || []).map((row) => [row.domain, row]));
    const rows = ADVISOR_DOMAINS.map((box) => {
        const data = byDomain.get(box.domain);
        byDomain.delete(box.domain);
        return orgBox({ ko: box.ko, en: '', title: data?.title_ko, person: personText(data), personUrl: data?.official_url || null, note: data?.note_ko });
    });
    const extra = [...byDomain.values()].map((row) => orgBox({
        ko: row.domain_ko || row.domain || '기타',
        title: row.title_ko,
        person: personText(row),
        personUrl: row.official_url || null,
        note: row.note_ko,
    }));
    return [...rows, ...extra].join('');
};

export const usaExecutive = (country) => {
    const live = country.executive_live;
    if (!live) return null;
    const consumed = new Set();

    // Councils and offices are rendered first so their prefill claims the
    // core/cabinet rows before tier 1 and the cabinet list draw the rest --
    // otherwise the NSC adviser and the OMB director appear twice.
    const whiteHouse = live.white_house;
    const [whCouncilMatches, whCouncilLeftover] = partitionByScaffold(whCouncilRows(whiteHouse), COUNCILS);
    const [whOfficeMatches] = partitionByScaffold(whOfficeRows(whiteHouse), OFFICES);
    const [officeStatusCouncilRows, officeStatusOfficeRows] = partitionByScaffold(whOfficeStatusRows(whiteHouse), COUNCILS);
    const councils = scaffoldRows(
        COUNCILS,
        [...(live.eop_councils || []), ...whCouncilMatches, ...whCouncilLeftover, ...officeStatusCouncilRows],
        live,
        consumed,
    );
    const offices = scaffoldRows(
        OFFICES,
        [...(live.eop_offices || []), ...whOfficeMatches, ...whStaffExtraRows(whiteHouse), ...officeStatusOfficeRows],
        live,
        consumed,
    );
    // topical_advisors (WHO payroll, 19 named people across 14 domains) is
    // what "대통령 특별보좌관" is meant to show -- special_assistants is the
    // older, still-unpopulated scaffold (6 fixed domains, always "명단 수집
    // 예정" today). Prefer topical when it's there; fall back to the scaffold
    // so this section still draws something if a future board drops topical.
    const topical = whiteHouse?.topical_advisors;
    const topicalCount = (topical?.members || []).length;
    const advisors = topicalCount ? topicalAdvisorRows(topical) : advisorRows(live.special_assistants);

    const coreRows = (live.core || []).filter((row) => !consumed.has(row.office_ko));
    const cabinet = (live.cabinet || []).filter((row) => !consumed.has(row.portfolio_ko));
    const sourceLabels = (live.sources || []).map((source) => [source.org, source.as_of ? `${source.as_of} 기준` : ''].filter(Boolean).join(' · '));
    // vp_chief_of_staff isn't in the OFFICE_STATUS_ABBR council/office map --
    // it's a core row (office_status.office_ko matches it exactly), not a box
    // in either scaffold, so it needs its own lookup rather than going through
    // whOfficeStatusRows()/scaffoldRows().
    const vpCosStatus = (whiteHouse?.office_status?.offices || []).find((office) => office.id === 'vp_chief_of_staff');

    return `
        <p class="section-title">1 · 대통령·부통령·비서실</p>
        <div class="elections-card-grid">
            ${coreRows.map((row) => {
        const person = personText(row) || (vpCosStatus && row.office_ko === vpCosStatus.office_ko ? officeStatusPerson(vpCosStatus) : '');
        return card(row.office_ko || '직책', person, '', row.official_url,
            usaPoliticsInstitutionSlot({ office: 'EXECUTIVE' }) + executiveNewsAction([row]));
    }).join('') || '<p class="elections-muted">확보된 공개 명부가 없습니다.</p>'}
        </div>
        ${usaPresidentVoiceSlot()}

        <p class="section-title">2 · 대통령 직속 위원회</p>
        <div class="elections-org-grid">${councils}</div>

        <p class="section-title">3 · 대통령 특별보좌관${topicalCount ? ` ${topicalCount}명` : ''}</p>
        <div class="${topicalCount ? 'elections-card-grid' : 'elections-org-grid'}">${advisors}</div>
        ${topicalCount
            ? `${topical.inclusion_ko ? noteLine(topical.inclusion_ko) : ''}
        ${topical.unscoped_senior_advisors?.length ? `<p class="elections-panel-note">담당 주제가 직함에 없는 Senior Advisor ${topical.unscoped_senior_advisors.length}명(위 명단과 별도, 담당 미기재): ${escapeHtml(topical.unscoped_senior_advisors.map((row) => row.name_en || '불명').join(', '))}</p>` : ''}
        ${topical.payroll_as_of ? `<p class="elections-panel-note">WHO 급여명부 기준일 ${escapeHtml(topical.payroll_as_of)}</p>` : ''}`
            : '<p class="elections-panel-note">주요 정책 영역만 둡니다. 전체 보좌관 명부는 범위 밖입니다.</p>'}

        <p class="section-title">4 · 실·국 (수석급)</p>
        <div class="elections-org-grid">${offices}</div>

        ${cabinet.length ? `<details class="elections-disclosure elections-cabinet-list">
            <summary>내각 ${cabinet.length}명 보기</summary>
            <div class="elections-card-grid usa-politics-cabinet-grid">${cabinet.map((row) => card(
                row.portfolio_ko || '직책', personText(row), '', row.official_url,
                usaPoliticsInstitutionSlot({ portfolio: row.portfolio_ko }) + usaPoliticsPersonSlot(row.name_en),
            )).join('')}</div>
        </details>` : ''}
        <p class="elections-panel-note">2~4단은 대통령실(EOP) 조직도 기준 골격입니다. 사람이 비어 있는 칸은 명단 미수집이며, 공석이라는 뜻이 아닙니다.</p>
        ${sourceLabels.length ? `<p class="elections-panel-note">공개 명부: ${escapeHtml(sourceLabels.join(' / '))}</p>` : ''}
        ${(whiteHouse?.missing || []).length ? `<p class="elections-panel-note">미확보: ${escapeHtml(whiteHouse.missing.join(', '))}</p>` : ''}
    `;
};
