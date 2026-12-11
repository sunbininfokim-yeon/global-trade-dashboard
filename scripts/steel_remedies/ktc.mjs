// Korea Trade Commission (무역위원회) trade-remedy investigations, read with a
// real browser. KTC's menus are JS form posts (goMenu(id) -> menuMap -> POST),
// so there is no URL to fetch: this opens the homepage in the Actions
// runner's Chrome, clicks 「무역구제조사 진행」 / 「무역구제조사 종결」 and reads
// the rendered tables (found by tools/ops/feed_probe.py render_js, 2026-12-11).
//
//   node scripts/steel_remedies/ktc.mjs --out /tmp/ktc.json
//
// Needs playwright-core and Chrome (preinstalled on ubuntu-latest runners).
import { writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';

const HOME = 'https://www.ktc.go.kr/main.do';
const MENUS = [['무역구제조사진행', 'ongoing'], ['무역구제조사종결', 'closed']];

const STEEL = /강관|강판|형강|봉강|선재|철근|스테인리스|스테인레스|강재|철강|석도|아연도금|냉연|열연|냉간압연|열간압연|표면처리|후판|빌릿|슬래브|강선|와이어로프|스크랩|철\s?스크랩|STS/;
const NOT_STEEL = /동관|알루미늄|구리|폴리|수지|필름|섬유/;

// Korean country names in 조사건명 -> the dashboard's names (data.js M49_MAP).
const KO_COUNTRY = {
    중국: 'China', 일본: 'Japan', 대만: 'Taiwan', 베트남: 'Vietnam', 인도: 'India', 인도네시아: 'Indonesia',
    태국: 'Thailand', 미국: 'USA', 러시아: 'Russia', 말레이시아: 'Malaysia', 싱가포르: 'Singapore',
    아랍에미리트연합: 'UAE', 아랍에미리트: 'UAE', 사우디아라비아: 'Saudi Arabia', 브라질: 'Brazil', 터키: 'Turkey',
    튀르키예: 'Turkey', 우크라이나: 'Ukraine', 카자흐스탄: 'Kazakhstan', 독일: 'Germany', 이탈리아: 'Italy',
    스페인: 'Spain', 프랑스: 'France', 영국: 'UK', 필리핀: 'Philippines', 호주: 'Australia', 유럽연합: 'EU', 유럽: 'EU',
};

/** "중국, 미국, 말레이시아산 …" -> ['China', 'USA', 'Malaysia'] */
export function countriesOf(title) {
    const m = String(title).match(/^(.+?)산[\s(]/);
    if (!m) return [];
    return m[1].split(/,\s*|\s*및\s*/).map((s) => s.trim()).filter(Boolean).map((k) => KO_COUNTRY[k] || k);
}

const KEY_RULES = [
    [/강관|파이프|튜브/, 'steel_pipe'],
    [/스테인리스|스테인레스|STS/, 'steel_stainless'],
    [/석도|아연|도금|컬러강판|칼라강판|표면처리/, 'steel_coated'],
    [/후판/, 'steel_plate'],
    [/열연|열간압연/, 'steel_hrc'],
    [/냉연|냉간압연/, 'steel_crc'],
    [/철근|선재|봉강/, 'steel_long'],
    [/빌릿|슬래브/, 'steel_semi'],
    [/스크랩/, 'steel_scrap'],
];
export const ktcKey = (text) => (KEY_RULES.find(([re]) => re.test(text)) || [null, 'steel'])[1];

function stageOf(title, status, menu) {
    if (/종료재심|재심사/.test(title)) return ['sunset', menu === 'closed' ? `종료재심 ${status || '종결'}` : '종료재심 진행 중'];
    if (menu === 'closed') return ['investigation_final', status || '조사 종결'];
    return ['investigation_initiation', status ? `조사 ${status.replace(/^조사/, '')}`.replace('조사 실행', '조사 진행 중') : '조사 진행 중'];
}

/** Rendered table rows [건명, 번호, 품명, 개시일, 단계] -> steel cases (KR). */
export function ktcCases(rows, menu = 'ongoing', listUrl = HOME) {
    const out = [];
    for (const r of rows || []) {
        const [title, number, product, start, status] = (r || []).map((c) => String(c || '').replace(/\s+/g, ' ').trim());
        if (!title || !/^\d{4}\.\d{2}\.\d{2}$/.test(start || '')) continue;
        const text = `${title} ${product}`;
        if (!STEEL.test(text) || NOT_STEEL.test(product || title)) continue;
        const [stage, stageKo] = stageOf(title, status, menu);
        const date = start.replace(/\./g, '-');
        const notice = { date, stage, stage_ko: stageKo, title: `${title} (${number})`, document_number: number, url: listUrl };
        for (const country of countriesOf(title).length ? countriesOf(title) : ['(미상)']) {
            // 조사품명 is sometimes just '철강'; the case title names the product.
            const name = !product || product === '철강'
                ? title.replace(/^.+?산\s*/, '').replace(/(?:의|에 대한)?\s*(?:덤핑사실|덤핑방지관세).*$/, '').trim() || title
                : product;
            out.push({ jurisdiction: 'KR', product_en: name, key: ktcKey(text), country, duty: 'AD',
                notices: [notice], latest: notice, notice_count: 1,
                // Closed cases stay listed with their stage (조사종결): the list does
                // not say whether duties followed, the linked page does.
                in_force: true, closed: menu === 'closed' });
        }
    }
    return out;
}

// ---- decision timeline from the homepage lists ---------------------------
// The homepage carries 보도자료 (KTC's 예비·최종판정 announcements) and
// 입법예고 (재정경제부's duty rules) as plain title + date rows. The rates
// themselves sit in attached HWP/PDF files, so the timeline is stages only.
const DECISION = [
    [/잠정덤핑방지관세/, 'provisional_duty', '잠정관세 부과 예고'],
    [/덤핑방지관세\s*부과에\s*관한\s*규칙|부과에 관한 규칙/, 'duty_rule', '관세 부과 규칙 입법예고'],
    [/덤핑방지관세가\s*부과된다|관세\s*부과\s*확정/, 'duty_imposed', '덤핑방지관세 부과'],
    [/예비판정/, 'preliminary', '예비판정'],
    [/최종판정/, 'final', '최종판정'],
    [/판정/, 'determination', '판정'],
    [/조사\s*개시/, 'initiation', '조사 개시'],
];
const norm = (t) => String(t).replace(/에이치\s*\(H\)/g, 'H').replace(/아연도금냉연|아연\s*및\s*아연합금\s*표면처리\s*냉간압연\s*제품/g, '아연도금냉연')
    .replace(/[\s·「」『』()（）,]/g, '');

/** Homepage rows [{text, date}] -> steel decision notices. */
export function decisionNotices(rows) {
    const out = [];
    for (const r of rows || []) {
        const text = String(r.text || '').replace(/\s+/g, ' ').trim();
        if (!/^\d{4}-\d{2}-\d{2}$/.test(r.date || '') || !STEEL.test(text)) continue;
        const hit = DECISION.find(([re]) => re.test(text));
        if (!hit) continue;
        out.push({ date: r.date, stage: hit[1], stage_ko: hit[2], title: text, document_number: `ktc-home-${r.date}-${out.length}`, url: HOME });
    }
    return out;
}

/** Put each notice on the KR cases whose product it names; newest becomes latest. */
export function attachNotices(cases, notices) {
    for (const c of cases) {
        const key = norm(c.product_en);
        const mine = notices.filter((n) => key && norm(n.title).includes(key));
        if (!mine.length) continue;
        const all = [...c.notices, ...mine.filter((n) => !c.notices.some((x) => x.title === n.title))]
            .sort((a, b) => b.date.localeCompare(a.date));
        c.notices = all.slice(0, 6);
        c.notice_count = all.length;
        c.latest = all[0];
    }
    return cases;
}

async function homeRows(page) {
    await page.goto(HOME, { waitUntil: 'domcontentloaded', timeout: 90000 });
    await page.waitForTimeout(3000);
    return page.evaluate(() => [...document.querySelectorAll('li')].map((li) => {
        const m = li.innerText.match(/(\d{4}-\d{2}-\d{2})\s*$/);
        return m ? { text: li.innerText.replace(m[1], '').trim(), date: m[1] } : null;
    }).filter(Boolean));
}

const TABLE_JS = `[...document.querySelectorAll('table')].find((x) => /조사개시일/.test(x.textContent) && /조사품명/.test(x.textContent))`;

async function readMenu(page, label) {
    await page.goto(HOME, { waitUntil: 'domcontentloaded', timeout: 90000 });
    await page.waitForTimeout(3000);
    // goMenu() submits a form: wait for the new page's table, not for the click.
    await page.evaluate((t) => [...document.querySelectorAll('a')].find((a) => a.textContent.replace(/\s+/g, '') === t)?.click(), label);
    await page.waitForFunction(`!!(${TABLE_JS}) && (${TABLE_JS}).querySelectorAll('tbody tr').length > 0`, null, { timeout: 60000 });
    await page.waitForTimeout(1500);
    const readRows = () => page.evaluate((js) => {
        const t = eval(js);
        return t ? [...t.querySelectorAll('tbody tr')].map((tr) => [...tr.querySelectorAll('td')].map((td) => td.innerText)) : [];
    }, TABLE_JS);
    const all = [];
    // Pager links sit somewhere in the table's section; walk them until a page
    // adds no new row.
    for (let p = 1; p <= 6; p++) {
        const rows = await readRows();
        const fresh = rows.filter((r) => r.length >= 4 && !all.some((a) => a[1] === r[1]));
        if (!fresh.length) break;
        all.push(...fresh);
        const firstBefore = rows[0]?.[1];
        const moved = await page.evaluate(({ js, n }) => {
            const t = eval(js);
            for (let box = t?.parentElement; box && box !== document.body; box = box.parentElement) {
                const a = [...box.querySelectorAll('a, button')].find((x) => x.textContent.trim() === String(n) && !t.contains(x));
                if (a) { a.click(); return true; }
                if (box.querySelectorAll('table').length > 1) break; // left this list's section
            }
            return false;
        }, { js: TABLE_JS, n: p + 1 });
        if (!moved) break;
        await page.waitForFunction(({ js, before }) => { const t = eval(js); return t && t.querySelector('tbody tr td:nth-child(2)')?.innerText !== before; },
            { js: TABLE_JS, before: firstBefore }, { timeout: 30000 }).catch(() => {});
        await page.waitForTimeout(1500);
    }
    return { rows: all, url: page.url() };
}

export async function collect() {
    const { chromium } = await import('playwright-core');
    const browser = await chromium.launch({ channel: 'chrome', headless: true });
    const page = await browser.newPage();
    const cases = [], log = [];
    let notices = [];
    try {
        try {
            notices = decisionNotices(await homeRows(page));
            log.push({ menu: 'home_notices', steel: notices.length });
        } catch (e) {
            log.push({ menu: 'home_notices', error: String(e.message || e).slice(0, 200) });
        }
        for (const [label, menu] of MENUS) {
            try {
                const { rows, url } = await readMenu(page, label);
                const got = ktcCases(rows, menu, url);
                log.push({ menu, rows: rows.length, steel: got.length });
                cases.push(...got);
            } catch (e) {
                log.push({ menu, error: String(e.message || e).slice(0, 200) });
            }
        }
    } finally {
        await browser.close();
    }
    attachNotices(cases, notices);
    return { source: { name: '무역위원회 무역구제조사 진행·종결 (브라우저로 렌더링한 목록)', url: HOME }, log, cases, notices };
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
    const i = process.argv.indexOf('--out');
    const out = i >= 0 ? process.argv[i + 1] : '/tmp/ktc.json';
    collect().then(async (doc) => {
        await writeFile(out, JSON.stringify(doc, null, 1));
        console.log('ktc', JSON.stringify(doc.log));
        for (const c of doc.cases) console.log(`  ${c.latest.date} ${c.country} ${c.product_en} | ${c.latest.stage_ko}`);
        if (!doc.cases.length && doc.log.every((l) => l.error)) process.exit(1);
    }).catch((e) => { console.error(e); process.exit(1); });
}
