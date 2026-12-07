import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {readIsraelFixture} from './fixtures/israel-snapshot.mjs';
import {validateGovernment} from '../data/israel-government.js';
import {validateIsraelBoard,seatPolls} from '../data/israel-analysis.js';
import {israelAnalysisHtml} from '../country-explorer/special/israel-analysis.js';
const fixture=(name)=>JSON.parse(readFileSync(new URL('../../../scripts/election_watch/tests/fixtures/israel/'+name,import.meta.url),'utf8'));
const board=JSON.parse(readIsraelFixture('israel_election_analysis_v1.json'));
const status=JSON.parse(readIsraelFixture('israel_election_analysis_status_v1.json'));
board.post_election=fixture('2026-10-31/post_election.json');
board.government_formation=fixture('2026-12-07/government_formation.json');
const today='2026-12-07';
test('announcement leads and old results/procedures are in a closed archive',()=>{
 validateIsraelBoard(board,status,today);
 const html=israelAnalysisHtml(board,{today});
 assert(html.indexOf('id="israel-government"')<html.indexOf('id="israel-election-archive"'));
 assert.match(html,/<details id="israel-election-archive"[^>]*><summary>/);
 assert(html.indexOf('id="israel-election-archive"')<html.indexOf('id="israel-results"'));
 assert.match(html,/신임·선서 대기/);assert.match(html,/47<small>명/);assert.match(html,/현재 교섭단위 의석으로 덮어쓰지/);
 assert.equal(board.post_election.result_record.values.find(v=>v.list_id==='k26:דרך').seats,21);
 assert(seatPolls(board,{today}).every(r=>r.question_id==='reported_seats'));
});
test('reported factions and three outside roles are not confidence votes or a formed cabinet',()=>{
 const d=board.government_formation;
 assert.equal(d.factions.reduce((sum,f)=>sum+f.reported_members,0),47);
 assert.equal(d.confidence_vote.for_votes,null);assert.equal(d.government_formed,null);
 const html=israelAnalysisHtml(board,{today});
 assert.match(html,/외부 지지 보도/);assert.match(html,/외부 지원 가능성/);assert.match(html,/합의 미완료/);
 assert.doesNotMatch(html,/신임 찬성 66|새 총리로 취임|12월 13일 확정/);
});
test('unverified completion, event dates, sources and vote arithmetic fail closed',()=>{
 const changes=[d=>d.status='sworn_in',d=>d.government_formed=true,d=>d.confidence_vote.for_votes=66,d=>d.reported_base_members=66,d=>d.confidence_deadline='2026-12-13',d=>d.announcement_source_ids=['president-home'],d=>d.factions[0].id='k26:דרך',d=>d.reviewed_on='2026-12-08',d=>d.support_roles[1].role='cabinet_member'];
 for(const change of changes){const d=structuredClone(board.government_formation);change(d);assert.throws(()=>validateGovernment(d,board,today));}
});
test('new identity and source captions escape HTML and reject unsafe URLs',()=>{
 const b=structuredClone(board);b.government_formation.candidate_ko='<img src=x onerror=x>';
 b.government_formation.sources.calcalist.url='javascript:alert(1)';
 const html=israelAnalysisHtml(b,{today});assert.match(html,/&lt;img/);assert.doesNotMatch(html,/<img src=x|href="javascript:/);
});
