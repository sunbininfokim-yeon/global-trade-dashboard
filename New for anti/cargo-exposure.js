// 해운 › 초크포인트 › 해협 노출도: 나라별로 수입·수출 화물 중 몇 %가 어느 해협을
// 지나는지 계산한다. 새 데이터를 받지 않는다 -- 글로벌 화물 흐름이 이미 쓰는
// 벌크(bulk_trade_mix + bulk_lanes)와 컨테이너(global_trade_mix + global_lanes)
// 국가 쌍을 그 항로가 지나는 해협별로 다시 묶을 뿐이다.
//
// 분모는 그 나라의 해당 품목 교역 전체(육로·파이프라인 포함, 국가 쌍 목록에
// 오른 만큼)다. 분자는 그중 바닷길로 그 해협을 지나는 양이다. 해협이 막혔을 때
// 바다로 돌아갈 길이 없는 항로(no_alternative)는 '묶임', 나머지는 '우회'로 센다.
(function () {
  'use strict';

  // 희망봉은 막히는 곳이 아니라 다른 해협이 막혔을 때 돌아가는 길이라 뺀다.
  const SKIP_CORRIDORS = new Set(['cape_good_hope']);
  const CONTAINER = 'container';

  const arr = v => (Array.isArray(v) ? v : []);
  const num = v => (typeof v === 'number' && Number.isFinite(v) ? v : 0);

  const swapKey = key => {
    const [ends, variant] = String(key).split('#');
    const [a, b] = ends.split('|');
    return `${b}|${a}${variant ? `#${variant}` : ''}`;
  };

  const laneIndex = (lanes, keyOf) => {
    const map = new Map();
    arr(lanes?.lanes).forEach(l => map.set(keyOf(l), l));
    return key => map.get(key) || map.get(swapKey(key)) || null;
  };

  const blank = () => ({ total: 0, sea: 0, by: {} });

  // flows[dir][iso3][segment] = { total, sea, by: { corridor: { q, stranded, detour, nmq, nmBase, partners: { iso3: q } } } }
  const add = (flows, dir, iso, seg, fn) => {
    const byIso = flows[dir][iso] || (flows[dir][iso] = {});
    const row = byIso[seg] || (byIso[seg] = blank());
    fn(row);
  };

  const addCorridors = (row, lane, q, partner, onCorridor) => {
    if (!lane || !(q > 0)) return;
    arr(lane.corridors).forEach(c => {
      if (SKIP_CORRIDORS.has(c)) return;
      const cell = row.by[c] || (row.by[c] = { q: 0, stranded: 0, detour: 0, nmq: 0, nmBase: 0, partners: {} });
      cell.q += q;
      const detour = lane.closure_detours?.[c];
      if (detour?.no_alternative) cell.stranded += q;
      else {
        cell.detour += q;
        if (num(detour?.extra_nm) > 0) { cell.nmBase += q; cell.nmq += q * detour.extra_nm; }
      }
      cell.partners[partner] = (cell.partners[partner] || 0) + q;
      if (onCorridor) onCorridor(c);
    });
  };

  const build = ({ bulk, bulkLanes, container, containerLanes } = {}) => {
    const flows = { import: {}, export: {} };
    const names = {};
    const segments = [];
    const corridors = new Map();
    // laneFlows[corridor][segment] = Map(laneKey -> { lane, q }), import side only so each flow counts once.
    const laneFlows = {};
    // One row per sea leg (import side), for events that close several corridors at once.
    const records = [];
    const keepLane = (seg, lane, key, q) => c => {
      const bySeg = laneFlows[c] || (laneFlows[c] = {});
      const lanes = bySeg[seg] || (bySeg[seg] = new Map());
      const row = lanes.get(key) || { lane, q: 0 };
      row.q += q;
      lanes.set(key, row);
    };

    arr(bulk?.countries).forEach(c => { names[c.iso3] = c.name_ko; });
    arr(container?.countries).forEach(c => { names[c.iso3] = names[c.iso3] || c.name_ko; });
    [...arr(bulk?.corridors), ...arr(container?.corridors)].forEach(c => {
      if (!SKIP_CORRIDORS.has(c.id) && !corridors.has(c.id)) corridors.set(c.id, { id: c.id, name_ko: c.name_ko || c.id });
    });

    if (bulk) {
      const laneOf = laneIndex(bulkLanes, l => l.key);
      // Wheat, corn and soybeans are one segment here: national grain use is known only as a total.
      const parentOf = Object.fromEntries(arr(bulk.segments).map(s => [s.id, s.parent || s.id]));
      const parents = Object.fromEntries(arr(bulk.segment_parents).map(s => [s.id, s]));
      arr(bulk.segments).forEach(x => {
        const s = parents[x.parent] || x;
        if (!segments.some(y => y.id === s.id)) segments.push({ id: s.id, name_ko: s.name_ko, group: s.group, color: s.color, unit: 't' });
      });
      arr(bulk.pairs).forEach(p => {
        const seg = parentOf[p.segment] || p.segment;
        const total = num(p.t);
        const parts = arr(p.mix).length ? p.mix : (p.lane && p.sea_t ? [{ sea_t: p.sea_t, lane: p.lane }] : []);
        [['import', p.destination, p.origin], ['export', p.origin, p.destination]].forEach(([dir, iso, partner]) => {
          add(flows, dir, iso, seg, row => {
            row.total += total;
            parts.forEach(m => {
              row.sea += num(m.sea_t);
              const lane = laneOf(m.lane);
              if (dir === 'import' && lane && num(m.sea_t) > 0) records.push({ seg, origin: p.origin, dest: p.destination, q: num(m.sea_t), lane, key: lane.key, cls: m.class || p.class || null });
              addCorridors(row, lane, num(m.sea_t), partner, dir === 'import' && lane ? keepLane(seg, lane, lane.key, num(m.sea_t)) : null);
            });
          });
        });
      });
    }

    if (container) {
      const laneOf = laneIndex(containerLanes, l => `${l.a}|${l.b}`);
      segments.push({ id: CONTAINER, name_ko: '컨테이너 화물', group: 'container', color: '#38bdf8', unit: 'usd' });
      arr(container.pairs).forEach(p => {
        const usd = num(p.container_core_usd_annualized ?? p.container_core_usd);
        [['import', p.destination, p.origin], ['export', p.origin, p.destination]].forEach(([dir, iso, partner]) => {
          add(flows, dir, iso, CONTAINER, row => {
            row.total += usd;
            arr(p.legs).forEach(leg => {
              const lane = laneOf(`${leg.a}|${leg.b}`);
              const q = usd * num(leg.share);
              if (!lane || lane.overland) return;
              row.sea += q;
              if (dir === 'import' && q > 0) records.push({ seg: CONTAINER, origin: p.origin, dest: p.destination, q, lane, key: `${lane.a}|${lane.b}` });
              addCorridors(row, lane, q, partner, dir === 'import' ? keepLane(CONTAINER, lane, `${lane.a}|${lane.b}`, q) : null);
            });
          });
        });
      });
    }

    return { flows, names, segments, corridors: [...corridors.values()], laneFlows, records };
  };

  // One country's exposure table: a row per segment, a cell per corridor.
  const countryMatrix = (model, iso, dir = 'import') => {
    const rows = model.flows[dir]?.[iso] || {};
    return model.segments
      .filter(s => rows[s.id]?.total > 0)
      .map(s => {
        const row = rows[s.id];
        const cells = {};
        model.corridors.forEach(c => {
          const cell = row.by[c.id];
          if (!cell) return;
          cells[c.id] = {
            q: cell.q,
            share: cell.q / row.total,
            stranded_share: cell.stranded / row.total,
            avg_extra_nm: cell.nmBase > 0 ? cell.nmq / cell.nmBase : null,
            partners: Object.entries(cell.partners).sort((a, b) => b[1] - a[1])
          };
        });
        return { segment: s, total: row.total, sea: row.sea, cells };
      });
  };

  // Countries ranked by how much of one segment's trade crosses one corridor.
  const corridorRanking = (model, corridorId, segId, dir = 'import', { minTotal = 0 } = {}) => {
    const out = [];
    Object.entries(model.flows[dir] || {}).forEach(([iso, segs]) => {
      const row = segs[segId];
      const cell = row?.by[corridorId];
      if (!cell || !(row.total > minTotal)) return;
      out.push({
        iso3: iso, name_ko: model.names[iso] || iso, total: row.total, q: cell.q,
        share: cell.q / row.total, stranded_share: cell.stranded / row.total,
        avg_extra_nm: cell.nmBase > 0 ? cell.nmq / cell.nmBase : null,
        partners: Object.entries(cell.partners).sort((a, b) => b[1] - a[1])
      });
    });
    return out.sort((a, b) => b.share - a.share || b.q - a.q);
  };

  // What crosses one corridor, by segment (each flow counted once, on the import side).
  const corridorTotals = (model, corridorId) => model.segments.map(s => {
    let q = 0, stranded = 0, detour = 0, nmq = 0, nmBase = 0;
    Object.values(model.flows.import).forEach(segs => {
      const cell = segs[s.id]?.by[corridorId];
      if (cell) { q += cell.q; stranded += cell.stranded; detour += cell.detour; nmq += cell.nmq; nmBase += cell.nmBase; }
    });
    return { segment: s, q, stranded, detour, avg_extra_nm: nmBase > 0 ? nmq / nmBase : null };
  }).filter(r => r.q > 0);

  // A closure of `days` at `closure` (0-1) of normal traffic. Annual flows are
  // spread evenly over the year: no stocks, no seasonality, no pipelines that
  // bypass the strait -- an upper bound on what stops arriving.
  const closureImpact = (model, corridorId, { days = 28, closure = 1, iso = null, speedKn = { t: 13, usd: 16 } } = {}) => {
    const f = Math.max(0, days) / 365 * Math.max(0, Math.min(1, closure));
    const segments = corridorTotals(model, corridorId).map(t => {
      const kn = speedKn[t.segment.unit] || 13;
      const importers = corridorRanking(model, corridorId, t.segment.id, 'import')
        .filter(r => !insideCorridor(model, r.iso3, corridorId));
      const exporters = corridorRanking(model, corridorId, t.segment.id, 'export');
      return {
        segment: t.segment,
        annual_q: t.q,
        cut_q: t.stranded * f,
        delayed_q: t.detour * f,
        avg_extra_nm: t.avg_extra_nm,
        extra_days: t.avg_extra_nm ? t.avg_extra_nm / (kn * 24) : null,
        importers, exporters
      };
    });
    const country = !iso ? [] : countryMatrix(model, iso, 'import')
      .map(r => ({ row: r, cell: r.cells[corridorId] }))
      .filter(x => x.cell)
      .map(({ row, cell }) => ({
        segment: row.segment, total: row.total, share: cell.share, stranded_share: cell.stranded_share,
        cut_q: row.total * cell.stranded_share * f,
        delayed_q: Math.max(0, cell.q - row.total * cell.stranded_share) * f,
        per_day_cut: row.total * cell.stranded_share * Math.min(1, Math.max(0, closure)) / 365,
        avg_extra_nm: cell.avg_extra_nm,
        partners: cell.partners
      }));
    return { days, closure, factor: f, segments, country };
  };

  // A country whose own ports sit inside the corridor (Gulf states for Hormuz):
  // nearly all its sea trade, in and out, crosses it with no way round. Ranking them first says
  // nothing, so the UI lists them apart. Bulk tonnes decide when there are any.
  const insideCorridor = (model, iso, corridorId, threshold = 0.8) => {
    const sums = { t: [0, 0], usd: [0, 0] };
    ['import', 'export'].forEach(dir => {
      Object.entries(model.flows[dir]?.[iso] || {}).forEach(([segId, row]) => {
        const unit = model.segments.find(s => s.id === segId)?.unit || 't';
        sums[unit][0] += row.sea;
        sums[unit][1] += row.by[corridorId]?.stranded || 0;
      });
    });
    const [sea, q] = sums.t[0] > 0 ? sums.t : sums.usd;
    return sea > 0 && q / sea >= threshold;
  };

  // Lanes through one corridor for one segment, biggest first.
  const corridorLanes = (model, corridorId, segId) =>
    [...(model.laneFlows[corridorId]?.[segId]?.values() || [])].sort((a, b) => b.q - a.q);

  // An event that cuts traffic through one or more corridors at once (the Red Sea
  // closes Bab el-Mandeb and Suez together). Each sea leg counts once however
  // many of the corridors it crosses: cut off if any of them has no way round,
  // otherwise rerouted by the longest of their detours. `intensity` is the share
  // of normal traffic lost, a number or a function of the segment (war risk hits
  // container lines harder than tankers).
  const eventImpact = (model, { corridors = [], days = 28, intensity = 1, iso = null, speedKn = { t: 13, usd: 16 } } = {}) => {
    const set = new Set(corridors.filter(c => !SKIP_CORRIDORS.has(c)));
    const f = Math.max(0, days) / 365;
    const share = seg => Math.max(0, Math.min(1, typeof intensity === 'function' ? intensity(seg) : intensity));
    const bySeg = new Map();
    const lanes = new Map();
    const bump = (map, key, init) => map.get(key) || (map.set(key, init()), map.get(key));
    arr(model.records).forEach(r => {
      const hit = arr(r.lane.corridors).filter(c => set.has(c));
      if (!hit.length) return;
      const seg = model.segments.find(s => s.id === r.seg);
      if (!seg) return;
      const stranded = hit.some(c => r.lane.closure_detours?.[c]?.no_alternative);
      const nm = stranded ? 0 : Math.max(0, ...hit.map(c => num(r.lane.closure_detours?.[c]?.extra_nm)));
      const lost = r.q * share(seg) * f;
      const row = bump(bySeg, seg.id, () => ({ segment: seg, annual_q: 0, cut_q: 0, delayed_q: 0, nmq: 0, nmBase: 0, imp: new Map(), exp: new Map() }));
      row.annual_q += r.q;
      if (stranded) row.cut_q += lost; else { row.delayed_q += lost; if (nm > 0) { row.nmq += lost * nm; row.nmBase += lost; } }
      [['imp', r.dest], ['exp', r.origin]].forEach(([side, who]) => {
        const c = bump(row[side], who, () => ({ q: 0, cut: 0, delayed: 0 }));
        c.q += r.q;
        if (stranded) c.cut += lost; else c.delayed += lost;
      });
      const l = bump(lanes, `${seg.unit}|${r.key}`, () => ({ lane: r.lane, unit: seg.unit, q: 0, cut: stranded, top: {} }));
      l.q += r.q;
      l.top[seg.id] = (l.top[seg.id] || 0) + r.q;
    });
    const people = (row, side, dir) => [...row[side].entries()].map(([iso3, c]) => {
      const total = model.flows[dir]?.[iso3]?.[row.segment.id]?.total || 0;
      return { iso3, name_ko: model.names[iso3] || iso3, total, q: c.q, cut: c.cut, delayed: c.delayed,
        share: total > 0 ? c.q / total : 0,
        inside: [...set].some(cid => insideCorridor(model, iso3, cid)) };
    }).sort((a, b) => b.share - a.share || b.q - a.q);
    const segments = [...bySeg.values()].map(row => {
      const kn = speedKn[row.segment.unit] || 13;
      const avg = row.nmBase > 0 ? row.nmq / row.nmBase : null;
      return { segment: row.segment, annual_q: row.annual_q, cut_q: row.cut_q, delayed_q: row.delayed_q,
        intensity: share(row.segment), avg_extra_nm: avg, extra_days: avg ? avg / (kn * 24) : null,
        importers: people(row, 'imp', 'import').filter(p => !p.inside), exporters: people(row, 'exp', 'export') };
    }).sort((a, b) => model.segments.indexOf(a.segment) - model.segments.indexOf(b.segment));
    const country = !iso ? [] : segments.map(s => {
      // the chosen country even when it sits inside the corridor (dropped from the ranking)
      const me = s.importers.find(p => p.iso3 === iso) || people(bySeg.get(s.segment.id), 'imp', 'import').find(p => p.iso3 === iso);
      if (!me) return null;
      return { segment: s.segment, total: me.total, share: me.share, cut_q: me.cut, delayed_q: me.delayed,
        cut_share: me.total > 0 ? me.cut / (me.total * f) : 0,
        per_day_cut: days > 0 ? me.cut / days : 0, avg_extra_nm: s.avg_extra_nm };
    }).filter(Boolean);
    return { corridors: [...set], days, factor: f, segments, country, lanes: [...lanes.values()].sort((a, b) => b.q - a.q) };
  };

  // One route (cargo, origin, destination): its sea legs and, per corridor on the
  // way, how much of the route's volume crosses it and what a closure does to it.
  const routeView = (model, { seg, origin, dest }) => {
    const legs = arr(model.records).filter(r => r.seg === seg && r.origin === origin && r.dest === dest);
    const total = legs.reduce((a, r) => a + r.q, 0);
    const byCorridor = new Map();
    legs.forEach(r => arr(r.lane.corridors).forEach(c => {
      if (SKIP_CORRIDORS.has(c)) return;
      const d = r.lane.closure_detours?.[c];
      const row = byCorridor.get(c) || { id: c, q: 0, stranded: 0, nmq: 0, nmBase: 0 };
      row.q += r.q;
      if (d?.no_alternative) row.stranded += r.q;
      else if (num(d?.extra_nm) > 0) { row.nmq += r.q * d.extra_nm; row.nmBase += r.q; }
      byCorridor.set(c, row);
    }));
    const classes = {};
    legs.forEach(r => { if (r.cls) classes[r.cls] = (classes[r.cls] || 0) + r.q; });
    return {
      total, legs,
      classes: Object.entries(classes).sort((a, b) => b[1] - a[1]).map(([cls, q]) => ({ cls, share: total > 0 ? q / total : 0 })),
      corridors: [...byCorridor.values()].map(c => ({ id: c.id, q: c.q, share: total > 0 ? c.q / total : 0,
        stranded_share: c.q > 0 ? c.stranded / c.q : 0, avg_extra_nm: c.nmBase > 0 ? c.nmq / c.nmBase : null }))
        .sort((a, b) => b.q - a.q)
    };
  };

  // Share of a country's own use. Energy is compared in PJ (cargo tonnes by heat
  // content), grain directly in tonnes. LPG, iron ore and bauxite have no
  // national consumption series, so they get none.
  const FUEL_OF = { lng: 'gas', coal: 'coal', crude: 'oil', products: 'oil', grain: 'grain' };
  const GJ_PER_T = { lng: 49.2, coal: 25, crude: 42.7, products: 43.0 };   // 순발열량 근사
  const consumptionShare = ({ q, segId, days = 365, demandPj, demandT, gjPerT = GJ_PER_T[segId] }) => {
    if (!FUEL_OF[segId] || !(days > 0)) return null;
    if (FUEL_OF[segId] === 'grain') return demandT > 0 ? q / (demandT * days / 365) : null;
    if (!(demandPj > 0) || !(gjPerT > 0)) return null;
    return (q * gjPerT / 1e6) / (demandPj * days / 365);
  };

  const api = { routeView, eventImpact, consumptionShare, FUEL_OF, GJ_PER_T, corridorLanes, insideCorridor, closureImpact, build, countryMatrix, corridorRanking, corridorTotals, SKIP_CORRIDORS, CONTAINER };
  if (typeof window !== 'undefined') window.CargoExposure = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
