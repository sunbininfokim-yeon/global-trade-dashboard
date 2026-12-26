import test from 'node:test';import assert from 'node:assert/strict';import {readFileSync} from 'node:fs';
import {readIsraelFixture} from './fixtures/israel-snapshot.mjs';
import {validateStability} from '../data/israel-stability.js';
import {validateIsraelBoard,seatPolls} from '../data/israel-analysis.js';
import {israelAnalysisHtml} from '../country-explorer/special/israel-analysis.js';
const board=JSON.parse(readIsraelFixture('israel_election_analysis_v1.json'));
const status=JSON.parse(readIsraelFixture('israel_election_analysis_status_v1.json'));
const read=name=>JSON.parse(readFileSync(new URL('../../../scripts/election_watch/tests/fixtures/israel/'+name,import.meta.url),'utf8'));
board.post_election=read('2026-10-31/post_election.json');board.government_formation=read('2026-12-07/government_formation.json');board.government_stability=read('2026-12-26/government_stability.json');
const today='2026-12-26';
test('inauguration leads and previous pending state is inside closed disclosure',()=>{
 validateIsraelBoard(board,status,today);const html=israelAnalysisHtml(board,{today});
 assert(html.indexOf('id="israel-current-government"')<html.indexOf('id="israel-formation-archive"'));
 assert.match(html,/<details id="israel-formation-archive"[^>]*><summary>/);
 assert(html.indexOf('id="israel-formation-archive"')<html.indexOf('아이젠콧, 정부 구성 성공 통보'));
 assert.match(html,/58 : 50/);assert.match(html,/2026-12-10/);
});
test('forecast is not inferred from confidence votes, factions or Arab parties',()=>{
 const d=board.government_stability;assert.equal(d.coalition_members,54);assert.equal(d.vote.for_votes,58);
 assert.deepEqual(d.outside_roles.map(r=>r.role),['outside_support','abstained']);
 const html=israelAnalysisHtml(board,{today});assert.match(html,/건설적 불신임/);assert.match(html,/즉시 총선은 아님/);
 assert.match(html,/보도상 날짜/);assert.match(html,/법정 기한과 별도/);assert.doesNotMatch(html,/붕괴 확률 [0-9]|조기총선 확률 [0-9]/);
 assert.equal(d.next_election_date,null);assert(seatPolls(board,{today}).every(r=>r.question_id==='reported_seats'));
});
test('unsupported date completion, numbers, probabilities and inaccessible evidence fail closed',()=>{
 for(const change of [d=>d.collapse_probability=80,d=>d.elections_called=true,d=>d.next_election_date='2027-08-10',d=>d.vote.abstentions=12,d=>d.vote.for_votes=62,d=>d.coalition_members=58,d=>d.checkpoints[0].date='2027-03-10',d=>d.checkpoints[1].official_date_verified=true,d=>d.risks[0].source_ids=['official-agreement-held'],d=>d.reviewed_on='2026-12-27']){
  const d=structuredClone(board.government_stability);change(d);assert.throws(()=>validateStability(d,board,today));
 }
});
test('party identities and risk text remain escaped',()=>{
 const b=structuredClone(board);b.government_stability.risks[0].facts_ko='<img src=x onerror=x>';
 b.government_stability.sources['jns-budget'].url='javascript:alert(1)';
 const html=israelAnalysisHtml(b,{today});assert.match(html,/&lt;img/);assert.doesNotMatch(html,/<img src=x|href="javascript:/);
});
