#!/usr/bin/env python3
"""Wire resource-monitor-pipelines.js into the resource monitor. Re-runnable."""
from pathlib import Path

APP = Path(__file__).resolve().parents[3] / "New for anti"

JS = [
    ("    const X = window.ResourceMonitorDetail;\n", "    const X = window.ResourceMonitorDetail;\n    const P = window.ResourceMonitorPipes;\n"),
    ("        showPorts: true,\n        portId: null,\n", "        showPorts: true,\n        portId: null,\n        showPipes: true,\n        pipeKey: null,\n"),
    # layers: under the points, above the countries
    ("        if (ui.iso) {\n            const list = facilitiesFor(ui.iso);\n            const pts = list.filter(isDrawable)",
     "        if (pipesOn()) out.push(...P.layers(h, { commodity: ui.commodity, iso: ui.iso, key: ui.pipeKey, onReady: pipesReady }));\n        if (ui.iso) {\n            const list = facilitiesFor(ui.iso);\n            const pts = list.filter(isDrawable)"),
    ("    // ---- map layers -----------------------------------------------------\n",
     "    // ---- map layers -----------------------------------------------------\n    // The export tab draws sea lanes; two sets of lines at once read as one.\n    const pipesOn = () => ui.showPipes && P.applies(ui.commodity) && !(ui.iso && ui.tab === 'exports');\n    const pipesReady = () => { if (!ui.host.isActive()) return; ui.keepScroll = true; redraw(); };\n"),
    # panel
    ("            <ol class=\"rm-rank\">\n", "            ${P.worldHtml(ui.commodity, ui.showPipes)}\n            <ol class=\"rm-rank\">\n"),
    ("['exports', '수출'], ['prospects', '개발 단계']].map(", "['exports', '수출'], ...(P.applies(ui.commodity) ? [['pipes', '파이프라인']] : []), ['prospects', '개발 단계']].map("),
    ("            : ui.tab === 'exports' ? `${X.exportsHtml(", "            : ui.tab === 'pipes' ? P.countryHtml(iso, ui.commodity, { show: ui.showPipes, limit: ui.listLimit })\n            : ui.tab === 'exports' ? `${X.exportsHtml("),
    ("        const port = ui.iso && ui.portId ? X.findPort(ui.portId) : null;\n        if (port) {",
     "        const port = ui.iso && ui.portId ? X.findPort(ui.portId) : null;\n        const pipe = ui.pipeKey ? P.find(ui.pipeKey) : null;\n        if (pipe) {\n            html = `<div class=\"rm-head\"><button type=\"button\" class=\"ec-back\" data-rm-close>← ${ui.iso ? esc(nameOf(ui.iso)) : '세계'} 목록</button></div>${P.detailHtml(pipe, nameOf)}`;\n        } else if (port) {"),
    # legend
    ("                ${ui.showPorts && X.portsFor(ui.iso, ui.commodity).length ? '<span><i class=\"rm-dot rm-dot-port\">",
     "                ${pipesOn() ? P.legendHtml(ui.commodity) : ''}\n                ${ui.showPorts && X.portsFor(ui.iso, ui.commodity).length ? '<span><i class=\"rm-dot rm-dot-port\">"),
    ("                <span><i class=\"rm-sw rm-sw-empty\"></i>자료 미확보</span></div>`;", "                <span><i class=\"rm-sw rm-sw-empty\"></i>자료 미확보</span>${pipesOn() ? P.legendHtml(ui.commodity) : ''}</div>`;"),
    # state
    ("        ui.portId = null;\n        ui.segment = null;\n        ui.wellSets.clear();\n        ui.showRefs = true;\n        ui.tab = 'facilities';",
     "        ui.portId = null;\n        ui.pipeKey = null;\n        ui.segment = null;\n        ui.wellSets.clear();\n        ui.showRefs = true;\n        ui.tab = 'facilities';"),
    ("        ui.facilityId = id || null;\n        ui.portId = null;\n", "        ui.facilityId = id || null;\n        ui.portId = null;\n        ui.pipeKey = null;\n"),
    ("        ui.commodity = key;\n        ui.facilityId = null;\n", "        ui.commodity = key;\n        ui.pipeKey = null;\n        if (ui.tab === 'pipes' && !P.applies(key)) ui.tab = 'facilities';\n        ui.facilityId = null;\n"),
    ("        ui.facilityId = null;\n        ui.wellId = null;\n        ui.portId = id;\n", "        ui.facilityId = null;\n        ui.wellId = null;\n        ui.pipeKey = null;\n        ui.portId = id;\n"),
    ("    /** Well shards are fetched only for a ticked list that is in zoom range. */\n",
     "    const selectPipe = (key) => {\n        const r = P.find(key);\n        if (!r) return;\n        ui.facilityId = null;\n        ui.wellId = null;\n        ui.portId = null;\n        ui.pipeKey = key;\n        ui.showPipes = true;\n        if (ui.tab === 'exports') ui.tab = 'pipes';\n        redraw();\n        ui.host.fitBounds(P.bounds(r));\n    };\n    const openPipes = () => {\n        const iso = ui.iso;\n        P.loadCountry(iso).then(() => {\n            if (!ui.host.isActive() || ui.iso !== iso || ui.tab !== 'pipes' || ui.pipeKey) return;\n            ui.keepScroll = true;\n            redraw();\n        });\n    };\n\n    /** Well shards are fetched only for a ticked list that is in zoom range. */\n"),
    # events
    ("            if (ui.tab === 'exports') openExports();\n            else if (was === 'exports') flyToCountry(ui.iso);",
     "            if (ui.tab === 'exports') openExports();\n            else if (was === 'exports') flyToCountry(ui.iso);\n            if (ui.tab === 'pipes') openPipes();"),
    ("        else if (t.dataset.rmPort) selectPort(t.dataset.rmPort);\n", "        else if (t.dataset.rmPipe) selectPipe(t.dataset.rmPipe);\n        else if (t.dataset.rmPort) selectPort(t.dataset.rmPort);\n"),
    ("        } else if (e.target.matches('[data-rm-ports]'))", "        } else if (e.target.matches('[data-rm-pipes]')) { ui.showPipes = e.target.checked; renderLegend(); ui.host.updateLayers(layers()); }\n        else if (e.target.matches('[data-rm-ports]'))"),
    ("        if (info.layer?.id === 'resource-monitor-lanes') return;\n        if (isWellLayer(info)) { ui.facilityId = null;",
     "        if (info.layer?.id === 'resource-monitor-lanes') return;\n        if (P.routeOf(info)) { selectPipe(P.routeOf(info).key); return; }\n        if (isWellLayer(info)) { ui.facilityId = null; ui.pipeKey = null;"),
    ("            ui.facilityId = null;\n            ui.wellId = null;\n            ui.portId = null;\n            ui.tab = 'facilities';\n            ui.flagFilter = '__nocoords';",
     "            ui.facilityId = null;\n            ui.wellId = null;\n            ui.portId = null;\n            ui.pipeKey = null;\n            ui.tab = 'facilities';\n            ui.flagFilter = '__nocoords';"),
    ("        if (info.layer?.id === 'resource-monitor-areas') { ui.facilityId = null; ui.wellId = null;", "        if (info.layer?.id === 'resource-monitor-areas') { ui.facilityId = null; ui.wellId = null; ui.pipeKey = null;"),
    ("        if (info.layer?.id === 'resource-monitor-ports') {\n            const p = info.object;", "        if (P.routeOf(info)) { h.showTooltip(info, P.tooltip(info)); return; }\n        if (info.layer?.id === 'resource-monitor-ports') {\n            const p = info.object;"),
    # lifecycle
    ("            await Promise.all([loadBase(), host.loadWorldGeo()]);", "            await Promise.all([loadBase(), host.loadWorldGeo(), P.load()]);"),
    ("        ui.facilityId = null;\n        ui.wellId = null;\n        ui.portId = null;\n        ui.wellSets.clear();\n        ui.worldType = null;", "        ui.facilityId = null;\n        ui.wellId = null;\n        ui.portId = null;\n        ui.pipeKey = null;\n        ui.wellSets.clear();\n        ui.worldType = null;"),
    ("        selectFacility: (id) => selectFacility(id),\n", "        selectFacility: (id) => selectFacility(id),\n        selectPipe: (key) => selectPipe(key),\n"),
    ("wellId: ui.wellId, tab: ui.tab })", "wellId: ui.wellId, pipeKey: ui.pipeKey, tab: ui.tab })"),
]
HTML = [
    ('    <link rel="stylesheet" href="resource-monitor.css?v=8">\n', '    <link rel="stylesheet" href="resource-monitor.css?v=8">\n    <link rel="stylesheet" href="resource-monitor-pipelines.css?v=1">\n'),
    ('    <script src="resource-monitor.js?v=11"></script>', '    <script src="resource-monitor-pipelines.js?v=2"></script>\n    <script src="resource-monitor.js?v=12"></script>'),
]


def apply(path, pairs):
    s = path.read_text(encoding="utf-8")
    for old, new in pairs:
        if old == new or new in s:
            continue
        if s.count(old) != 1:
            raise SystemExit(f"{path.name}: anchor found {s.count(old)}x: {old[:90]!r}")
        s = s.replace(old, new)
    path.write_text(s, encoding="utf-8")


apply(APP / "resource-monitor.js", JS)
apply(APP / "index.html", HTML)
print("wired")
