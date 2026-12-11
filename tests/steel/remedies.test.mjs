// Federal Register title parsing for the steel 세계 통상규제 표 (offline).
import test from 'node:test';
import assert from 'node:assert/strict';
import { parseTitle, buildCases, productKey, countryName, queryURL } from '../../scripts/steel_remedies/build.mjs';

const n = (document_number, publication_date, title) => ({ document_number, publication_date, title });

test('titles split into product, countries, duty and stage', () => {
    const p = parseTitle('Certain Hot-Rolled Steel Flat Products From the Republic of Korea: Final Results of Antidumping Duty Administrative Review; 2023-2024');
    assert.equal(p.key, 'steel_hrc');
    assert.deepEqual(p.countries, ['South Korea']);
    assert.equal(p.duty, 'AD');
    assert.equal(p.stage.id, 'review_final');
    const m = parseTitle('Circular Welded Carbon-Quality Steel Pipe From the People\'s Republic of China, India, and the Socialist Republic of Vietnam: Initiation of Less-Than-Fair-Value Investigations');
    assert.equal(m.key, 'steel_pipe');
    assert.deepEqual(m.countries, ['China', 'India', 'Vietnam']);
    assert.equal(m.stage.id, 'investigation_initiation');
    const c = parseTitle('Certain Corrosion-Resistant Steel Products From Taiwan: Preliminary Results of Countervailing Duty Administrative Review; 2024');
    assert.equal(c.key, 'steel_coated');
    assert.equal(c.duty, 'CVD');
    assert.equal(c.stage.id, 'review_preliminary');
});

test('omnibus and non-steel notices are skipped', () => {
    assert.equal(parseTitle('Initiation of Antidumping and Countervailing Duty Administrative Reviews'), null);
    assert.equal(parseTitle('Antidumping or Countervailing Duty Order, Finding, or Suspended Investigation; Opportunity To Request Administrative Review'), null);
    assert.equal(parseTitle('Certain Softwood Lumber Products From Canada: Final Results of Antidumping Duty Administrative Review'), null);
    assert.equal(parseTitle('Steel Industry Trade Mission to Mexico'), null);
});

test('product keys: pipe before stainless, plate, long, generic steel', () => {
    assert.equal(productKey('Welded Stainless Pressure Pipe'), 'steel_pipe');
    assert.equal(productKey('Stainless Steel Sheet and Strip'), 'steel_stainless');
    assert.equal(productKey('Certain Cut-To-Length Carbon-Quality Steel Plate'), 'steel_plate');
    assert.equal(productKey('Steel Concrete Reinforcing Bar'), 'steel_long');
    assert.equal(productKey('Carbon and Alloy Steel Wire Rod'), 'steel_long');
    assert.equal(productKey('Oil Country Tubular Goods'), 'steel_pipe');
    assert.equal(productKey('Certain Steel Nails'), 'steel');
    assert.equal(countryName('the Republic of Türkiye'), 'Turkey');
});

test('cases keep the newest notice first and mark revoked orders', () => {
    const cases = buildCases([
        n('2025-01234', '2025-03-01', 'Steel Concrete Reinforcing Bar From Mexico: Final Results of Antidumping Duty Administrative Review; 2022-2023'),
        n('2026-05678', '2026-06-01', 'Steel Concrete Reinforcing Bar From Mexico: Revocation of Antidumping Duty Order'),
        n('2026-09999', '2026-09-01', 'Certain Cold-Rolled Steel Flat Products From Brazil and the Republic of Korea: Continuation of Antidumping and Countervailing Duty Orders'),
        n('bad', '2026-09-01', 'Certain Cold-Rolled Steel Flat Products From Japan: Continuation of Antidumping Duty Order'),
    ]);
    const mx = cases.find((c) => c.country === 'Mexico');
    assert.equal(mx.latest.stage, 'revocation');
    assert.equal(mx.in_force, false);
    assert.equal(mx.notice_count, 2);
    const kr = cases.find((c) => c.country === 'South Korea');
    assert.equal(kr.duty, 'AD/CVD');
    assert.equal(kr.key, 'steel_crc');
    assert.equal(kr.latest.url, 'https://www.federalregister.gov/d/2026-09999');
    assert.ok(!cases.some((c) => c.country === 'Japan'), 'invalid document number is dropped');
    assert.equal(cases[0].latest.date, '2026-09-01');
});

test('query asks ITA notices only, newest first', () => {
    const u = new URL(queryURL('steel', '2024-01-01', 2));
    assert.equal(u.searchParams.get('conditions[agencies][]'), 'international-trade-administration');
    assert.equal(u.searchParams.get('conditions[type][]'), 'NOTICE');
    assert.equal(u.searchParams.get('page'), '2');
    assert.equal(u.searchParams.get('order'), 'newest');
});

test('results with a partial rescission stay results; worded determinations classify', () => {
    assert.equal(parseTitle('Certain Hot-Rolled Steel Flat Products From the Republic of Korea: Preliminary Results and Rescission, In Part, of Antidumping Duty Administrative Review; 2024-2025').stage.id, 'review_preliminary');
    assert.equal(parseTitle('Certain Cold-Rolled Steel Flat Products From the Republic of Korea: Rescission of Antidumping Duty Administrative Review; 2024-2025').stage.id, 'rescission');
    assert.equal(parseTitle('Certain Non-Refillable Steel Cylinders From India: Final Affirmative Countervailing Duty Determination').stage.id, 'investigation_final');
});

test('EU TRON ongoing list: steel cases only, duty from case number, case-view link', async () => {
    const { tronCases, tronDuty } = await import('../../scripts/steel_remedies/build.mjs');
    const list = [
        { id: 2928, caseNumber: 'AD769', shortName: 'Trimethylolpropane ', initDate: Date.UTC(2026, 10, 30), caseCountries: [{ countryName: "People's Republic of China" }], caseType: 'Initial Investigation' },
        { id: 2950, caseNumber: 'AD770', shortName: 'Hot-rolled flat products of iron, non-alloy or other alloy steel', initDate: Date.UTC(2026, 10, 1), caseCountries: [{ countryName: 'Viet Nam' }, { countryName: 'Japan' }], caseType: 'Initial Investigation' },
        { id: 2951, caseNumber: 'R890', shortName: 'Seamless pipes and tubes of iron or steel', initDate: Date.UTC(2026, 8, 1), caseCountries: [{ countryName: "People's Republic of China" }], caseType: 'Expiry Review' },
        { id: 2952, caseNumber: 'R891', shortName: 'Aluminium converter foil', initDate: Date.UTC(2026, 8, 1), caseCountries: [], caseType: 'Expiry Review' },
    ];
    const cases = tronCases(list);
    assert.equal(cases.length, 3);
    assert.deepEqual([...new Set(cases.map((c) => c.key))].sort(), ['steel_hrc', 'steel_pipe']);
    const vn = cases.find((c) => c.country === 'Vietnam');
    assert.equal(vn.jurisdiction, 'EU');
    assert.equal(vn.latest.url, 'https://tron.trade.ec.europa.eu/investigations/case-view?caseId=2950');
    assert.equal(cases.find((c) => c.key === 'steel_pipe').latest.stage, 'sunset');
    assert.equal(tronDuty('AS700', 'Initial Investigation'), 'CVD');
    assert.equal(tronDuty('SAFE014', 'Safeguard'), 'SG');
});

test('EU review cases are reviews, tinplate is coated, erga omnes is all origins, duplicates fold', async () => {
    const { tronCases, productKey } = await import('../../scripts/steel_remedies/build.mjs');
    assert.equal(productKey('Tinplate'), 'steel_coated');
    const d = Date.UTC(2026, 8, 29);
    const cases = tronCases([
        { id: 1, caseNumber: 'R870', shortName: 'Stainless steel cold-rolled products (SSCR)', initDate: d, caseCountries: [{ countryName: 'India' }], caseType: 'Interim Review' },
        { id: 2, caseNumber: 'R871', shortName: 'Stainless steel cold-rolled products (SSCR)', initDate: d, caseCountries: [{ countryName: 'India' }], caseType: 'Interim Review' },
        { id: 3, caseNumber: 'SAFE014', shortName: 'Grain-oriented flat-rolled products of silicon-electrical steel', initDate: d, caseCountries: [{ countryName: 'Erga Omnes' }], caseType: 'Safeguard' },
        { id: 4, caseNumber: 'R872', shortName: 'Ductile pipes', initDate: d, caseCountries: [{ countryName: 'India' }], caseType: 'Refund Investigation' },
    ]);
    assert.equal(cases.length, 3);
    assert.equal(cases.find((c) => c.product_en.startsWith('Stainless')).duty, 'REVIEW');
    assert.equal(cases.find((c) => c.duty === 'SG').country, '전 원산지');
    assert.equal(cases.find((c) => c.product_en === 'Ductile pipes').latest.stage, 'refund');
});

test('KTC rendered rows: steel only, countries from 조사건명, product key', async () => {
    const { ktcCases, countriesOf } = await import('../../scripts/steel_remedies/ktc.mjs');
    // Rows as KTC's 무역구제조사 진행 table rendered on 2026-12-11.
    const rows = [
        ['중국, 미국, 말레이시아산 아크릴산 2-에틸헥실', '구제23-2026-10호', '아크릴산 2-에틸헥실', '2026.11.05', '조사실행'],
        ['중국산 무계목강관의 덤핑사실 및 국내산업피해 유무 조사', '구제 23-2026-9호', '무계목강관', '2026.10.08', '조사실행'],
        ['대만, 태국, 아랍에미리트연합산 PET 필름 종료재심사(2차)', '구제23-2026-7호', 'PET 필름', '2026.08.26', '조사실행'],
        ['중국산 석도강판의 덤핑사실 및 국내산업피해 유무', '구제23-2026-5호', '석도강판', '2026.07.10', '조사실행'],
    ];
    const cases = ktcCases(rows, 'ongoing');
    assert.equal(cases.length, 2);
    assert.deepEqual(cases.map((c) => [c.country, c.key, c.jurisdiction]), [['China', 'steel_pipe', 'KR'], ['China', 'steel_coated', 'KR']]);
    assert.equal(cases[0].latest.date, '2026-10-08');
    assert.equal(cases[0].latest.stage_ko, '조사 진행 중');
    assert.deepEqual(countriesOf('대만, 태국, 아랍에미리트연합산 PET 필름 종료재심사(2차)'), ['Taiwan', 'Thailand', 'UAE']);
});

test('a week KTC fails keeps the previous Korean rows', async () => {
    const { build } = await import('../../scripts/steel_remedies/build.mjs');
    const fr = { results: [{ document_number: '2026-09999', publication_date: '2026-09-01', title: 'Certain Cold-Rolled Steel Flat Products From Brazil: Continuation of Antidumping Duty Order' }], total_pages: 1 };
    const fetchImpl = async (url) => new Response(JSON.stringify(String(url).includes('tron') ? [] : fr));
    const previous = { cases: [{ jurisdiction: 'KR', country: 'China', key: 'steel_pipe', duty: 'AD', latest: { date: '2026-10-08' } }], kr_source: { name: 'KTC' } };
    const doc = await build({ fetchImpl, previous, ktc: null });
    assert.equal(doc.kr_source.carried_over, true);
    assert.equal(doc.cases.filter((c) => c.jurisdiction === 'KR').length, 1);
    const fresh = await build({ fetchImpl, previous, ktc: { cases: [], log: [{ menu: 'ongoing', error: 'x' }] } });
    assert.equal(fresh.kr_source.carried_over, true);
});

test('KTC: generic 철강 product takes its name from the title; formal terms classify', async () => {
    const { ktcCases, ktcKey } = await import('../../scripts/steel_remedies/ktc.mjs');
    const [c] = ktcCases([['중국산 아연 및 아연합금 표면처리 냉간압연 제품의 덤핑사실 및 국내산업피해 유무 조사', '구제23-2025-9호', '철강', '2025.11.28', '조사실행']]);
    assert.equal(c.product_en, '아연 및 아연합금 표면처리 냉간압연 제품');
    assert.equal(c.key, 'steel_coated');
    assert.equal(ktcKey('탄소강 및 그 밖의 합금강 열간압연 후판'), 'steel_plate');
    assert.equal(ktcKey('열간압연 강판'), 'steel_hrc');
    const [closed] = ktcCases([['중국산 스테인리스스틸 후판', '구제23-2024-3호', '스테인리스스틸 후판', '2024.09.06', '조사종결']], 'closed');
    assert.equal(closed.in_force, true);
    assert.equal(closed.closed, true);
});

test('KTC homepage notices become the steel case decision timeline', async () => {
    const { ktcCases, decisionNotices, attachNotices } = await import('../../scripts/steel_remedies/ktc.mjs');
    // Homepage rows as rendered on 2026-12-11.
    const notices = decisionNotices([
        { text: '무역위, 중국산 폴리염화비닐 서스펜션 수지, 석도강판 덤핑조사 예비판정', date: '2026-11-27' },
        { text: '무역위, 중국산 아연도금냉연, 옵셋인쇄판 덤핑조사 최종판정', date: '2026-10-26' },
        { text: '중국산 H형강, 봉강 덤핑조사 판정', date: '2026-09-18' },
        { text: '「중국산 아연 및 아연합금 표면처리 냉간압연 제품에 대한 덤핑방지관세 부과에 관한 규칙」 제정안 입법예고(재정경제부 공고 제2026-290호)', date: '2026-12-07' },
        { text: '「중국산 봉강에 대한 잠정덤핑방지관세 부과」제정안 행정예고(재정경제부공고 제2026-270호)', date: '2026-11-13' },
        { text: '「중국산 에이치(H) 형강에 대한 덤핑방지관세 부과에 관한 규칙」 제정안 입법예고(재정경제부 공고 제2026-268호)', date: '2026-11-06' },
        { text: '(재정경제부) 태국산 이음매 없는 동관에 덤핑방지관세가 부과된다', date: '2026-08-24' },
        { text: '무역구제 및 국내 산업피해 대응에 앞장선 유공자 포상', date: '2026-12-03' },
    ]);
    assert.equal(notices.length, 6, 'copper tube and the award notice are not steel decisions');
    const cases = attachNotices(ktcCases([
        ['중국산 석도강판의 덤핑사실 및 국내산업피해 유무', '구제23-2026-5호', '석도강판', '2026.07.10', '조사실행'],
        ['중국산 아연 및 아연합금 표면처리 냉간압연 제품의 덤핑사실 및 국내산업피해 유무 조사', '구제23-2025-9호', '철강', '2025.11.28', '조사실행'],
        ['중국산 에이치(H) 형강', '구제23-2025-12호', 'H형강', '2025.12.01', '조사실행'],
        ['중국산 봉강', '구제23-2026-2호', '봉강', '2026.05.07', '조사실행'],
    ]), notices);
    const by = Object.fromEntries(cases.map((c) => [c.product_en, c]));
    assert.equal(by['석도강판'].latest.stage_ko, '예비판정');
    assert.equal(by['아연 및 아연합금 표면처리 냉간압연 제품'].latest.stage_ko, '관세 부과 규칙 입법예고');
    assert.equal(by['아연 및 아연합금 표면처리 냉간압연 제품'].notice_count, 3);
    assert.equal(by['H형강'].latest.date, '2026-11-06');
    assert.equal(by['봉강'].latest.stage_ko, '잠정관세 부과 예고');
});
