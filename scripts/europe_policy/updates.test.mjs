import test from 'node:test';
import assert from 'node:assert/strict';
import { prices, updates } from './updates.mjs';

test('CBAM applies only published 2026 prices including Q4 once available', () => {
  const table = '<table>Quarter of application<tr>Q3 2026 5 October 2026 82.32</tr><tr>Q4 2026 4 January 2027 &nbsp;</tr><tr>Q1 2027 5 April 2027 100.00</tr></table>';
  assert.deepEqual(prices(table).values, {q3:82.32});
  assert.equal(prices(table.replace('&nbsp;', '81,25')).values.q4, 81.25);
  assert.throws(() => prices('<table>not a price</table>'));
});

const now = new Date('2026-12-10T00:00Z');
test('recent legislation is deduplicated, filtered by date, document type and sector', async () => {
  const rows = [['32026R1001','2026-12-01','steel and aluminium'], ['32026R1001','2026-12-01','steel and aluminium'],
    ['32026R1002','2026-12-11','coal'], ['52026PC0123','2026-12-01','coal'],
    ['32026D1234','2026-12-01','Energy Community list of arbitrators']];
  const bindings = rows.map(([id,date,title]) => ({id:{value:id},date:{value:date},title:{value:title}}));
  const response = await updates(new URLSearchParams('feed=recent'), () => Response.json({results:{bindings}}), now);
  const {entries} = await response.json();
  assert.equal(entries.length, 1);
  assert.deepEqual(entries[0].sectors,['metals','steel']);
});

function lookup(code, text, date = '20261210') {
  const params = new URLSearchParams({ feed:'taric', code });
  return updates(params, url => {
    assert.equal(new URL(url).origin,'https://ec.europa.eu');
    if (String(url).includes('measures.jsp')) return new Response(
      "<iframe src='measures_details.jsp?Taric=" + code + "&Area=KR&SimDate=" + date + "&FrameId=taric_" + code + "_1'>");
    if (String(url).includes('conditions.jsp')) return new Response('D 008 Apply the amount of the action (see components) 13.40 % D008 Invoice with a signed declaration');
    return new Response(text);
  }, now);
}

test('Korean preference of zero is distinct from absent or ambiguous duties', async () => {
  const basic = 'Third country duty (01-01-2026 - ) : 3.00 % ';
  const kr = 'Korea, Republic of (South Korea) (KR) Tariff preference (01-01-2026 - ) : 0 %';
  const data = await (await lookup('7601101000', basic + kr)).json();
  assert.equal(data.base, 3);
  assert.equal(data.preference, 0);
  assert.equal((await (await lookup('7601101000', basic + basic)).json()).base, null);
  assert.equal((await lookup('7601101000', basic, '20261209')).status,503);
  assert.equal((await lookup('7601', basic)).status,400);
});

test('SAP requires the invoice condition and separate C999 rate', async () => {
  const text = 'Korea, Republic of (South Korea) (KR) Additional Code C766: LG Chem Ltd measures_conditions.jsp?MeasureSid=1 Definitive anti-dumping duty (07-04-2022 - 07-04-2027) : 18.80 % 3 R2205470 R0547/22 Additional Code C999: Other';
  assert.deepEqual((await (await lookup('3906909017', text)).json()).sap,{c766:13.4,c999:18.8});
  assert.equal((await (await lookup('3906909017', text.replace('C999', 'C998'))).json()).sap,undefined);
});
