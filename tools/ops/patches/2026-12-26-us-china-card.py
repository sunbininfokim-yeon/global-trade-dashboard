#!/usr/bin/env python3
"""Export-controls monitor: review-date warnings, the China notice watch box and
the 미국 vs 중국 tab. Re-runnable: each edit checks whether it is already in.

    python3 tools/ops/patches/2026-12-26-us-china-card.py
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
JS = ROOT / "New for anti" / "export-controls.js"
CSS = ROOT / "New for anti" / "export-controls.css"
HTML = ROOT / "New for anti" / "index.html"


def patch(path: Path, marker: str, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if marker in text:
        print(f"skip  {path.name}: {marker[:50]!r} already there")
        return
    if text.count(old) != 1:
        sys.exit(f"FAIL  {path.name}: anchor found {text.count(old)} times: {old[:80]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8")
    print(f"apply {path.name}: {marker[:50]!r}")


# 1. Loaders for watch.json and us_china.json -------------------------------------
patch(JS, "const loadWatch = ", """    // Independently reviewed country news; never mixed into the export-control feed.""", """    // The China notice watch (scripts/export_controls/watch.py, run daily on
    // Actions): which MOFCOM list pages answered, and the export-control
    // headlines the catalogue does not cite yet. Headlines only -- shown as
    // 「자동 감지 · 원문 확인 전」, never as a row's text.
    let watch = null;
    let watchPromise = null;
    const loadWatch = () => {
        if (!watchPromise) watchPromise = fetchJson('watch.json')
            .then((d) => { watch = d?.schema_version === 'export-controls-watch-v1' ? d : { error: true }; return watch; })
            .catch(() => { watch = { missing: true }; return watch; });
        return watchPromise;
    };

    // 미국 vs 중국: dated measures and counter-measures, each with a government
    // original (public/data/export_controls/us_china.json).
    let usChina = null;
    let usChinaPromise = null;
    const loadUsChina = () => {
        if (!usChinaPromise) usChinaPromise = fetchJson('us_china.json')
            .then((d) => { usChina = d?.schema_version === 'us-china-clash-v1' && Array.isArray(d.events) ? d : { error: true }; return usChina; })
            .catch(() => { usChina = { error: true }; return usChina; });
        return usChinaPromise;
    };

    // Independently reviewed country news; never mixed into the export-control feed.""")

# 2. Review-date helper, after statusOf/rank ------------------------------------------
patch(JS, "const reviewOf = ", """    const LEVEL_SHORT_KO = { prohibited: '금지', restricted: '제한', watch: '검토', expired: '기한 경과', lifted: '최근 해제' };""", """    // review_valid_until: the date by which a suspension or extension behind the
    // row runs out and the row has to be read again (China's 58/59 notices end
    // 2027-01-10 and 2027-01-27). Within 30 days it is flagged; once it has
    // passed with no later verified_at the row is 「오래됨」 -- the file cannot
    // say whether the suspension was renewed.
    const REVIEW_WARN_DAYS = 30;
    const daysUntil = (day) => Math.round((Date.parse(day) - Date.parse(TODAY)) / 86400000);
    const reviewOf = (c) => {
        const day = c?.review_valid_until;
        if (!day || c.level === 'lifted' || !Number.isFinite(Date.parse(day))) return null;
        const left = daysUntil(day);
        if (left < 0) {
            if (c.verified_at && c.verified_at > day) return null;
            return { kind: 'stale', left, day, short: '오래됨', label: `오래됨 · 재확인 기한 ${day} 경과, 이후 확인 없음` };
        }
        if (left > REVIEW_WARN_DAYS) return null;
        return { kind: 'soon', left, day, short: left ? `D-${left}` : 'D-day', label: `재확인 ${left ? `D-${left}` : '오늘'} · ${day}까지 유효` };
    };
    const reviewBadge = (rv) => (rv ? `<span class="ec-review ec-review-${rv.kind}">${esc(rv.label)}</span>` : '');
    const LEVEL_SHORT_KO = { prohibited: '금지', restricted: '제한', watch: '검토', expired: '기한 경과', lifted: '최근 해제' };""")

# 3. Row card and chips show it -----------------------------------------------------
patch(JS, "${reviewBadge(reviewOf(c))}", """            <div class="ec-measure">${esc(c.measure_ko)}</div>
            <div class="ec-meta">
                <span>${esc(doc?.categories?.[c.category] || c.category)}</span>""", """            ${reviewBadge(reviewOf(c))}
            <div class="ec-measure">${esc(c.measure_ko)}</div>
            <div class="ec-meta">
                <span>${esc(doc?.categories?.[c.category] || c.category)}</span>""")
patch(JS, "ec-item ec-${esc(st)}${reviewOf(c)", """        return `<li class="ec-item ec-${esc(st)}">""", """        return `<li class="ec-item ec-${esc(st)}${reviewOf(c) ? ` ec-item-${reviewOf(c).kind}` : ''}">""")
patch(JS, "const rv = reviewOf(c); return `<span class=\"ec-chip", """    const statusChip = (c, label) => `<span class="ec-chip ctl-${esc(statusOf(c))}">${esc(label)} · ${esc(LEVEL_SHORT_KO[statusOf(c)] || statusOf(c))}</span>`;""", """    const statusChip = (c, label) => { const rv = reviewOf(c); return `<span class="ec-chip ctl-${esc(statusOf(c))}${rv ? ` ec-chip-${rv.kind}` : ''}">${esc(label)} · ${esc(LEVEL_SHORT_KO[statusOf(c)] || statusOf(c))}${rv ? ` · ${esc(rv.short)}` : ''}</span>`; };""")

# 4. World panel: review box, watch box, entry to the US-China tab -------------------
patch(JS, "const reviewBoxHtml = ", """    const renderWorldPanel = () => {""", """    // Rows whose review date is near or past, soonest first.
    const reviewRow = ([c, rv]) => `<li><button type="button" data-ec-iso="${esc(c.iso)}">
        <span class="ec-review ec-review-${rv.kind}">${esc(rv.short)}</span>
        <b>${esc(countryName(c.iso, [c]))} · ${esc(commoditiesKo(c))}</b>
        <span class="ec-rb-day">${esc(rv.day)}</span></button></li>`;
    const reviewBoxHtml = () => {
        const rows = (doc?.controls || []).map((c) => [c, reviewOf(c)]).filter(([, rv]) => rv)
            .sort(([, a], [, b]) => a.left - b.left);
        if (!rows.length) return '';
        return `<section class="ec-reviewbox" aria-label="재확인 기한">
            <h4>재확인 기한 <span>${REVIEW_WARN_DAYS}일 이내·경과 ${rows.length}건</span></h4>
            <ul>${rows.slice(0, 5).map(reviewRow).join('')}</ul>
            ${rows.length > 5 ? `<details><summary>나머지 ${rows.length - 5}건</summary><ul>${rows.slice(5).map(reviewRow).join('')}</ul></details>` : ''}
            <p>기한은 유예·연장 공고가 끝나는 날입니다. 지나도록 원문을 다시 읽지 않은 행은 「오래됨」으로 보입니다.</p>
        </section>`;
    };

    const WATCH_KIND_KO = { new: '신규 후보', update: '갱신 후보' };
    const watchCandidateHtml = (c) => {
        const rows = (c.row_ids || []).map((id) => (doc?.controls || []).find((r) => r.id === id)).filter(Boolean);
        return `<li class="ec-watch-item">
            <div class="ec-n-meta"><span class="ec-n-date">${esc(c.date || `${c.first_seen} 감지`)}</span>
                <span class="ec-recheck">자동 감지 · 원문 확인 전</span><span>${esc(WATCH_KIND_KO[c.status] || c.status)}</span>
                ${c.targets_us ? '<span>대미</span>' : ''}${c.still_listed === false ? '<span>목록에서 내려감</span>' : ''}</div>
            <a class="ec-n-title" href="${esc(safeUrl(c.url))}" target="_blank" rel="noopener noreferrer">${esc(c.title)} <span class="ec-n-go">원문 ↗</span></a>
            ${rows.length ? `<div class="ec-src">관련 행: ${rows.map((r) => `${esc(countryName(r.iso, [r]))} ${esc(commoditiesKo(r))}`).join(' · ')}</div>` : ''}
        </li>`;
    };
    // Headlines already accounted for: cited by the catalogue or the US-China
    // card (known), or from before the watch began and outside its scope.
    const SEEN_KO = { known: '인용됨', baseline: '감시 시작 전' };
    const seenHtml = (filter) => {
        const seen = (watch.recent || []).filter((c) => SEEN_KO[c.status] && filter(c));
        if (!seen.length) return '';
        return `<details class="ec-watch-src"><summary>최근 확인한 수출통제 공고 ${seen.length}건</summary><ul class="ec-watch-seen">
            ${seen.map((c) => `<li><span class="ec-n-date">${esc(c.date || c.first_seen)}</span>
                <a href="${esc(safeUrl(c.url))}" target="_blank" rel="noopener noreferrer">${esc(c.title)}</a>
                <span class="ec-ws-disabled">${esc(SEEN_KO[c.status])}</span></li>`).join('')}</ul></details>`;
    };
    const watchBoxHtml = (filter = () => true, title = '중국 수출통제 공고 자동 감시') => {
        if (!watch || watch.missing) return `<section class="ec-watchbox"><h4>${esc(title)}</h4><p class="ec-src">감시 기록이 아직 없습니다.</p></section>`;
        if (watch.error) return `<section class="ec-watchbox"><h4>${esc(title)}</h4><p class="ec-warn">감시 기록을 읽지 못했습니다.</p></section>`;
        const list = (watch.candidates || []).filter(filter);
        const bad = watch.status !== 'ok';
        const srcs = (watch.sources || []).map((s) => `<li><a href="${esc(safeUrl(s.url))}" target="_blank" rel="noopener noreferrer">${esc(s.label_ko)} ↗</a>
            <span class="ec-ws-${esc(s.status)}">${esc({ ok: `정상 · ${s.items}건`, unreachable: `접속 불가${s.error ? ` (${s.error})` : ''}`, no_items: '항목 0건', disabled: '자동 접속 불가 · 제외' }[s.status] || s.status)}</span></li>`).join('');
        return `<section class="ec-watchbox${bad ? ' is-bad' : ''}" aria-label="${esc(title)}">
            <h4>${esc(title)} <span class="ec-ws-state">${esc(watch.status_ko)}</span></h4>
            <p class="ec-src">상무부·관세세칙위원회 목록의 제목만 매일 읽어 카탈로그가 인용하지 않은 공고를 찾습니다. 카탈로그는 원문을 읽은 뒤에만 고칩니다.
                · 마지막 변화 기록 ${esc(String(watch.checked_at || '').slice(0, 16).replace('T', ' '))} UTC</p>
            ${list.length ? `<ul class="ec-watch">${list.map(watchCandidateHtml).join('')}</ul>` : '<p class="ec-src">카탈로그 밖의 새 공고 후보가 없습니다.</p>'}
            ${seenHtml(filter)}
            <details class="ec-watch-src"><summary>읽는 목록 ${(watch.sources || []).length}곳</summary><ul>${srcs}</ul></details>
        </section>`;
    };

    const renderWorldPanel = () => {""")
patch(JS, "data-ec-tab=\"uscn\">", """            <button type="button" class="ust-entry" data-ec-iso="USA">
                <b>미국 관세·통상 정책</b><span>트럼프 2기 · 232조·301조 · 한·일·대만·중·독 세율</span></button>
            ${byToggleHtml()}""", """            <button type="button" class="ust-entry" data-ec-iso="USA">
                <b>미국 관세·통상 정책</b><span>트럼프 2기 · 232조·301조 · 한·일·대만·중·독 세율</span></button>
            <button type="button" class="ust-entry uscn-entry" data-ec-tab="uscn">
                <b>미국 vs 중국 · 조치와 맞조치</b><span>현행 유예·만료일과 정부 원문 타임라인</span></button>
            ${reviewBoxHtml()}
            ${watchBoxHtml()}
            ${byToggleHtml()}""")

# 5. Tab + panel ---------------------------------------------------------------------
patch(JS, "tab('uscn', '미국 vs 중국'", """            ${tab('notices', '최근 공고', nn)}""", """            ${tab('notices', '최근 공고', nn)}
            ${tab('uscn', '미국 vs 중국')}""")
patch(JS, "['measures', 'scope', 'notices', 'uscn']", """            if (!['measures', 'scope', 'notices'].includes(v)) return;""", """            if (!['measures', 'scope', 'notices', 'uscn'].includes(v)) return;""")
patch(JS, "else if (ui.tab === 'uscn') renderUsChinaPanel();", """        else if (ui.tab === 'notices') renderNoticesPanel();
        else if (ui.tab === 'scope') renderScopePanel();""", """        else if (ui.tab === 'notices') renderNoticesPanel();
        else if (ui.tab === 'uscn') renderUsChinaPanel();
        else if (ui.tab === 'scope') renderScopePanel();""")
patch(JS, "const renderUsChinaPanel = ", """    const renderPanel = () => {""", """    // --- 미국 vs 중국 -------------------------------------------------------------
    //
    // Who did what to whom, in date order, so a measure sits next to the
    // counter-measure it answered. Every entry links a government original;
    // one whose original was not read is marked 「보조 · 원문 확인 전」. The
    // suspensions in force -- the bargaining chips -- and their end dates come
    // first.
    const USCN_SIDE_KO = { USA: '미국', CHN: '중국', both: '양국' };
    const USCN_KIND_KO = {
        export_control: '수출통제', entity_list: '거래제한 명단', tariff: '관세', sanction: '제재',
        countermeasure: '맞대응', suspension: '유예·정지', extension: '유예 연장', talks: '협상·합의', investigation: '조사',
    };
    const uscnVerified = (x) => x.verification === 'primary_text_checked';
    const uscnVerifyHtml = (x) => (uscnVerified(x)
        ? `<span class="uscn-ok">정부 원문 확인${x.checked_on ? ` ${esc(x.checked_on)}` : ''}</span>`
        : '<span class="ec-recheck">보조 · 원문 확인 전</span>');
    const uscnSourcesHtml = (x) => `<div class="ec-src">${tariffSources(x.sources)}</div>`;
    const uscnTruceHtml = (t) => {
        if (!t.until) return `<li class="uscn-truce uscn-side-${esc(t.side)}">
            <div class="uscn-truce-top"><span class="uscn-side">${esc(USCN_SIDE_KO[t.side] || t.side)}</span>
                <b>${esc(t.title_ko)}</b><span class="uscn-until">${esc(t.until_ko)}</span></div>
            <div class="ec-measure">${esc(t.summary_ko)}</div>
            <div class="ec-meta"><span>종료일은 원문에 날짜로 적혀 있지 않음</span>${uscnVerifyHtml(t)}</div>
            ${uscnSourcesHtml(t)}</li>`;
        const left = daysUntil(t.until);
        const state = left < 0 ? `기한 경과 · ${esc(t.until)} 이후 원문 재확인 필요` : `${left ? `D-${left}` : 'D-day'} · ${esc(t.until)}까지`;
        return `<li class="uscn-truce uscn-side-${esc(t.side)}${left < 0 ? ' is-past' : left <= REVIEW_WARN_DAYS ? ' is-soon' : ''}">
            <div class="uscn-truce-top"><span class="uscn-side">${esc(USCN_SIDE_KO[t.side] || t.side)}</span>
                <b>${esc(t.title_ko)}</b><span class="uscn-until">${state}</span></div>
            <div class="ec-measure">${esc(t.summary_ko)}</div>
            <div class="ec-meta"><span>${esc(t.from ? `${t.from} ~ ${t.until}` : `~ ${t.until}`)}</span>${uscnVerifyHtml(t)}</div>
            ${uscnSourcesHtml(t)}</li>`;
    };
    const uscnEventHtml = (e, byId) => {
        const answers = (e.responds_to || []).map((id) => byId.get(id)).filter(Boolean);
        return `<li class="uscn-ev uscn-side-${esc(e.side)}" id="uscn-${esc(e.id)}">
            <div class="uscn-ev-meta"><span class="uscn-date">${esc(e.date)}</span>
                <span class="uscn-side">${esc(USCN_SIDE_KO[e.side] || e.side)}</span>
                <span class="uscn-kind">${esc(USCN_KIND_KO[e.kind] || e.kind)}</span>${uscnVerifyHtml(e)}</div>
            <b class="uscn-title">${esc(e.title_ko)}</b>
            <div class="ec-measure">${esc(e.summary_ko)}</div>
            ${answers.length ? `<div class="uscn-answers">↔ ${answers.map((a) => `<button type="button" data-ec-uscn-jump="${esc(a.id)}">${esc(USCN_SIDE_KO[a.side] || a.side)} ${esc(a.date)} 「${esc(a.title_ko)}」</button>`).join(' · ')}에 대한 대응</div>` : ''}
            ${uscnSourcesHtml(e)}</li>`;
    };
    const renderUsChinaPanel = () => {
        if (!usChina || usChina.error) {
            ui.panel.innerHTML = `${tabsHtml()}<p class="ec-warn">미·중 타임라인 자료를 불러오지 못했습니다.</p>`;
            return;
        }
        const newest = ui.uscnOrder === 'newest';
        const events = [...usChina.events].sort((a, b) => (newest ? -1 : 1) * (a.date.localeCompare(b.date) || a.id.localeCompare(b.id)));
        const byId = new Map(events.map((e) => [e.id, e]));
        const truces = [...(usChina.truces || [])].sort((a, b) => (a.until || '9999').localeCompare(b.until || '9999'));
        const live = truces.filter((t) => !t.until || daysUntil(t.until) >= 0);
        const years = [...new Set(events.map((e) => e.date.slice(0, 4)))];
        const pending = events.filter((e) => !uscnVerified(e)).length;
        ui.panel.innerHTML = `
            ${tabsHtml()}
            <div class="ec-country-head"><h3>미국 vs 중국 · 조치와 맞조치</h3></div>
            <p class="ust-lead">${esc(usChina.lead_ko || '')}</p>
            <section class="uscn-truces" aria-label="현재 유효한 유예와 만료일">
                <h4>현재 유효한 유예 · 만료일 <span>${live.length}건</span></h4>
                ${truces.length ? `<ul>${truces.map(uscnTruceHtml).join('')}</ul>` : '<p class="ec-empty">정리된 유예가 없습니다.</p>'}
            </section>
            <section class="uscn-timeline" aria-label="날짜순 타임라인">
                <h4>날짜순 타임라인 <span>${events.length}건${pending ? ` · 원문 확인 전 ${pending}건` : ''}</span></h4>
                <div class="ec-bys" role="group" aria-label="정렬">${[['oldest', '오래된 순'], ['newest', '최신순']].map(([k, l]) => `<button type="button" class="ec-by${(ui.uscnOrder || 'oldest') === k ? ' is-on' : ''}" data-ec-uscn-order="${k}" aria-pressed="${(ui.uscnOrder || 'oldest') === k}">${l}</button>`).join('')}</div>
                <div class="uscn-legend"><span class="uscn-side-USA"><i></i>미국 조치</span><span class="uscn-side-CHN"><i></i>중국 조치</span><span class="uscn-side-both"><i></i>양국 합의·협상</span></div>
                ${years.map((y) => `<h5 class="uscn-year">${esc(y)}</h5>
                    <ul class="uscn-list">${events.filter((e) => e.date.startsWith(y)).map((e) => uscnEventHtml(e, byId)).join('')}</ul>`).join('')}
            </section>
            ${watchBoxHtml((c) => c.targets_us, '상무부 대미 공고 자동 감지')}
            <p class="ec-foot">${esc(usChina.checked_on)} 확인 · ${esc(usChina.note_ko || '')}</p>`;
    };

    const renderPanel = () => {""")

patch(JS, "attr('data-ec-uscn-order')", """        if ((v = attr('data-ec-scope-view'))) {""", """        if ((v = attr('data-ec-uscn-order'))) {
            if (!['oldest', 'newest'].includes(v)) return;
            ui.uscnOrder = v; renderPanel(); return;
        }
        if ((v = attr('data-ec-uscn-jump'))) {
            const target = ui.panel.querySelector(`#uscn-${CSS.escape(v)}`);
            if (target) { target.scrollIntoView({ block: 'center', behavior: 'smooth' }); target.classList.add('is-flash'); setTimeout(() => target.classList.remove('is-flash'), 1600); }
            return;
        }
        if ((v = attr('data-ec-scope-view'))) {""")

# 6. Map + legend for the tab ------------------------------------------------------------
patch(JS, "const uscnMode = ui.tab === 'uscn'", """        const noticeMode = ui.tab === 'notices' && !ui.commodity;
        const scopeOverview = ui.tab === 'scope' && !ui.iso;""", """        const noticeMode = ui.tab === 'notices' && !ui.commodity;
        const uscnMode = ui.tab === 'uscn' && !ui.commodity;
        const scopeOverview = ui.tab === 'scope' && !ui.iso;""")
patch(JS, "if (uscnMode) return USCN_FILL", """        const fill = (iso) => {
            if (noticeMode) {""", """        const fill = (iso) => {
            if (uscnMode) return USCN_FILL[iso] || [0, 0, 0, 0];
            if (noticeMode) {""")
patch(JS, "if (uscnMode) return USCN_LINE", """            if (iso && iso === ui.iso) return [240, 249, 255, 240];
            if (noticeMode) {""", """            if (iso && iso === ui.iso) return [240, 249, 255, 240];
            if (uscnMode) return USCN_LINE[iso] || [0, 0, 0, 0];
            if (noticeMode) {""")
patch(JS, "const USCN_FILL = ", """    const swatch = (c) =>""", """    const USCN_FILL = { USA: [96, 165, 250, 120], CHN: [248, 113, 113, 120] };
    const USCN_LINE = { USA: [147, 197, 253, 230], CHN: [252, 165, 165, 230] };
    const swatch = (c) =>""")
patch(JS, "ui.tab === 'uscn' && !ui.iso) {", """        } else if (ui.tab === 'notices' && !ui.iso) {""", """        } else if (ui.tab === 'uscn' && !ui.iso) {
            ui.legend.innerHTML = `<div class="mini-leg-head">미국 vs 중국</div>
                <div class="mini-leg-row">${swatch(USCN_FILL.USA)}미국</div>
                <div class="mini-leg-row">${swatch(USCN_FILL.CHN)}중국</div>
                <div class="mini-leg-note">목록에서 조치·맞조치와 원문 보기</div>`;
        } else if (ui.tab === 'notices' && !ui.iso) {""")

# 7. Load the two files on mount ------------------------------------------------------
patch(JS, "loadWatch(), loadUsChina()", """loadUsTariffs(), loadAnnouncements(), loadSanctions(), host.loadWorldGeo()]);""", """loadUsTariffs(), loadAnnouncements(), loadSanctions(), loadWatch(), loadUsChina(), host.loadWorldGeo()]);""")

# 8. Styles -----------------------------------------------------------------------------
CSS_ADD = """
/* Review dates, China notice watch, 미국 vs 중국 (2026-12-26) */
.ec-review { display: inline-block; margin-top: 4px; font-size: 10px; padding: 1px 6px; border-radius: 4px; font-variant-numeric: tabular-nums; }
.ec-review-soon { color: #fde68a; background: rgba(251, 191, 36, .14); border: 1px solid rgba(251, 191, 36, .4); }
.ec-review-stale { color: #fecaca; background: rgba(248, 113, 113, .16); border: 1px solid rgba(248, 113, 113, .5); }
.ec-item-soon { box-shadow: inset 0 0 0 1px rgba(251, 191, 36, .3); }
.ec-item-stale { box-shadow: inset 0 0 0 1px rgba(248, 113, 113, .45); }
.ec-chip-soon { outline: 1px solid rgba(251, 191, 36, .6); }
.ec-chip-stale { outline: 1px solid rgba(248, 113, 113, .7); }
.ec-reviewbox, .ec-watchbox, .uscn-truces { margin: 0 0 10px; padding: 8px 10px; border-radius: 8px; background: rgba(15, 23, 42, .45); border: 1px solid rgba(251, 191, 36, .3); }
.ec-watchbox { border-color: rgba(148, 163, 184, .25); }
.ec-watchbox.is-bad { border-color: rgba(248, 113, 113, .5); }
.ec-reviewbox h4, .ec-watchbox h4, .uscn-truces h4, .uscn-timeline h4 { margin: 0 0 6px; font-size: 12px; color: #e2e8f0; display: flex; gap: 8px; align-items: baseline; flex-wrap: wrap; }
.ec-reviewbox h4 span, .uscn-truces h4 span, .uscn-timeline h4 span { font-size: 10.5px; font-weight: 400; color: #94a3b8; }
.ec-reviewbox ul, .ec-watch, .ec-watch-src ul, .uscn-truces ul, .uscn-list { list-style: none; margin: 0; padding: 0; }
.ec-reviewbox li button { display: flex; align-items: center; gap: 6px; width: 100%; padding: 4px 2px; font: inherit; font-size: 11.5px; color: #e2e8f0; background: none; border: 0; border-top: 1px solid rgba(148, 163, 184, .12); cursor: pointer; text-align: left; }
.ec-reviewbox li button .ec-review { margin: 0; }
.ec-reviewbox li button:hover { background: rgba(148, 163, 184, .08); }
.ec-rb-day { margin-left: auto; color: #94a3b8; font-size: 10.5px; font-variant-numeric: tabular-nums; }
.ec-reviewbox p { margin: 6px 0 0; font-size: 10px; color: #64748b; line-height: 1.5; }
.ec-ws-state { font-size: 10.5px; font-weight: 400; padding: 1px 6px; border-radius: 4px; background: rgba(45, 212, 191, .12); color: #99f6e4; }
.ec-watchbox.is-bad .ec-ws-state { background: rgba(248, 113, 113, .16); color: #fecaca; }
.ec-watch-item { padding: 7px 0; border-top: 1px solid rgba(148, 163, 184, .12); }
.ec-watch-src { margin-top: 6px; font-size: 10.5px; color: #94a3b8; }
.ec-watch-src li { display: flex; gap: 8px; justify-content: space-between; padding: 2px 0; }
.ec-watch-src a { color: #7dd3fc; text-decoration: none; }
.ec-watch-seen li { display: grid; grid-template-columns: auto 1fr auto; gap: 6px; align-items: baseline; }
.ec-watch-seen a { color: #cbd5e1; line-height: 1.4; }
.ec-ws-ok { color: #99f6e4; } .ec-ws-unreachable, .ec-ws-no_items { color: #fca5a5; } .ec-ws-disabled { color: #64748b; }
.uscn-entry { color: #fee2e2; background: linear-gradient(90deg, rgba(96, 165, 250, .10), rgba(248, 113, 113, .10)); border-color: rgba(248, 113, 113, .35); }
.uscn-entry span { color: #fca5a5; }
.uscn-truce { padding: 7px 0 7px 8px; border-top: 1px solid rgba(148, 163, 184, .12); border-left: 3px solid #94a3b8; }
.uscn-truce.is-soon .uscn-until { color: #fde68a; }
.uscn-truce.is-past .uscn-until { color: #fecaca; }
.uscn-truce-top { display: flex; flex-wrap: wrap; align-items: baseline; gap: 6px; font-size: 12px; color: #e2e8f0; }
.uscn-until { margin-left: auto; font-size: 11px; font-weight: 700; font-variant-numeric: tabular-nums; color: #cbd5e1; }
.uscn-side { font-size: 9.5px; padding: 1px 6px; border-radius: 4px; white-space: nowrap; background: rgba(148, 163, 184, .16); color: #e2e8f0; }
.uscn-side-USA { border-left-color: #60a5fa; } .uscn-side-USA .uscn-side { background: rgba(96, 165, 250, .18); color: #bfdbfe; }
.uscn-side-CHN { border-left-color: #f87171; } .uscn-side-CHN .uscn-side { background: rgba(248, 113, 113, .18); color: #fecaca; }
.uscn-side-both { border-left-color: #c4b5fd; } .uscn-side-both .uscn-side { background: rgba(196, 181, 253, .18); color: #ddd6fe; }
.uscn-timeline { margin-top: 12px; }
.uscn-legend { display: flex; gap: 12px; flex-wrap: wrap; font-size: 10.5px; color: #94a3b8; margin-bottom: 4px; }
.uscn-legend i { display: inline-block; width: 10px; height: 10px; border-radius: 2px; margin-right: 4px; vertical-align: -1px; }
.uscn-legend .uscn-side-USA i { background: #60a5fa; } .uscn-legend .uscn-side-CHN i { background: #f87171; } .uscn-legend .uscn-side-both i { background: #c4b5fd; }
.uscn-year { margin: 12px 0 2px; font-size: 11px; color: #64748b; letter-spacing: .04em; }
.uscn-ev { position: relative; margin: 6px 0; padding: 7px 10px; border-radius: 6px; background: rgba(15, 23, 42, .45); border-left: 3px solid #94a3b8; }
.uscn-side-USA.uscn-ev { margin-right: 18px; } .uscn-side-CHN.uscn-ev { margin-left: 18px; }
.uscn-ev-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; font-size: 10.5px; color: #94a3b8; }
.uscn-date { font-variant-numeric: tabular-nums; color: #cbd5e1; }
.uscn-kind { color: #cbd5e1; }
.uscn-ok { color: #99f6e4; }
.uscn-title { display: block; margin-top: 3px; font-size: 12px; color: #e2e8f0; line-height: 1.45; }
.uscn-answers { margin-top: 4px; font-size: 10.5px; color: #c4b5fd; line-height: 1.45; }
.uscn-answers button { display: inline; width: auto; font: inherit; color: #ddd6fe; background: none; border: 0; padding: 0; cursor: pointer; text-decoration: underline dotted; text-align: left; }
.uscn-ev.is-flash { box-shadow: 0 0 0 2px rgba(196, 181, 253, .8); transition: box-shadow .3s; }
.ec-reviewbox details summary { margin-top: 4px; font-size: 10.5px; color: #94a3b8; cursor: pointer; }
"""
css = CSS.read_text(encoding="utf-8")
if "/* Review dates, China notice watch" not in css:
    CSS.write_text(css.rstrip("\n") + "\n" + CSS_ADD, encoding="utf-8")
    print("apply export-controls.css")
else:
    print("skip  export-controls.css")

# 9. Cache-busting versions -------------------------------------------------------------
patch(HTML, "export-controls.css?v=7", "export-controls.css?v=6", "export-controls.css?v=7")
patch(HTML, "export-controls.js?v=15", "export-controls.js?v=14", "export-controls.js?v=15")
