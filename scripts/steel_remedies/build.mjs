// US anti-dumping / countervailing duty notices on steel, from the Federal
// Register (International Trade Administration), for the steel screens'
// 세계 통상규제 표. Read-only discovery: every row is an official notice title,
// date and link. No rate is read from or inferred for any notice -- rates for
// the cases that have been checked by hand live in the tariff simulator's
// catalogue (policy-simulator/antidumping-catalog.mjs).
//
//   node scripts/steel_remedies/build.mjs [--from 2023-01-01] [--out <path>]
//
// Output: New for anti/public/data/steel_trade_measures_v1.json
import { readFile, writeFile, rename } from 'node:fs/promises';
import { resolve, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '../..');
export const OUT = resolve(ROOT, 'New for anti/public/data/steel_trade_measures_v1.json');
export const PORTALS = resolve(HERE, 'portals.json');
const API = 'https://www.federalregister.gov/api/v1/documents.json';
const TERMS = ['steel', 'stainless', 'tubular'];

export function queryURL(term, from, page = 1) {
    const u = new URL(API);
    for (const [k, v] of Object.entries({
        'conditions[term]': term, 'conditions[agencies][]': 'international-trade-administration',
        'conditions[type][]': 'NOTICE', 'conditions[publication_date][gte]': from,
        per_page: '100', order: 'newest', page: String(page),
    })) u.searchParams.set(k, v);
    for (const f of ['document_number', 'publication_date', 'title', 'html_url']) u.searchParams.append('fields[]', f);
    return u.href;
}

// Federal Register country names -> the dashboard's Comtrade names (data.js
// M49_MAP), so the search card can match a route to a case.
const COUNTRY = [
    [/people'?s republic of china|^china$/i, 'China'], [/republic of korea|^korea$|south korea/i, 'South Korea'],
    [/taiwan/i, 'Taiwan'], [/viet ?nam/i, 'Vietnam'], [/t[uü]rkiye|turkey/i, 'Turkey'], [/^india$/i, 'India'],
    [/^japan$/i, 'Japan'], [/^mexico$|united mexican states/i, 'Mexico'], [/^brazil$/i, 'Brazil'],
    [/russian federation|^russia$/i, 'Russia'], [/^ukraine$/i, 'Ukraine'], [/^canada$/i, 'Canada'],
    [/^germany$/i, 'Germany'], [/^italy$/i, 'Italy'], [/^spain$/i, 'Spain'], [/^france$/i, 'France'],
    [/united kingdom/i, 'UK'], [/netherlands/i, 'Netherlands'], [/^austria$/i, 'Austria'], [/^belgium$/i, 'Belgium'],
    [/^sweden$/i, 'Sweden'], [/^finland$/i, 'Finland'], [/^poland$/i, 'Poland'], [/^indonesia$/i, 'Indonesia'],
    [/^malaysia$/i, 'Malaysia'], [/^thailand$/i, 'Thailand'], [/^philippines$/i, 'Philippines'],
    [/^south africa$/i, 'South Africa'], [/^australia$/i, 'Australia'], [/^argentina$/i, 'Argentina'],
    [/saudi arabia/i, 'Saudi Arabia'], [/united arab emirates/i, 'UAE'], [/^oman$/i, 'Oman'], [/^egypt$/i, 'Egypt'],
    [/^algeria$/i, 'Algeria'], [/^kazakhstan$/i, 'Kazakhstan'], [/^pakistan$/i, 'Pakistan'], [/^cambodia$/i, 'Cambodia'],
    [/^colombia$/i, 'Colombia'], [/^chile$/i, 'Chile'], [/^peru$/i, 'Peru'], [/^israel$/i, 'Israel'],
    [/^romania$/i, 'Romania'], [/czech/i, 'Czech Republic'], [/^slovakia$/i, 'Slovakia'], [/^hungary$/i, 'Hungary'],
    [/^greece$/i, 'Greece'], [/^portugal$/i, 'Portugal'], [/^switzerland$/i, 'Switzerland'], [/^norway$/i, 'Norway'],
    [/^belarus$/i, 'Belarus'], [/^bahrain$/i, 'Bahrain'], [/^qatar$/i, 'Qatar'], [/^kuwait$/i, 'Kuwait'],
    [/^sri lanka$/i, 'Sri Lanka'], [/^bangladesh$/i, 'Bangladesh'], [/^nigeria$/i, 'Nigeria'], [/^morocco$/i, 'Morocco'],
    [/dominican republic/i, 'Dominican Republic'], [/^ecuador$/i, 'Ecuador'], [/^venezuela$/i, 'Venezuela'],
];
export function countryName(raw) {
    const s = raw.trim().replace(/^the\s+/i, '').replace(/\s+/g, ' ');
    for (const [re, name] of COUNTRY) if (re.test(s)) return name;
    return s;
}

// Product wording -> steel screen key. Order matters: pipe before stainless
// (stainless pipe is HS 7304/7306, the pipe screen), stainless before flat.
const PRODUCT = [
    [/pipe|tube|tubular|octg|hollow/i, 'steel_pipe'],
    [/stainless/i, 'steel_stainless'],
    [/hot[- ]rolled/i, 'steel_hrc'],
    [/cold[- ]rolled/i, 'steel_crc'],
    [/corrosion[- ]resistant|galvani[sz]ed|tin ?mill|tin ?plate|coated|prepainted|pre-painted/i, 'steel_coated'],
    [/plate/i, 'steel_plate'],
    [/rebar|reinforcing bar|wire rod|steel bars?\b|steel rod/i, 'steel_long'],
    [/slab|billet|semi-finished/i, 'steel_semi'],
    [/scrap/i, 'steel_scrap'],
];
export function productKey(product) {
    for (const [re, key] of PRODUCT) if (re.test(product)) return key;
    return 'steel';
}

// Results first: "Preliminary Results and Rescission, In Part" is a results
// notice that also drops some companies, not a rescinded review.
const STAGES = [
    [/preliminary results/i, 'review_preliminary', '연례재심 예비결과'],
    [/final results/i, 'review_final', '연례재심 최종결과'],
    [/rescission/i, 'rescission', '재심 철회'],
    [/revocation|revoked/i, 'revocation', '명령 철회'],
    [/continuation/i, 'continuation', '일몰재심 후 존속'],
    [/sunset|five-year/i, 'sunset', '일몰재심'],
    [/circumvention/i, 'circumvention', '우회 조사·판정'],
    [/scope ruling|scope inquir/i, 'scope', '범위 판정'],
    [/changed circumstances/i, 'changed_circumstances', '사정변경재심'],
    [/new shipper/i, 'new_shipper', '신규수출자 재심'],
    [/initiation of (?:less[- ]than[- ]fair[- ]value|countervailing duty) investigations?/i, 'investigation_initiation', '신규 조사 개시'],
    [/preliminary (?:affirmative |negative )?(?:[a-z-]+ ){0,3}determination/i, 'investigation_preliminary', '조사 예비판정'],
    [/final (?:affirmative |negative )?(?:[a-z-]+ ){0,3}determination/i, 'investigation_final', '조사 최종판정'],
    [/(?:antidumping|countervailing)(?: and countervailing)? duty orders?\b(?!.*review)/i, 'order', '부과 명령'],
];
export function stageOf(action) {
    for (const [re, id, ko] of STAGES) if (re.test(action)) return { id, ko };
    return { id: 'other', ko: '기타 공고' };
}

/** One FR notice title -> { product, countries[], duty, stage } or null for
 *  omnibus notices that name no product ("Initiation of ... Reviews"). */
export function parseTitle(title) {
    const t = String(title || '').replace(/\s+/g, ' ').trim();
    const colon = t.indexOf(': ');
    if (colon < 0) return null;
    const subject = t.slice(0, colon), action = t.slice(colon + 2);
    const m = subject.match(/^(.*)\s+from\s+(.+)$/i);
    if (!m) return null;
    const product = m[1].trim();
    if (!/steel|stainless|tubular|pipe|tube/i.test(product)) return null;
    const countries = m[2].replace(/,?\s+and\s+/gi, ', ').split(/,\s*/).map((c) => c.trim()).filter(Boolean).map(countryName);
    const ad = /antidumping|less[- ]than[- ]fair[- ]value/i.test(action), cvd = /countervailing/i.test(action);
    const duty = ad && cvd ? 'AD/CVD' : cvd ? 'CVD' : ad ? 'AD' : null;
    if (!duty) return null;
    return { product, key: productKey(product), countries, duty, stage: stageOf(action) };
}

export function validNotice(d) {
    return /^\d{4}-\d{5}$/.test(d?.document_number || '') && /^\d{4}-\d{2}-\d{2}$/.test(d?.publication_date || '')
        && typeof d?.title === 'string' && d.title.trim();
}

/** Notices -> cases: one row per product × country × duty, newest notice first. */
export function buildCases(notices) {
    const cases = new Map();
    for (const d of notices) {
        if (!validNotice(d)) continue;
        const p = parseTitle(d.title);
        if (!p) continue;
        const notice = {
            date: d.publication_date, stage: p.stage.id, stage_ko: p.stage.ko, title: d.title.trim(),
            document_number: d.document_number,
            url: `https://www.federalregister.gov/d/${d.document_number}`,
        };
        for (const country of p.countries) {
            const id = `${p.product.toLowerCase()}|${country}|${p.duty}`;
            const c = cases.get(id) || { product_en: p.product, key: p.key, country, duty: p.duty, notices: [] };
            if (!c.notices.some((n) => n.document_number === notice.document_number)) c.notices.push(notice);
            cases.set(id, c);
        }
    }
    const out = [...cases.values()].map((c) => {
        c.notices.sort((a, b) => b.date.localeCompare(a.date) || b.document_number.localeCompare(a.document_number));
        const latest = c.notices[0];
        return {
            ...c, latest, notice_count: c.notices.length, notices: c.notices.slice(0, 5),
            // Revoked orders and terminated investigations are not in force.
            in_force: !['revocation'].includes(latest.stage),
        };
    });
    return out.sort((a, b) => b.latest.date.localeCompare(a.latest.date));
}

// ---- EU: TRON (DG TRADE trade defence investigations) --------------------
// The TRON page renders from this JSON endpoint (found by feed_probe's render
// mode, 2026-12-11). Ongoing investigations only -- TRON has no public JSON
// for measures in force.
export const TRON_API = 'https://tron.trade.ec.europa.eu/investigations/api/eucase/list/ongoing';
const TRON_STEEL = /steel|stainless|iron|tube|pipe|wire rod|rebar|reinforcing|plate|coil|hot[- ]rolled|cold[- ]rolled|galvani|tinplate|tin mill|organic coated|seamless|welded|billet|slab|scrap|sections?\b|beams?\b|fittings/i;
const TRON_NOT_STEEL = /alumin|copper|glass|plastic|paper|polyester|fibre|fiber|yarn/i;
const TRON_TYPE = [
    [/initial/i, 'investigation_initiation', '신규 조사'],
    [/expiry/i, 'sunset', '일몰재심'],
    [/interim/i, 'interim_review', '중간재심'],
    [/accelerated|new export/i, 'new_shipper', '신속·신규수출자 재심'],
    [/refund/i, 'refund', '관세 환급 조사'],
    [/circumvention/i, 'circumvention', '우회 조사'],
    [/absorption/i, 'absorption', '관세흡수 조사'],
    [/safeguard/i, 'safeguard', '세이프가드 조사'],
];
// AD/AS/SAFE case numbers say the instrument; a review (R…) of an existing
// measure does not, so it is shown as a review rather than guessed.
export function tronDuty(caseNumber, caseType) {
    if (/^AS|anti-subsidy/i.test(`${caseNumber} ${caseType}`)) return 'CVD';
    if (/^SAFE|safeguard/i.test(`${caseNumber} ${caseType}`)) return 'SG';
    if (/^AD/i.test(String(caseNumber))) return 'AD';
    return 'REVIEW';
}
export function tronCases(list) {
    const out = [];
    for (const c of Array.isArray(list) ? list : []) {
        const name = String(c?.shortName || '').trim();
        if (!name || !TRON_STEEL.test(name) || TRON_NOT_STEEL.test(name) || !Number.isFinite(c.initDate)) continue;
        const [, id, ko] = TRON_TYPE.find(([re]) => re.test(c.caseType || '')) || [null, 'other', String(c.caseType || '기타')];
        const date = new Date(c.initDate).toISOString().slice(0, 10);
        const countries = (c.caseCountries || []).map((x) => countryName(String(x.countryName || ''))).filter(Boolean);
        const notice = { date, stage: id, stage_ko: `${ko} 진행 중`, title: `${c.caseNumber} ${name} (${c.caseType})`,
            document_number: String(c.caseNumber), url: `https://tron.trade.ec.europa.eu/investigations/case-view?caseId=${c.id}` };
        for (const raw of countries.length ? countries : ['Erga Omnes']) {
            const country = /erga omnes/i.test(raw) ? '전 원산지' : raw;
            const dup = out.find((o) => o.product_en === name && o.country === country && o.latest.date === date && o.latest.stage === id);
            if (dup) continue;
            out.push({ jurisdiction: 'EU', product_en: name, key: productKey(name), country, duty: tronDuty(c.caseNumber, c.caseType),
                notices: [notice], latest: notice, notice_count: 1, in_force: true });
        }
    }
    return out.sort((a, b) => b.latest.date.localeCompare(a.latest.date));
}

async function fetchTron(fetchImpl) {
    const res = await fetchImpl(TRON_API, { headers: { Accept: 'application/json', 'User-Agent': 'ChokeMonitor-SteelRemedies/1.0' }, signal: AbortSignal.timeout(30000) });
    if (!res.ok) throw new Error(`TRON HTTP ${res.status}`);
    return tronCases(await res.json());
}

async function fetchAll(term, from, fetchImpl, maxPages) {
    const rows = [];
    for (let page = 1; page <= maxPages; page++) {
        const res = await fetchImpl(queryURL(term, from, page), {
            headers: { Accept: 'application/json', 'User-Agent': 'ChokeMonitor-SteelRemedies/1.0' },
            signal: AbortSignal.timeout(30000),
        });
        if (!res.ok) throw new Error(`Federal Register HTTP ${res.status} (${term} p${page})`);
        const doc = await res.json();
        rows.push(...(doc.results || []));
        if (!doc.total_pages || page >= doc.total_pages) break;
        await new Promise((r) => setTimeout(r, 1200));
    }
    return rows;
}

export async function build({ from = '2023-01-01', fetchImpl = fetch, now = () => new Date().toISOString(), maxPages = 15, ktc = null, previous = null } = {}) {
    const seen = new Map();
    for (const term of TERMS) {
        for (const d of await fetchAll(term, from, fetchImpl, maxPages)) seen.set(d.document_number, d);
    }
    const portals = JSON.parse(await readFile(PORTALS, 'utf8'));
    const cases = buildCases([...seen.values()]).map((c) => ({ jurisdiction: 'US', ...c }));
    let eu = [], euError = null;
    try { eu = await fetchTron(fetchImpl); } catch (e) { euError = String(e.message || e).slice(0, 200); }
    // Korea (KTC) comes from ktc.mjs's browser run; a week it fails keeps the
    // last snapshot's Korean rows rather than dropping them from the table.
    let kr = ktc?.cases?.length ? ktc.cases : null;
    let krSource = { name: ktc?.source?.name || '무역위원회 무역구제조사', url: ktc?.source?.url || 'https://www.ktc.go.kr/main.do', log: ktc?.log || null };
    if (!kr) {
        kr = (previous?.cases || []).filter((c) => c.jurisdiction === 'KR');
        krSource = { ...(previous?.kr_source || krSource), carried_over: true };
    }
    krSource.case_count = kr.length;
    return {
        schema_version: 1,
        generated_at: now(),
        source: {
            name: 'Federal Register (U.S. Department of Commerce, International Trade Administration)',
            api: API, terms: TERMS, from,
            note_ko: '미국 상무부 ITA의 철강 반덤핑·상계관세 공고 제목·일자·원문 링크입니다. 세율은 공고마다 업체별로 달라 이 표에 싣지 않습니다.',
        },
        notice_count: seen.size,
        case_count: cases.length + eu.length + kr.length,
        eu_source: { name: 'EU TRON (DG TRADE trade defence investigations, ongoing)', api: TRON_API, case_count: eu.length, error: euError },
        kr_source: krSource,
        cases: [...cases, ...eu, ...kr],
        portals: portals.portals,
        measures: portals.measures,
    };
}

async function main() {
    const args = process.argv.slice(2);
    const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
    const out = opt('--out', OUT);
    const read = async (path) => { try { return JSON.parse(await readFile(path, 'utf8')); } catch { return null; } };
    const doc = await build({ from: opt('--from', '2023-01-01'), ktc: opt('--ktc') ? await read(opt('--ktc')) : null, previous: await read(out) });
    if (!doc.case_count) throw new Error('No steel cases parsed -- refusing to overwrite the snapshot');
    await writeFile(`${out}.tmp`, JSON.stringify(doc, null, 1) + '\n');
    await rename(`${out}.tmp`, out);
    console.log(`steel remedies: ${doc.notice_count} notices -> ${doc.case_count} cases -> ${out}`);
    const byKey = {};
    for (const c of doc.cases) byKey[c.key] = (byKey[c.key] || 0) + 1;
    console.log(JSON.stringify(byKey));
    for (const c of doc.cases.slice(0, 15)) console.log(`${c.latest.date} ${c.duty} ${c.country} | ${c.product_en} | ${c.latest.stage_ko}`);
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
    main().catch((e) => { console.error(e); process.exit(1); });
}
