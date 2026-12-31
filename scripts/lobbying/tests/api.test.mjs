import test from 'node:test';
import assert from 'node:assert/strict';
import {handleLobbying} from '../api.mjs';

const request=path=>new Request('https://example.test/api/us/lobbying/'+path);
test('public endpoint rejects writes without touching DB',async()=>{
  const res=await handleLobbying(new Request(request('records'),{method:'POST'}),{},()=>{throw Error('DB called')});
  assert.equal(res.status,405);
});
test('untrusted filter cannot become a PostgREST expression',async()=>{
  for(const query of ['country=KR%29%2Cor%28x','topic=unknown','policy_type=bill&policy_id=x%29%2Csecret','q=foo%26select%3Draw_payload']){
    const res=await handleLobbying(request('records?'+query),{},()=>{throw Error('DB called')});assert.equal(res.status,400);
  }
});
test('list selects bounded metadata, with all-source default',async()=>{
  let query;
  const res=await handleLobbying(request('records'),{},async(_env,table,q)=>{assert.equal(table,'lobby_records');query=new URLSearchParams(q);return [];});
  assert.equal(res.status,200);assert.equal(query.get('source'),null);assert.equal(query.get('country_codes'),null);
  assert.equal(query.get('limit'),'26');assert.equal(query.get('select').includes('raw_payload'),false);
});
test('only confirmed policy links are used and empty is not an invented activity',async()=>{
  const res=await handleLobbying(request('records?policy_type=bill&policy_id=119-hr-1234'),{},async(_env,table,q)=>{
    assert.equal(table,'lobby_policy_links');assert.equal(new URLSearchParams(q).get('resolution_status'),'eq.confirmed');return [];
  });
  const body=await res.json();assert.deepEqual(body.items,[]);assert.equal(body.link_status,'confirmed_only');
});
test('DB errors do not become empty/zero results or expose diagnostics',async()=>{
  const res=await handleLobbying(request('coverage'),{},null,async()=>{throw new Error('sensitive diagnostic')});
  assert.equal(res.status,503);assert.equal((await res.text()).includes('sensitive diagnostic'),false);
});
test('Coupang case preserves investor petition and contextual lobbying',async()=>{
  const res=await handleLobbying(request('cases/coupang-korea-data-and-trade'),{});
  const c=await res.json();assert.match(c.events[0].actor,/Greenoaks/);assert.equal(c.events[0].type,'petition');
  assert.equal(c.contextual_records[0].link_strength,'contextual');
});

test('structured search validates filters before embedding and passes the same Gemini vector to SQL', async () => {
  let embedded = false;
  const embed = async () => { embedded = true; return [1, 2]; };
  const invalid = await handleLobbying(request('explore?branch=secret&mode=semantic&q=test'), {}, null, null, embed);
  assert.equal(invalid.status, 400);
  assert.equal(embedded, false);
  const result = await handleLobbying(request('explore?source=fara&country=KR&mode=semantic&q=관세'), {}, null,
    async (_env, name, args) => {
      assert.equal(name, 'lobby_explore');
      assert.equal(args.p_filters.country, 'KR');
      assert.deepEqual(args.p_embedding, [1, 2]);
      return {items: []};
    }, embed);
  assert.equal(result.status, 200);
  assert.equal(embedded, true);
});

test('activity cards validate filters before embedding and send a 768-dim prefix', async () => {
  let embedded = false;
  const embed = async () => { embedded = true; return Array.from({length: 1536}, (_, i) => (i < 768 ? 1 : 5)); };
  for (const bad of ['theme=steel', 'country=kr', 'year_from=1800', 'policy_type=bill&policy_id=x%29']) {
    const res = await handleLobbying(request('cards?mode=semantic&q=x&' + bad), {}, null, () => { throw Error('DB called'); }, embed);
    assert.equal(res.status, 400);
  }
  assert.equal(embedded, false);
  let args;
  const res = await handleLobbying(request('cards?mode=semantic&q=%EB%B0%98%EB%8F%84%EC%B2%B4&theme=semiconductors&country=KR'), {}, null,
    async (_env, name, a) => { assert.equal(name, 'lobby_card_search'); args = a; return {items: []}; }, embed);
  assert.equal(res.status, 200);
  const vector = JSON.parse(args.p_embedding);
  assert.equal(vector.length, 768);
  assert.ok(Math.abs(Math.hypot(...vector) - 1) < 1e-9);
  assert.deepEqual({theme: args.p_filters.theme, country: args.p_filters.country, q: args.p_filters.q}, {theme: 'semiconductors', country: 'KR', q: undefined});
  const keyword = await handleLobbying(request('cards?q=coupang'), {}, null, async (_env, _n, a) => { args = a; return {items: []}; });
  assert.equal(keyword.status, 200);
  assert.equal(args.p_filters.q, 'coupang');
  assert.equal(args.p_embedding, null);
});

test('FARA directory accepts source country labels and bounds filters before calling the RPC', async () => {
  const invalid = await handleLobbying(request('fara/principals?principal_type=invalid'), {}, null,
    async () => { throw new Error('Invalid filter reached the database'); });
  assert.equal(invalid.status, 400);

  const params = new URLSearchParams({country:'KOREA, SOUTH', principal_type:'diplomatic', q:'  embassy  ', limit:'500', offset:'-1'});
  const response = await handleLobbying(request('fara/principals?' + params), {}, null, async (_env, name, args) => {
    assert.equal(name, 'lobby_fara_principal_directory');
    assert.deepEqual(args.p_filters, {
      country:'KOREA, SOUTH', principal_type:'diplomatic', q:'embassy', limit:50, offset:0,
    });
    return {items:[], count_unit:'registration'};
  });
  assert.equal(response.status, 200);
  assert.equal((await response.json()).count_unit, 'registration');
});

test('positions endpoint requires a confirmed policy identity and returns bounded evidence rows', async () => {
  const invalid = await handleLobbying(request('positions?policy_type=title&policy_id=119-hr-1'), {}, null,
    async () => { throw new Error('Invalid policy reached the database'); });
  assert.equal(invalid.status,400);
  const res = await handleLobbying(request('positions?policy_type=bill&policy_id=119-hr-1&source=lda&limit=1'), {}, null,
    async (_env,name,args) => {
      assert.equal(name,'lobby_policy_position_evidence');
      assert.deepEqual(args,{p_type:'bill',p_id:'119-hr-1',p_source:'lda',p_offset:0,p_limit:1});
      const evidence = {source:'lda',client_name:'Example Inc.',starts_at_beginning:true,before:'Support ',raw_reference:'H.R. 1',after:'.'};
      return {evidence:[evidence,evidence]};
    });
  const body = await res.json();
  assert.equal(res.status,200);
  assert.equal(body.has_more,true);
  assert.equal(body.items.length,1);
  assert.equal(body.items[0].statement,'Support H.R. 1');
  assert.equal(body.items[0].position,'support');
  assert.equal(body.items[0].before,undefined);
});

test('stance stays unconfirmed for attribution, negation, narrower targets, and missing evidence', async () => {
  const {positionFromEvidence}=await import('../positions.mjs');
  const example={source:'lda',client_name:'Example Inc.',starts_at_beginning:true,raw_reference:'H.R. 1',after:'.'};
  for (const evidence of [
    {before:'Discussed opposition to '},
    {before:'Congressional groups support '},
    {before:'We do not support '},
    {before:'Support ',after:' Section 2'},
    {before:'Support ',after:' only if the exemptions remain.'},
    {before:'Support ',starts_at_beginning:false},
    {before:null,after:null},
    {before:'We support ',source:'fara'},
  ]) assert.equal(positionFromEvidence({...example,...evidence}).position,'unconfirmed',JSON.stringify(evidence));
  assert.equal(positionFromEvidence({...example,before:'Example Inc. opposes ',source:'fara'}).position,'oppose');
  assert.equal(positionFromEvidence({...example,before:'Request amendments to '}).position,'amend');
  assert.equal(positionFromEvidence({...example,before:'Delay implementation of '}).position,'delay');
});

test('bill lobbying endpoints validate input and call the bounded functions', async () => {
  const calls = [];
  const rpc = async (_env, name, args) => { calls.push([name, args]); return {}; };
  for (const path of ['bills/119-hr-1%29', 'bills/x', 'bills?client=' + 'a'.repeat(121)])
    assert.equal((await handleLobbying(request(path), {}, null, rpc)).status, 400);
  assert.equal(calls.length, 0);
  await handleLobbying(request('bills/119-hr-3633?offset=25&limit=999'), {}, null, rpc);
  await handleLobbying(request('bills?client=Coupang'), {}, null, rpc);
  assert.deepEqual(calls, [
    ['lobby_bill_money', {p_bill_id: '119-hr-3633', p_offset: 25, p_limit: 100}],
    ['lobby_top_bills', {p_client: 'Coupang', p_offset: 0, p_limit: 25}]]);
});

test('bill money view never presents filing totals as money spent on the bill', async () => {
  const {billMoneyMarkup, topBillsMarkup, money} = await import('../../../New for anti/policy-lobbying/bills.mjs');
  assert.equal(money(null), '금액 미기재'); assert.equal(money('95162.00'), '10만 달러'); assert.equal(money(130000000), '1.3억 달러');
  const html = billMoneyMarkup({clients: 1, filings: 2, number_only: 3, items: [{client_name: '<b>X</b>', client_country: 'KR', filings: 2,
    in_house_amount: 500000, outside_amount: 40000, firms: ['F'], min_bills: 4, max_bills: 9, record_id: 'lda:1'}]});
  assert.match(html, /신고서들의 총액/); assert.match(html, /더하면 안 됩니다/); assert.match(html, /4~9건/);
  assert.ok(!html.includes('<b>X</b>')); assert.match(html, /3건은 뺐습니다/);
  assert.match(billMoneyMarkup({clients: 0, number_only: 0}), /로비가 없었다는 뜻은 아닙니다/);
  assert.match(topBillsMarkup({total: 1, items: [{bill_id: '119-hr-3633', title: 'T', clients: 2, filings: 3}]}, ''), /H\.R\. 3633/);
});
