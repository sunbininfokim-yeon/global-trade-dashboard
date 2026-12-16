#!/usr/bin/env python3
"""Wire 자원 모니터 (resource-monitor.js) into index.html and app.js.

Re-runnable: each insertion is skipped when its marker is already present, and
the script fails loudly if an anchor it needs has moved (ui-safe-edit step 3).
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3] / 'New for anti'


def patch(path, edits):
    p = ROOT / path
    s = p.read_text(encoding='utf-8')
    for marker, anchor, new, where in edits:
        if marker in s:
            continue
        if s.count(anchor) != 1:
            sys.exit(f'{path}: anchor not unique/found ({s.count(anchor)}): {anchor[:70]!r}')
        if where == 'before_tail':
            head, tail = anchor.split('\n\n', 1)
            s = s.replace(anchor, head + '\n' + new + '\n' + tail)
        else:
            s = s.replace(anchor, anchor + new if where == 'after' else new + anchor)
    p.write_text(s, encoding='utf-8')


patch('index.html', [
    ('data-target="resource_monitor"',
     '                            <a href="#" data-target="climate">작황 모니터</a>\n',
     '                            <a href="#" data-target="resource_monitor">자원 모니터</a>\n', 'after'),
    ('resource-monitor.css',
     '    <link rel="stylesheet" href="export-controls.css?v=4">\n',
     '    <link rel="stylesheet" href="resource-monitor.css?v=1">\n', 'after'),
    ('id="resource-monitor-panel"',
     '                <!-- Election home only: a date-ordered world schedule. -->\n',
     '                <!-- 자원 모니터 (resource-monitor.js) -->\n'
     '                <div class="panel-section hidden" id="resource-monitor-panel">\n'
     '                    <div id="resource-monitor-content" class="rm-panel"></div>\n'
     '                </div>\n\n', 'before'),
    ('id="resource-monitor-legend"',
     '                <div id="export-controls-legend" class="climate-map-legend world-mini hidden"></div>\n',
     '                <!-- 자원 모니터 legend (resource-monitor.js) -->\n'
     '                <div id="resource-monitor-legend" class="climate-map-legend world-mini hidden"></div>\n', 'after'),
    ('<script src="resource-monitor.js',
     '    <script src="export-controls.js?v=12"></script>\n',
     '    <script src="resource-monitor.js?v=1"></script>\n', 'after'),
])

ADAPTER = r'''
// 자원 모니터 lives in resource-monitor.js. Same shape as exportControlsHost:
// a flat MapView (country zoom is the point of this screen), the shared
// pointer fallback for clicks, and fitBounds/panTo for the country drill-down.
const resourceMonitorPanelEl = document.getElementById('resource-monitor-panel');
const resourceMonitorViewStateChange = (params) => {
    if (currentCommodity !== 'resource_monitor') return defaultDeckViewStateChange(params);
    currentViewState = clampGlobeView(params.viewState);
    deckgl.setProps({ viewState: currentViewState });
};
const resourceMonitorHost = () => ({
    ...exportControlsHost(),
    ScatterplotLayer,
    isActive: () => currentCommodity === 'resource_monitor',
    setMap(layers, onClick, onHover) {
        if (mapContainer) {
            mapContainer.style.display = 'block';
            mapContainer.style.pointerEvents = 'auto';
        }
        currentViewState = clampGlobeView({ ...currentViewState, longitude: 30, latitude: 20, zoom: 1.1, pitch: 0, bearing: 0 });
        currentElectionMapOnClick = onClick;
        deckgl.setProps({
            views: [new MapView({ id: 'map', controller: true, repeat: true })],
            viewState: currentViewState,
            controller: { dragRotate: false, touchRotate: false },
            onViewStateChange: resourceMonitorViewStateChange,
            onClick: null,
            onHover,
            onAfterRender: () => {},
            getTooltip: null,
            pickingRadius: 4,
            getCursor: ({ isDragging, isHovering }) => (isDragging ? 'grabbing' : isHovering ? 'pointer' : 'grab'),
            layers,
        });
    },
    updateLayers(layers) {
        if (currentCommodity === 'resource_monitor') deckgl.setProps({ layers });
    },
    setPanels() {
        togglePanels({ left: true, right: false, map: true });
        panelShow(resourceMonitorPanelEl);
    },
    setHeader(title, description) {
        currentViewTitle.textContent = title;
        currentViewDesc.textContent = description;
        document.getElementById('commodity-info-panel')?.classList.add('rm-mode');
        setMapSourceNote('');
    },
    fitBounds(bounds) {
        if (currentCommodity !== 'resource_monitor' || !mapContainer) return;
        const width = mapContainer.clientWidth || window.innerWidth;
        const height = mapContainer.clientHeight || window.innerHeight;
        const pad = Math.round(Math.min(width, height) * 0.08) + 12;
        let fit;
        try {
            fit = new WebMercatorViewport({ width, height }).fitBounds(bounds, { padding: pad });
        } catch (_) { return; }
        currentViewState = clampGlobeView({ ...currentViewState, longitude: fit.longitude, latitude: fit.latitude, zoom: fit.zoom, transitionDuration: 450 });
        deckgl.setProps({ viewState: currentViewState });
    },
    panTo(longitude, latitude) {
        if (currentCommodity !== 'resource_monitor') return;
        currentViewState = clampGlobeView({ ...currentViewState, longitude, latitude, transitionDuration: 350 });
        deckgl.setProps({ viewState: currentViewState });
    },
    resetView() {
        if (currentCommodity !== 'resource_monitor') return;
        currentViewState = clampGlobeView({ ...currentViewState, longitude: 30, latitude: 20, zoom: 1.1, transitionDuration: 450 });
        deckgl.setProps({ viewState: currentViewState });
    },
});
'''

patch('app.js', [
    ("'export_controls', 'resource_monitor'",
     "const MAP_PICK_FALLBACK_VIEWS = new Set(['elections', 'export_controls'",
     ", 'resource_monitor'", 'after'),
    ('const resourceMonitorHost',
     "    hideTooltip: () => tooltipEl.classList.add('hidden'),\n});\n\n// Election UI deliberately lives in js/elections/.",
     ADAPTER, 'before_tail'),
    ("target === 'resource_monitor') return '자원 모니터",
     "    if (target === 'politics') return '세계 선거 지도와",
     "    if (target === 'resource_monitor') return '자원 모니터 — 국가를 누르면 유전·가스전·광산·제련소·제철소 위치와 운영사, 시설 실적과 국가 생산량을 지도에서 확인하세요.';\n", 'before'),
    ("if (target !== 'resource_monitor') {",
     "    if (!(window.TradeData && window.TradeData[target])) {\n        stopTradeAnim();",
     "    if (target !== 'resource_monitor') {\n"
     "        window.ResourceMonitor?.unmount();\n"
     "        panelHide(resourceMonitorPanelEl);\n"
     "        document.getElementById('commodity-info-panel')?.classList.remove('rm-mode');\n"
     "    }\n", 'before'),
    ("} else if (target === 'resource_monitor') {",
     "        window.ExportControls?.mount(exportControlsHost());\n",
     "\n    } else if (target === 'resource_monitor') {\n"
     "        currentCommodity = target;\n"
     "        stopTradeAnim();\n"
     "        stopRotation();\n"
     "        document.body.classList.remove('trade-map-mode', 'shipping-mode');\n"
     "        setClimateCommodityHeader(null);\n"
     "        hideCommodityFavStar();\n"
     "        if (chartView) {\n"
     "            chartView.classList.add('hidden');\n"
     "            chartView.style.pointerEvents = 'none';\n"
     "        }\n"
     "        window.ResourceMonitor?.mount(resourceMonitorHost());\n", 'after'),
])
print('ok')
