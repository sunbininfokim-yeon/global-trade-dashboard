export const validateStability=(d,board,today)=>{
 if(d==null)return;
 const fail=()=>{throw new Error('이스라엘 출범·조기총선 점검 근거를 확인하지 못했습니다.');};
 const day=s=>typeof s==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(s)&&Number.isFinite(Date.parse(s))&&new Date(s).toISOString().slice(0,10)===s;
 if(d.schema!=='israel_government_stability_v1'||d.cycle!==board.cycle||d.status!=='sworn_in'||d.review_status!=='reported'||d.official_event_verified!==false
  ||!day(d.reviewed_on)||d.reviewed_on>today||!day(d.sworn_in_date)||d.sworn_in_date>d.reviewed_on||['elections_called','next_election_date','collapse_probability'].some(k=>d[k]!==null)||!d.sources)fail();
 const safe=s=>{try{const u=new URL(s);return u.protocol==='https:'&&!u.username&&!u.password;}catch{return false;}};
 if(Object.values(d.sources).some(s=>!safe(s.url)||typeof s.body_opened!=='boolean'||typeof s.evidence_eligible!=='boolean'||!day(s.checked_on)||s.checked_on>d.reviewed_on||(s.evidence_eligible&&!s.body_opened)))fail();
 const refs=r=>Array.isArray(r.source_ids)&&r.source_ids.length&&r.source_ids.every(id=>d.sources[id]?.body_opened&&d.sources[id]?.evidence_eligible);
 if(!refs({source_ids:d.event_source_ids}))fail();
 const v=d.vote;
 if(v?.date!==d.sworn_in_date||['for_votes','against_votes','other'].some(k=>!Number.isInteger(v[k])||v[k]<0||v[k]>120)||v.for_votes+v.against_votes+v.other!==120||v.for_votes<=v.against_votes||v.abstentions!==null||v.absent!==null||!refs(v))fail();
 const known=new Set(board.lists.map(p=>p.id));
 for(const key of ['coalition_factions','outside_roles','key_ministers','risks','checkpoints','legal_paths'])if(!Array.isArray(d[key])||!d[key].length||d[key].some(r=>!refs(r)))fail();
 if(new Set(d.coalition_factions.map(f=>f.id)).size!==d.coalition_factions.length||d.coalition_factions.some(f=>typeof f.id!=='string'||!f.id.startsWith('isr26:')||known.has(f.id)||!Number.isInteger(f.members)||f.members<=0||f.members>120)
  ||!Number.isInteger(d.coalition_members)||d.coalition_members>120||d.coalition_factions.reduce((s,f)=>s+f.members,0)!==d.coalition_members)fail();
 if(new Set(d.outside_roles.map(r=>r.list_id)).size!==d.outside_roles.length||d.outside_roles.some(r=>!known.has(r.list_id)||!['outside_support','abstained'].includes(r.role)))fail();
 for(const key of ['risks','checkpoints','legal_paths'])if(new Set(d[key].map(r=>r.id)).size!==d[key].length)fail();
 if(d.checkpoints.some(c=>c.official_date_verified!==false||c.completion_status!=='unverified'||!['reported','agreement_relative'].includes(c.date_status)||(c.date_status==='reported'?!day(c.date):c.date!==null)))fail();
};
