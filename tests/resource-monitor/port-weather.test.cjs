const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');

const root = path.resolve(__dirname, '../../New for anti');
const read = (f) => fs.readFileSync(path.join(root, f), 'utf8');
const data = JSON.parse(read('public/data/port_weather_v1.json'));
const start = data.ports.port1374.start || 1700002800;
let hour = start;
class Clock extends Date { static now() { return hour * 1000; } }
const window = {};
const fetch = async (url) => ({ ok: true, json: () => JSON.parse(read(url)) });
vm.runInNewContext(read('resource-monitor-detail.js'), { window, fetch, console, Date: Clock });
const X = window.ResourceMonitorDetail;

test('PortWatch ID, lane and commodity boundaries', async () => {
    await X.loadPorts();
    const ids = new Set(X.cargoPorts(['coal','iron_ore']).map(p => p.portid));
    for (const s of Object.values(data.ports)) {
        if (s.lane) assert.ok(ids.has(s.lane), s.name);
        assert.ok([0,222].includes(s.hours.length));
    }
    const p = X.findPort('lane:RUS_PAC');
    const file = X.peek('port_weather_v1.json');
    file.ports.port1374 = {...data.ports.port1374, start, hours: Array.from({length:72}, (_, i) =>
        [i ? 15 : 5, 15, 15000, 1, 8, i ? 3 : 1, 1, i ? ['berth_wind'] : ['gust']])};
    assert.equal(X.weather(p, 'coal').site.name, '보스토치니');
    assert.equal(X.weather(p, 'iron_ore').now[5], 1);
    assert.equal(X.weather(p, 'crude'), null);
    assert.equal(X.weather(X.findPort('port787'), 'coal').site.name, '나홋카');
    assert.equal(X.weather({portid:'port0000'}, 'coal'), null);
    assert.match(X.portHtml(p, [], 'coal', 'coal'), /접안 풍속 기준 초과/);
    assert.match(X.portHtml(p, [], 'oil', 'crude'), /rm-glance/);
    assert.doesNotMatch(X.portHtml(p, [], 'oil', 'crude'), /rm-brief/);
    hour += 3600;
    assert.equal(X.weather(p, 'coal').now[5], 3);
    hour += 29 * 3600;
    assert.equal(X.weather(p, 'coal').now, undefined);
    assert.match(X.portHtml(p, [], 'coal', 'coal'), /판단 보류/);
    assert.doesNotMatch(X.portHtml(p, [], 'coal', 'coal'), /rm-wx-values/);
});

test('weather menu shows the hour now, the worst hour of a coming day, gaps and expiry', async () => {
    hour = start;
    await X.loadPorts();
    const p = X.wxPorts().find((s) => s.portid === 'port1374');
    assert.equal(X.wxPorts().length, 126);
    assert.deepEqual([...p.coordinates], data.ports.port1374.point);
    const site = X.peek('port_weather_v1.json').ports[p.portid];
    site.hours = Array.from({length:222}, () => [4, 7, 8000, 1, 5, 0, 0, []]);
    // The port rows only: the score box above them has its own test.
    const summary = () => X.wxSummary([p], 'weather').replace(/<details class="rm-score">[^]*?<\/details>/, '');
    const detail = () => X.wxDetails(p, 'weather');
    // Coming days are calendar days in KST; at() finds an hour of one of them.
    const at = (day, h) => (Math.floor((hour + 32400) / 86400) + day) * 24 + h - (hour + 32400) / 3600;
    const day7 = at(7, 0);
    site.hours[at(3, 5)] = [8, 12, 9000, 1, 6, 1, 1, ['wind']];
    site.hours[at(5, 5)] = [11, 14, 6500, 2.6, 7, 2, 2, ['wave']];
    site.hours[day7 - 1] = [30, 40, 5000, 6, 7, 3, 3, ['wind']]; // 23:00 the day before
    assert.match(summary(), /현재.*7일 후/s);
    assert.doesNotMatch(summary(), /중단 위험/);
    site.hours[day7] = [7, 9, 5000, 2.6, 7, 2, 0, ['wave']];
    site.hours[day7 + 23] = [18, 25, 5000, 4, 7, 3, 3, ['wind']];
    assert.match(summary(), /보스토치니.*영향 낮음.*중단 위험<small>일부 시간/s);
    assert.doesNotMatch(summary(), /풍속|파주기/);
    const days = detail().split('<details class="rm-wx-day">').slice(1).map(d => d.split('</details>')[0]);
    assert.equal(days.length, 7);
    assert.match(days[2], /3일 후.*주의.*가장 나쁠 때.*8 m\/s/s);
    assert.match(days[4], /5일 후.*어려움.*11 m\/s/s);
    assert.match(days[6], /7일 후.*중단 위험.*가장 나쁠 때.*18 m\/s/s);
    assert.doesNotMatch(days.join(''), /\d시(?!간)|\d시간/); // no clock times or hour counts after today
    for (let h = 0; h < 12; h++) site.hours[day7 + h][5] = 2;
    assert.match(summary(), /중단 위험<small>하루 대부분/);
    for (let h = 0; h < 12; h++) site.hours[day7 + h][5] = 0;
    hour += 3600;
    assert.match(summary(), /중단 위험/);
    site.hours[day7 + 23][5] = null;
    assert.match(summary(), /판단 보류/); // the rest of the day is calm, but an hour is missing
    site.hours[day7 + 9][5] = 2;
    assert.match(summary(), /어려움<small>일부 시간/); // a bad hour counts even beside a gap
    site.hours.length = 72;
    assert.match(summary(), /판단 보류/);
    assert.match(detail(), /7일 후[^]*판단 보류/);
    hour = start + 30 * 3600;
    assert.doesNotMatch(summary(), /영향 낮음|어려움/);
    assert.doesNotMatch(detail(), /rm-wx-outlook/);
});

test('Independent signals expire on their own clocks', async () => {
    await X.loadPorts();
    const p = X.wxPorts().find(s => s.portid === 'port1266');
    const s = X.peek('port_weather_v1.json').ports[p.portid];
    const summary = () => X.wxSummary([p], 'weather');
    const detail = () => X.wxDetails(p, 'weather');
    const day = '2026-12-25';
    hour = Date.parse(day) / 1000;
    Object.assign(s,{start:hour-40*3600,report:{day,count:12,scope:'<test>',stats:{label:'정박 증가',base:7.5,increaseAt:11}},
        activity:{end:day,label:'동반 둔화',benchmark:{span:1,count:12,tons:10,calls:{pct:-21},volume:{pct:-31}}}});
    assert.match(summary(),/정박 증가 12척/);
    assert.match(detail(),/최신 기상 자료 부족/);
    assert.match(detail(),/&lt;test&gt;/);
    hour+=4*86400;
    assert.doesNotMatch(summary(),/정박 증가/);
    assert.match(summary(),/활동 동반 둔화/);
    hour+=11*86400;
    assert.match(summary(),/비교자료 부족/);
});

test('Concurrent signals preserve scope, evidence age and original weather', () => {
    hour = Date.parse('2026-12-28T02:00Z')/1000;
    const rows = Array.from({length:25}, () => [0,0,9000,1,5,0,0,[]]);
    const site = {activity:{end:'2026-12-18',label:'동반 둔화',benchmark:{span:4}}};
    const check = () => X.portWatch({site,rows,now:rows[0],t:hour});
    rows[24][5] = 3;
    assert.equal(check(), null);
    rows[8][5] = 2;
    assert.equal(check().rank,1);
    site.activity.end = '2026-12-10';
    assert.equal(check(),null);
    site.report={day:'2026-12-25',count:20,scope:'coal',stats:{label:'정박 증가',increaseAt:18}};
    assert.equal(check(),null);
    site.report.day='2026-12-28';
    assert.equal(check().rank,2);
    assert.equal(rows[0][5],0);
    site.fallback=true;
    assert.equal(check(),null);
    site.fallback=false;
    site.report.comparison='disputed';
    assert.equal(check(),null);
    site.report=null;
    site.portnet={at:'2026-12-28T01:50Z',issued:'2026-12-28T01:45Z',
        overlaps:[{berth:'A',eta:'2026-12-28T07:00Z',etd:'2026-12-28T16:00Z'}]};
    assert.equal(check(),null);
    rows[7][5]=3;
    assert.equal(check().rank,3);
    assert.equal(check().at,'12/28 18시');
    site.portnet.fallback=true;
    assert.equal(check(),null);
    site.portnet.fallback=false;
    hour+=6*3600;
    assert.equal(check(),null);
    assert.equal(X.portWatch(null),null);
});

test('Only the point view raises a joint alert and shows its reason', async () => {
    await X.loadPorts();
    const p=X.wxPorts().find(s=>s.portid==='port1374');
    const s=X.peek('port_weather_v1.json').ports[p.portid];
    hour=Date.parse('2026-12-28T02:00Z')/1000;
    Object.assign(s,{start:hour,fallback:false,hours:Array.from({length:24},()=>[5,6,5000,1,5,2,1,[]]),
        activity:{end:'2026-12-18',label:'동반 둔화',benchmark:{span:4,count:10,tons:15,calls:{pct:-20},volume:{pct:-25}}}});
    assert.match(X.wxSummary([p],'weather'),/함께 볼 신호 1곳/);
    assert.match(X.wxDetails(p,'weather'),/현재 혼잡 여부는 미확인/);
    assert.doesNotMatch(X.wxDetails(X.findPort('lane:RUS_PAC'),'coal'),/과거 활동 둔화·기상 확인/);
    hour+=30*3600;
    assert.doesNotMatch(X.wxSummary([p],'weather'),/함께 볼 신호/);
});

test('risk factors and source dates distinguish forecast origin, reports and fallback', () => {
    hour = Date.parse('2026-12-28T13:00Z')/1000;
    const p = X.wxPorts().find(s => s.portid === 'port955');
    const f = X.peek('port_weather_v1.json');
    f.collected_at='2026-12-28T13:29:00Z';
    const s=f.ports[p.portid];
    Object.assign(s,{start:hour, fallback:false, hours:[[9,14,10000,1.7,6,3,1,['wind','gust','wave'],[3,1]]],
        activity:{end:'2026-12-18',label:'표본 부족'},portnet:null,limits:{title:'입항',rules:[['FMG','1.7m'],['BHP','2m']]}});
    const detail=()=>X.wxDetails(p,'weather');
    assert.match(detail(),/Open-Meteo · 수집 2026-12-28 22:29 KST/);
    assert.match(detail(),/통계 종료 2026-12-18/);
    assert.match(detail(),/돌풍 14 m\/s.*높은 파도 1.7 m.*FMG 기준 도달/);
    s.fallback=true;
    assert.doesNotMatch(detail(),/22:29 KST/);
    assert.match(detail(),/이전 예보 · 시작/);
});

test('Official closures expire separately from forecast and AIS samples', () => {
    hour = Date.parse('2026-12-28T11:00:00Z')/1000;
    const p = X.wxPorts().find(s => s.portid === 'port867');
    const s = X.peek('port_weather_v1.json').ports[p.portid];
    const at='2026-12-28T10:00:00Z';
    s.winter={at,code:'FIOUL',events:[{kind:'closed',start:at,end:'2026-12-28T12:00:00Z',detail:'<test>'}]};
    s.radar={at,cargo:3,bulk:2,anchor:1,unclassifiedAnchor:1,buckets:{'4만 미만':1}};
    const detail=()=>X.wxDetails(p,'weather');
    assert.match(X.wxSummary([p],'weather'),/항만 폐쇄/);
    assert.doesNotMatch(detail(),/<test>/);
    assert.match(detail(),/4만 미만 1척/);
    hour+=3600;
    assert.match(X.wxSummary([p],'weather'),/폐쇄 공지 종료 · 재개 미확인/);
    hour+=30*3600;
    assert.doesNotMatch(detail(),/항만 폐쇄|4만 미만 1척/);
    assert.match(detail(),/공지 조회 기한 만료/);
});

test('Forecast respects the observation, conflict and Korean target date', () => {
    hour = Date.parse('2026-12-28T14:00:00Z')/1000;
    const p = X.wxPorts().find(s => s.portid === 'port154');
    const s = X.peek('port_weather_v1.json').ports[p.portid];
    s.report={scope:'황화',day:'2026-12-28',count:32,ref:'26122817/B9619C5709798D96',
        flow:{inbound:61,stock:176},forecast:[{day:3,as_of:'2026-12-28',observed:'2026-12-28',
        target:'2026-12-31',estimate:34,low:16,high:51,mae:11,baseline:12,n:33,trend:'방향 불확실'}]};
    const detail=()=>X.wxDetails(p,'weather');
    assert.match(detail(),/정박선 전망 · 방향 불확실<br>3일 후 34척/);
    assert.match(detail(),/재고 176 만 톤/);
    s.report.comparison='26122817/0000000000000000';
    assert.doesNotMatch(detail(),/정박선 전망|재고 176/);
    delete s.report.comparison;
    hour+=3600;
    assert.doesNotMatch(detail(),/정박선 전망/);
});

test('Baltic ports distinguish no sample from zero anchors and insufficient classification', () => {
    hour=Date.parse('2026-12-29T00:00Z')/1000;
    const p=X.wxPorts().find(s=>s.portid==='port1150');
    const s=X.peek('port_weather_v1.json').ports[p.portid];
    const at='2026-12-28T23:10:00Z';
    s.aisSource={code:'RULED',at};
    s.radar=null;
    const detail=()=>X.wxDetails(p,'weather');
    assert.match(detail(),/일치 표본 없음/);
    assert.doesNotMatch(detail(),/이 중 정박 0척/);
    s.radar={at,bulk:2,cargo:3,anchor:0,buckets:{},unclassifiedAnchor:1};
    assert.match(detail(),/이 중 정박 0척/);
    assert.match(detail(),/증감을 보류/);
    Object.assign(s.radar,{anchor:9,unclassifiedAnchor:0,stats:{base:5,n:14,label:'정박 증가'}});
    assert.match(detail(),/같은 시간대 14일 중앙값 5척 · 정박 증가/);
    hour+=31*3600;
    assert.doesNotMatch(detail(),/이 중 정박 9척/);
    assert.match(detail(),/AIS 표본 만료/);
});

test('Historical checks do not count as verified post-issue observations', () => {
    hour=Date.parse('2026-12-29T00:00Z')/1000;
    const p=X.wxPorts().find(s=>s.portid==='port154');
    const s=X.peek('port_weather_v1.json').ports[p.portid];
    s.report={scope:'황화',day:'2026-12-28',count:32,ref:'26122817/B9619C5709798D96',
        forecast:[{day:3,as_of:'2026-12-29',observed:'2026-12-28',target:'2027-01-01',
            estimate:34,low:15,high:52,mae:11,baseline:12,n:34,trend:'방향 불확실'}]};
    s.report.replay=[{day:3,n:21,mae:11.9,baseline:12.48,hits:17,through:'2026-12-28'}];
    const detail=()=>X.wxDetails(p,'weather');
    assert.match(detail(),/과거 일보 검증/);
    assert.match(detail(),/예상 범위 안에 든 관측 17건/);
    assert.match(detail(),/발표 후 대조 · 아직/);
    s.report.verification={metrics:[{day:3,n:1,through:'2027-01-01'}]};
    assert.match(detail(),/1건 · 표본 축적 중/);
});

test('NSW time horizon and reported rotation stay distinct, old RBCT lists are dated',()=>{
    hour=Date.parse('2026-12-28T22:00Z')/1000;
    const p=X.wxPorts().find(x=>x.portid==='port816');
    const s=X.peek('port_weather_v1.json').ports[p.portid];
    const at=new Date(hour*1000).toISOString();
    s.movements={at,url:'https://www.portauthoritynsw.com.au/',events:[[hour-1,1,'K1'],[hour+600,1,'K4'],[hour+90000,0,'K4']],plans:[]};
    const detail=()=>X.wxDetails(p,'weather');
    assert.match(detail(),/24시간 내 입항 1건 · 출항 0건/);
    hour+=31*3600;
    assert.match(detail(),/벌크선 일정 만료/);
    s.movements={at,url:'https://africaports.co.za/',day:'2026-12-11',listed:['301','306']};
    assert.match(detail(),/2026-12-11 과거 기록/);
});

test('Regional schedules expire independently and never reuse a failed observation as current',()=>{
    hour=Date.parse('2026-12-28T23:00:00Z')/1000;
    const p=X.wxPorts().find(x=>x.portid==='port190');
    const s=X.peek('port_weather_v1.json').ports[p.portid];
    const at=new Date(hour*1000).toISOString();
    const detail=()=>X.wxDetails(p,'weather');
    s.regional={kind:'southern',at,days:1,anchor:3,inside:2,plans:[hour+9000],due:[hour+3000],url:'https://invalid.test/'};
    assert.match(detail(),/벌크선 정박 3척/);
    assert.match(detail(),/가장 빠른 접안 예정/);
    assert.doesNotMatch(detail(),/invalid.test/);
    s.regional.fallback=true;
    assert.match(detail(),/갱신 실패 · 이전 수집/);
    assert.doesNotMatch(detail(),/가장 빠른 접안 예정/);
    s.regional={kind:'santos',at,windows:[[hour-3600,hour+60,3,2]]};
    assert.match(detail(),/전체 3건 중 건화물 확인 2건/);
    hour+=90;
    assert.match(detail(),/접안 예정표 만료/);
    assert.doesNotMatch(detail(),/건화물 확인 2건/);
});

test('Offshore list distinguishes elapsed and completed intervals, expires by source time',()=>{
    hour=Date.parse('2026-12-29T01:00Z')/1000;
    const p=X.wxPorts().find(x=>x.portid==='port885');
    const s=X.peek('port_weather_v1.json').ports[p.portid];
    const detail=()=>X.wxDetails(p,'weather');
    const at=new Date(hour*1000).toISOString();
    const observed=new Date((hour-3600)*1000).toISOString();
    s.lineup={kind:'appa',at,observed,anchor:8,timed:7,over7:2,daysOffshore:3.8,
        sizes:{'4만 미만':4},days:2,used:3,pairs:4,arrivalToBerth:4.1,inside:7,offshore:11,url:'https://bad.test/'};
    assert.match(detail(),/도착 후 경과 중앙값 3.8일/);
    assert.match(detail(),/도착~접안 중앙값 4.1일/);
    assert.doesNotMatch(detail(),/bad.test/);
    assert.match(X.wxSummary([p],'weather'),/수집 당시 접안 기상 평가 가능/);
    hour+=29*3600;
    assert.match(detail(),/외항 명단 · 과거 기록/);
    assert.doesNotMatch(X.wxSummary([p],'weather'),/건화물 외항 8척/);
});

test('Regional coverage separates airport observations and expiring ship lists',()=>{
    hour=Date.parse('2026-12-29T01:00Z')/1000;
    const p=X.wxPorts().find(x=>x.portid==='port391');
    const s=X.peek('port_weather_v1.json').ports[p.portid];
    const at=new Date(hour*1000).toISOString();
    s.regional={at,observed:at,kind:'geraldton',anchor:3,ore:1,wheat:2,inside:6};
    s.station={at,km:10,code:'YGEL',wind:6,visibilityKm:9.7,lowerBound:true};
    s.coverage={station:true,history:[['2026-12-29',1,1,1]]};
    const detail=()=>X.wxDetails(p,'weather');
    assert.match(detail(),/정박 중 철광석 1척 · 밀 2척/);
    assert.match(detail(),/시정 약 9.7 km 이상/);
    assert.match(detail(),/자료 3\/3종/);
    hour+=3*3600;
    assert.match(detail(),/과거 관측/);
    hour+=28*3600;
    assert.match(detail(),/제럴턴 선박 명단 · 과거 기록/);
});

test('Queensland anchor counts name the source, keep the limits and expire',()=>{
    const file=X.peek('port_weather_v1.json'), saved=file.checked_at;
    hour=Date.parse('2026-12-31T01:00Z')/1000;
    const at=new Date(hour*1000).toISOString();
    file.checked_at=at;
    for (const [pid,name] of [['port458','헤이포인트'],['port398','글래드스톤'],['port0','애벗포인트']]) {
        const p=X.wxPorts().find(x=>x.portid===pid), s=file.ports[pid];
        s.regional={kind:'qships',at,observed:at,anchor:32,inside:4,unknown:0,elapsed:6.9,url:'https://qships.tmr.qld.gov.au/webx/'};
        s.queue={version:1,scope:name+' · 벌크선 정박',day:'2026-12-31',live:true,n:90,cuts:[24,33,35,37],base:29,
            count:32,grade:2,samples:[['2026-12-30',31],['2026-12-31',32]],metrics:[],records:[],outlook:[]};
        const detail=()=>X.wxDetails(p,'weather');
        assert.match(detail(),/벌크선 정박 32척 · 접안 4척/);
        assert.match(detail(),/도착 후 경과 중앙값 6.9일/);
        assert.match(detail(),/href="https:\/\/qships\.tmr\.qld\.gov\.au\/webx\/"/);
        assert.match(detail(),/정박 사유와 앞으로 기다릴 시간은 확인되지 않습니다/);
        assert.match(detail(),/등급 산정 가능/);
        assert.doesNotMatch(detail(),/선종을 확인하지 못한/);
        s.regional.unknown=1;
        assert.match(detail(),/선종을 확인하지 못한 정박선 1척은 제외/);
        hour+=31*3600;
        assert.match(detail(),/퀸즐랜드 재항 명단 · 과거 기록/);
        assert.doesNotMatch(detail(),/등급 산정 가능/);
        hour-=31*3600;
    }
    file.checked_at=saved;
});

test('Korean ships in port and Indonesian coal stays are named for what they are',()=>{
    const file=X.peek('port_weather_v1.json');
    hour=Date.parse('2026-12-31T01:00Z')/1000;
    const at=new Date(hour*1000).toISOString();
    file.checked_at=at;
    let p=X.wxPorts().find(x=>x.portid==='port432'), s=file.ports.port432;
    const detail=()=>X.wxDetails(p,'weather');
    s.regional={kind:'portmis',at,stock:14,waiting:8,cargo:{fuel:4,ore:5,other:5},stay:4,stays:71,url:'https://new.portmis.go.kr/portmis/'};
    s.queue={version:1,scope:'광양 · 재항 벌크선(1만 GT 이상)',day:'2026-12-31',live:true,n:90,cuts:[8,12,15,17],base:10,count:14,grade:3,
        samples:[['2026-12-30',14],['2026-12-31',14]],metrics:[],records:[],outlook:[]};
    assert.match(detail(),/재항 14척 중 정박지 8척/);
    assert.match(detail(),/연료\(석탄 등\) 4척 \/ 광석·슬래그 5척 \/ 기타·미기재 5척/);
    assert.match(detail(),/척수 출처<\/span><a href="https:\/\/new\.portmis\.go\.kr\/portmis\/"[^>]*>해양수산부 PORT-MIS/);
    assert.match(detail(),/재항 벌크선\(1만 GT 이상\)/);
    p=X.wxPorts().find(x=>x.portid==='port1137'); s=file.ports.port1137;
    s.regional={kind:'inaport',at,day:'2026-12-30',start:'2026-12-24',end:'2026-12-30',n:30,sizes:{'6.5~10만':30},
        coal:{n:25,days:6.5,base:4.8,weeks:12,label:'평소보다 김',loads:[]},url:'https://monitoring-inaportnet.dephub.go.id/monitoring/byPort/IDSRI/ln/2026/12'};
    assert.match(detail(),/석탄선 체류 6.5일<\/b> · 최근 7일 출항 25척/);
    assert.match(detail(),/직전 12주 중앙값 4.8일 · 평소보다 김/);
    assert.match(detail(),/대기와 선적 시간을 합친 값/);
    s.regional.coal={n:3,loads:[]};
    assert.doesNotMatch(detail(),/석탄선 체류/);
});

test('Every congestion count shows its source and the age of the data',()=>{
    const file=X.peek('port_weather_v1.json'), original=JSON.parse(read('public/data/port_weather_v1.json'));
    hour=Date.parse(original.checked_at)/1000;
    let checked=0;
    for (const [pid,site] of Object.entries(original.ports)) {
        if (!site.queue?.live) continue;
        file.ports[pid]=site;
        const html=X.wxDetails(X.wxPorts().find(x=>x.portid===pid),'weather');
        assert.match(html,/척수 출처<\/span><a href="https:\/\//,site.name);
        assert.match(html,/자료 기준(일)? <b>20\d\d-|원문에 기준 시각 없음<br>수집 20\d\d-/,site.name);
        checked++;
    }
    assert.ok(checked>=10,`ports checked: ${checked}`);
    const at=new Date(hour*1000).toISOString(), observed=new Date((hour-5*3600)*1000).toISOString();
    const s=file.ports.port458, p=X.wxPorts().find(x=>x.portid==='port458');
    s.regional={kind:'qships',at,observed,anchor:33,inside:4,unknown:0,elapsed:6,url:'https://qships.tmr.qld.gov.au/webx/'};
    s.queue={version:1,scope:'t',day:at.slice(0,10),live:true,n:90,cuts:[24,32,35,37],base:29,count:32,grade:3,
        samples:[],metrics:[],records:[],outlook:[],fixedAt:observed,latest:{at,count:33}};
    const block=()=>/<div class="rm-wx-src rm-queue-src">.*?<\/div>/s.exec(X.wxDetails(p,'weather'))[0];
    assert.match(block(),/QSHIPS ↗/);
    assert.match(block(),/\(5시간 전\)/);
    assert.match(block(),/기준 관측 32척은 .* 최근 33척/);
    assert.doesNotMatch(block(),/과거 기록/);
    hour+=50*3600;
    assert.match(block(),/\(2일 전\) · 과거 기록/);
    s.regional.url='https://bad.test/';
    assert.doesNotMatch(X.wxDetails(p,'weather'),/rm-queue-src/);
});

test('Congestion pressure expires and historical replay is separate from verification',()=>{
    const file=X.peek('port_weather_v1.json');
    hour=Date.parse(file.checked_at)/1000;
    const p=X.wxPorts().find(x=>x.portid==='port883');
    const site=file.ports[p.portid], original=site.queue, saved=site.bulletin;
    const day=new Date(hour*1000).toISOString().slice(0,10);
    site.queue={scope:'대기선',day,n:40,count:11,base:6,grade:4,cuts:[2,8,10,14],
        live:true,records:[],metrics:[],replay:[{h:3,n:14,graded:14,hits:7,mae:2,baseline:3,
            direction:9,alarms:2,confirmed:1,missed:3,through:day}]};
    site.bulletin={kind:'paradip',day,ready:11,anchor:13,coal:8,at:file.checked_at,url:'https://invalid.example/'};
    const detail=()=>X.wxDetails(p,'weather');
    assert.match(detail(),/혼잡도 추정 · 혼잡/);
    assert.match(detail(),/사후 관측이 아직 없습니다/);
    assert.match(detail(),/놓침 3건/);
    assert.doesNotMatch(detail(),/invalid.example/);
    assert.match(X.wxSummary([p],'weather'),/혼잡도 혼잡/);
    site.queue.jump={delta:6,threshold:4,pairs:23};
    site.queue.jumps=[{day,count:11,delta:6,busy:10,target:day,actual:10}];
    assert.match(detail(),/다음 날 혼잡 이상 1건/);
    site.queue.jumps[0].excluded=true;
    assert.doesNotMatch(detail(),/급증 다음 날/);
    site.bulletin.expected3=14;
    site.queue.replay[0].trials={scheduled:{n:12,confirmed:1,missed:3,false:4,severeMissed:1,cost:15,point:14,persistence:14,silent:14}};
    const scheduled=site.queue.replay[0].trials.scheduled;
    scheduled.adjusted={n:10,original:{false:4,confirmed:1,missed:3,severeMissed:1,cost:15},
        false:1,confirmed:0,missed:4,severeMissed:1,cost:15,silent:14};
    assert.match(detail(),/입항 일정 포함 · 12건/);
    assert.match(detail(),/보정 · 같은 10건 비교/);
    assert.match(detail(),/오경보 4 → 1건 · 적중 1 → 0건/);
    assert.match(detail(),/오경보 4건 · 놓침 3건/);
    assert.match(detail(),/입항 예정 MV 14척/);
    assert.match(detail(),/전일 대비 6척 급증/);
    assert.match(X.wxSummary([p],'weather'),/혼잡도 혼잡 · 급증/);
    hour+=31*3600;
    assert.doesNotMatch(detail(),/전일 대비 6척 급증/);
    assert.doesNotMatch(X.wxSummary([p],'weather'),/혼잡도 혼잡/);
    assert.match(detail(),/혼잡도 추정 · 판단 보류/);
    site.queue=original; site.bulletin=saved;
});

test('Durban mixed AIS stays separate and expires',()=>{
    const file=X.peek('port_weather_v1.json');
    hour=Date.parse(file.checked_at)/1000;
    const p=X.wxPorts().find(x=>x.portid==='port311');
    const site=file.ports[p.portid],saved=site.durbanSample;
    const detail=()=>X.wxDetails(p,'weather');
    site.durbanSample={at:file.checked_at,ageMinutes:10,anchored:17,quay:34,moving:15};
    assert.match(detail(),/수집 당시 정박 17척/);
    assert.match(detail(),/벌크 혼잡도 산정에서 제외/);
    site.durbanSample.ageMinutes=8640;
    assert.doesNotMatch(detail(),/수집 당시 정박 17척/);
    site.durbanSample.ageMinutes=10;
    hour+=3700;
    assert.doesNotMatch(detail(),/수집 당시 정박 17척/);
    site.durbanSample=saved;
});

test('Fixed daily count, live reading, paired service outcomes and archived visits',()=>{
    const data=X.peek('port_weather_v1.json');
    hour=Date.parse(data.checked_at)/1000;
    const site=data.ports.port190;
    const original=site.queue;
    const p=X.wxPorts().find(x=>x.portid==='port190');
    const render=()=>X.wxDetails(p,'weather');
    const event={hits:1,cases:2,n:4};
    site.queue={...original,count:4,fixedAt:null,latest:{count:5,at:data.checked_at},verification:[
        {h:3,entered:event,jumped:event,service:{issued:5,paired:4,unavailable:1,corrected:0,overdue:0,
        scores:{combined:{confirmed:1,false:1,missed:1,severeMissed:0,cost:4,entered:event,jumped:event}}}}]};
    assert.match(render(),/고정 표본 4척/);
    assert.match(render(),/최근 관측 5척/);
    assert.match(render(),/급증일과 겹친 경보 1\/2건/);
    assert.doesNotMatch(render(),/undefined/);
    site.queue=original;
    const fi=X.wxPorts().find(x=>x.portid==='port597');
    const f=data.ports[fi.portid];
    const ref=f.visitReference;
    f.visitReference={at:data.checked_at,issued:data.checked_at,departures56:10,turnover:[]};
    assert.match(X.wxDetails(fi,'weather'),/당시 56일 출항 10건/);
    f.visitReference=ref;
});

test('Terminal reports, zero calls and ice orders retain their own scope and date',()=>{
    const file=X.peek('port_weather_v1.json');
    hour=Date.parse(file.checked_at)/1000;
    const draw=id=>X.wxDetails(X.wxPorts().find(p=>p.portid===id),'weather');
    const old={...file.ports};
    try {
        const ru=file.ports.port1374={...old.port1374,queue:null,activity:{...old.port1374.activity,
            end:'2026-12-18',dailyBulk:{week:0,last:'2026-12-05',days:4,previous:[1,1,1,1,2,2,2,2]}}};
        assert.match(draw('port1374'),/건화물 기항 0회/);
        assert.match(draw('port1374'),/중앙값 1.5회/);
        delete ru.activity.dailyBulk;
        assert.doesNotMatch(draw('port1374'),/건화물 기항 0회/);
        const za=file.ports.port1099={...old.port1099,queue:null,saWeekly:{at:file.checked_at,rows:[
            {day:'2026-12-13',coal:216000,terminal:'RBCT',url:'https://ewc.org.za/wp-content/uploads/2026/12/BUSA-Cargo-Movement-Update-2026-12-13.pdf'}]}};
        assert.match(draw('port1099'),/2026-12-13 · 과거 기록/);
        assert.match(draw('port1099'),/21.6만 톤/);
        assert.doesNotMatch(draw('port1099'),/rm-queue-grade|undefined/);
        za.saWeekly.rows[0].url='https://example.org/report.pdf';
        assert.doesNotMatch(draw('port1099'),/21.6만 톤/);
        file.ports.port187={...old.port187,iceNotices:{at:file.checked_at,items:[
            {day:'2026-12-29',zone:'1',action:'introduce',number:35,url:'https://ampvanino.ru/wp-content/uploads/2026/12/35-kmp.pdf'}]}};
        assert.match(draw('port187'),/1구역 · 빙해 운항 제한 도입/);
        const ais=file.ports.port1095={...old.port1095,aisSource:{code:'TEST'},
            radar:{...old.port1095.radar,buckets:{},at:file.checked_at,bulk:2,cargo:3,anchor:2,unclassifiedAnchor:1},
            queue:{...old.port1095.queue,live:true,count:2,n:4,day:file.checked_at.slice(0,10),grade:4}};
        assert.match(draw('port1095'),/정박선 선종 확인 필요/);
        assert.doesNotMatch(draw('port1095'),/혼잡도 추정 · 혼잡/);
        ais.radar.unclassifiedAnchor=0;
        ais.queue.grade=null;
        assert.match(draw('port1095'),/비교 표본 4\/30일/);
    } finally {
        Object.assign(file.ports,old);
    }
});

test('Repeated anchors expire, berth bands sum calls once and open verification dates omit estimates',()=>{
    const file=X.peek('port_weather_v1.json');
    hour=Date.parse(file.checked_at)/1000;
    const sites={...file.ports};
    const draw=id=>X.wxDetails(X.wxPorts().find(p=>p.portid===id),'weather');
    try {
        const u=file.ports.port1095={...sites.port1095,radar:{...sites.port1095.radar,at:file.checked_at,
            buckets:{},cargo:6,bulk:5,anchor:5,otherAnchor:0,unclassifiedAnchor:0,repeat:{matched:3,over24:2,over48:1,longest:52}}};
        assert.match(draw('port1095'),/반복 정박 관측 3\/5척/);
        assert.match(draw('port1095'),/48시간 이상 1척/);
        u.radar.repeat={matched:1,over24:0,over48:0,longest:0};
        assert.match(draw('port1095'),/첫 관측부터 최장 1시간 미만/);
        u.radar.at='2020-01-01T00:00:00Z';
        assert.doesNotMatch(draw('port1095'),/반복 정박 관측/);
        // Since 2027 last year's berth record is kept apart as visitReference; not what is tested here.
        const k=file.ports.port597={...sites.port597,visitReference:undefined,portnet:{...sites.port597.portnet,
            at:file.checked_at,issued:file.checked_at,version:2,coverageDays:168,windows:[],overlaps:[],
            turnover:['A','B'].flatMap(area=>['전체','4만 미만'].map(size=>({area,berth:'17',size,n:5,daily:0.03,hours:15})))}};
        assert.match(draw('port597'),/실적 선석 2개<br>168일 출항 10회 · 일평균 0.06회/);
        k.portnet.coverageDays=12;
        k.portnet.turnover=[];
        assert.doesNotMatch(draw('port597'),/실적 선석/);
        const q=sites.port154.queue;
        file.ports.port154={...sites.port154,queue:{...q,records:[],auditWindows:[
            {h:3,graded:0,nextTarget:'2027-01-01',awaiting:2,late:0,excluded:0,blockers:['sample']},
            {h:5,graded:31,nextTarget:null,awaiting:0,late:2,excluded:1,blockers:['error','cost']},
        ]}};
        const view=draw('port154');
        assert.match(view,/다음 대조일 2027-01-01 · 관측 대기 2건/);
        assert.match(view,/공개 보류 · 등급 검증 30건 필요/);
        assert.match(view,/미수신 2건 · 정정 제외 1건/);
        assert.doesNotMatch(view,/undefined/);
    } finally {
        Object.assign(file.ports,sites);
    }
});

test('Port board filters reflect live grades and show separate weather and congestion horizons',()=>{
    const file=X.peek('port_weather_v1.json');
    const saved=file.ports.port1195;
    const t=Date.parse(file.checked_at)/1000;
    hour=t;
    const today=new Date(hour*1000+32400000).toISOString().slice(0,10);
    const site={
        ...saved, name:'테스트 <항만>', iso:'CHN', start:Math.floor(hour/3600)*3600, fallback:false,
        hours:Array.from({length:190},()=>[4,6,1000,1,5,0,0,[]]),
        report:null, activity:null,
        queue:{
            day:today,grade:4,live:true,count:10,n:32,scope:'대기선',cuts:[3,7,9,13],
            samples:[['2026-12-01',0],[today,10]],records:[],metrics:[],
            auditWindows:[{h:3,nextTarget:'2027-01-02',graded:4,blockers:['sample']}],
            outlook:[{h:3,issued:today,grade:5}]
        }
    };
    site.hours[0][5]=3;
    site.hours[168][5]=1;
    try {
        file.ports.port1195=site;
        const p=X.wxPorts().find(x=>x.portid==='port1195');
        const summary=()=>X.wxSummary([p],'weather');
        const draw=()=>X.wxDetails(p,'weather');
        assert.match(summary(),/data-port-risk="true" data-port-grade="4"/);
        assert.match(summary(),/중국 CHN/);
        assert.match(summary(),/테스트 &lt;항만&gt;/);
        assert.match(summary(),/현재 접안.*7일 후 하루.*혼잡도/s);
        assert.match(draw(),/data-rm-wday="3"/);
        assert.match(draw(),/data-rm-forecast-day="7"/);
        assert.match(draw(),/최근 2회 관측/);
        assert.match(draw(),/3일 후<\/b><strong>심각/);
        site.queue.live=false;
        assert.match(summary(),/data-port-grade="0"/);
        assert.doesNotMatch(draw(),/3일 후<\/b><strong>심각|최근 2회 관측/);
        site.hours.length=30;
        assert.doesNotMatch(draw(),/data-rm-wday="7"/);
    } finally {
        file.ports.port1195=saved;
    }
});

test('Forecast scores show counts, pending dates and nothing without a score file', async () => {
    const file = X.peek('port_score_v1.json');
    assert.equal(file.schema, 'port_score_v1');
    const saved = { ...file };
    const ports = X.wxPorts();
    try {
        Object.assign(file, {
            since: '2026-12-28', stations: 20, stage: [],
            wind: [{ lead: 1, n: 40, error: 1.23, same: 39, events: 0, hits: 0, false: 0 }],
            calls: { ports: 6, through: '2026-12-25', roughHours: 12, rough: { days: 14, calls: 21, usual: 106.1 }, partly: { days: 2, calls: 3, usual: 9 } },
            queue: [], ports: { port816: { wind: [], stage: [{ lead: 3, n: 4, same: 2, hits: 1, events: 2, false: 0 }] } },
        });
        const html = X.wxSummary(ports, 'weather');
        assert.match(html, /1일 전<\/td><td>1\.2 m\/s<\/td><td>40번 중 39번<\/td><td>없었음/);
        assert.match(html, /7일 전<\/td><td>01\/04부터/);
        assert.match(html, /80% 적음/);
        assert.doesNotMatch(html, /그보다 짧았던 날|혼잡도 · 7일 뒤 척수/); // too few ships to compare, no replay
        assert.doesNotMatch(X.wxSummary(ports, 'coal'), /rm-score/);
        assert.match(X.wxDetails(ports.find((p) => p.portid === 'port816'), 'weather'), /이 항만의 예보 성적/);
        assert.doesNotMatch(X.wxDetails(ports.find((p) => p.portid === 'port154'), 'weather'), /이 항만의 예보 성적/);
        file.schema = 'other';
        assert.doesNotMatch(X.wxSummary(ports, 'weather'), /rm-score/);
    } finally {
        Object.assign(file, saved);
    }
});

test('Weather source links open the grid cell and model the port uses', async () => {
    await X.loadPorts();
    const ports = X.peek('port_weather_v1.json').ports;
    const links = (id) => [...X.wxDetails(X.wxPorts().find((p) => p.portid === id), 'weather').split('rm-wx-src')[1].split('</div>')[0].matchAll(/href="([^"]+)"/g)]
        .map((m) => new URL(m[1].replace(/&amp;/g, '&')));
    const [id, site] = Object.entries(ports).find(([, s]) => s.station && s.sea_grid && s.waveModel !== 'meteofrance_wave');
    const [air, sea, metar] = links(id);
    assert.equal(Number(air.searchParams.get('latitude')), site.air_grid[1]);
    assert.equal(Number(sea.searchParams.get('longitude')), site.sea_grid[0]);
    assert.equal(sea.searchParams.get('models'), 'ecmwf_wam');
    assert.equal(air.hash + sea.hash, '#api_response#api_response');
    assert.equal(metar.searchParams.get('ids'), site.station.code);
    const [other] = Object.entries(ports).find(([, s]) => s.waveModel === 'meteofrance_wave' && !s.station);
    assert.equal(links(other).length, 2);
    assert.equal(links(other)[1].searchParams.get('models'), 'meteofrance_wave');
});

test('A port answers with weather, queue, cargo and its own lanes in any commodity view',async()=>{
    const file=X.peek('port_weather_v1.json');
    const fresh=JSON.parse(read('public/data/port_weather_v1.json'));
    hour=Date.parse(fresh.checked_at)/1000;
    hour-=hour%3600;
    const at=new Date(hour*1000).toISOString();
    file.checked_at=at;
    const row=[4.3,8,20000,1.8,9,2,1,['wave']];
    for (const [pid,name] of [['port915','포항'],['port1338','울산'],['port1020','프리모르스크'],['port1374','보스토치니']]) {
        file.ports[pid]={...fresh.ports[pid],start:hour,hours:Array.from({length:222},()=>row),fallback:undefined};
        const p={...X.findPort(pid)};
        for (const seg of ['crude','coal','weather','lng']) assert.ok(X.portHtml(p,[],seg,seg).includes('rm-glance'),name);
        const html=X.portGlance(p,x=>x);
        assert.match(html,/어려움<\/b> 바람 4.3 m\/s · 파고 1.8 m/,name);
        assert.match(html,/이유 · 높은 파도 1.8 m/);
        assert.doesNotMatch(html,/취급 화물 자료 없음|항로 자료 없음|불러오는 중/);
    }
    const lanes=id=>X.portLanes(X.findPort(id),400);
    assert.ok(lanes('port915').some(l=>!l.out && l.pair.segment==='iron_ore' && l.pair.origin==='AUS'));
    assert.ok(lanes('port915').every(l=>l.to.id==='KOR_POH' || l.from.id==='KOR_POH'));
    // Oil leaves the Baltic node from Primorsk, coal from Ust-Luga.
    assert.ok(lanes('port1020').length && lanes('port1020').every(l=>['crude','products','lng','lpg'].includes(l.pair.segment)));
    assert.ok(lanes('port1095').length && lanes('port1095').every(l=>!['crude','products','lng','lpg'].includes(l.pair.segment)));
    // A harbour the lane model does not name gets no line by distance.
    assert.equal(lanes('port1311').length,0);
    assert.match(X.portGlance(X.findPort('port1311'),x=>x),/항로 자료 없음/);
    const none=X.allPorts().find(p=>!file.ports[p.portid]);
    assert.match(X.portGlance(none,x=>x),/아직 날씨를 수집하지 않습니다/);
    assert.match(X.portGlance(none,x=>x),/자료를 확보하지 못했습니다/);
});

test('Oil and gas loading ports show forecast values of their area, never a level',()=>{
    const file=X.peek('cargo_weather_v1.json');
    assert.equal(file.schema,'cargo_weather_v1');
    hour=Date.parse('2027-01-02T01:00Z')/1000;
    const row=[7.2,11,20000,0,1.3,6];
    file.ports['lane:SAU']={point:[50.2,26.65],start:hour,sea_grid:[50,26,5],hours:Array.from({length:54},()=>row)};
    const sau=X.findPort('lane:SAU');
    const html=X.portHtml(sau,[],'oil','crude');
    assert.match(html,/바람 7.2 m\/s · 파고 1.3 m/);
    assert.match(html,/앞바다 예보 · 접안 기준이 확인되지 않아/);
    assert.doesNotMatch(X.portGlance(sau,x=>x),/rm-wx-grade/);
    file.ports['lane:SAU'].hours[0]=[7.2,11,20000,0,null,null];
    assert.match(X.portGlance(sau,x=>x),/파고 없음/);
    hour+=31*3600;
    assert.match(X.portGlance(sau,x=>x),/아직 날씨를 수집하지 않습니다|받지 못했습니다/);
    // A shared loading area with a bulk site uses that site.
    assert.match(X.portGlance(X.findPort('lane:KOR_ULS'),x=>x),/혼잡도/);
    delete file.ports['lane:SAU'];
});
