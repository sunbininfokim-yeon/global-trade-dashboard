#!/usr/bin/env python3
"""app.js: stop a climate render that finishes after the user has left the view.

Re-runnable (ui-safe-edit step 3). Every anchor must match exactly once.
"""
import pathlib
import sys

P = pathlib.Path(__file__).resolve().parents[3] / 'New for anti' / 'app.js'
s = P.read_text(encoding='utf-8')
if 'let climateRenderSeq' in s:
    sys.exit('already applied')


def rep(a, b):
    global s
    if s.count(a) != 1:
        sys.exit(f'anchor x{s.count(a)}: {a[:90]!r}')
    s = s.replace(a, b)


rep("""const showClimateWorld = async () => {
    try {
    await loadClimateRegistry();
    climateLevel = 'world';""", """// A climate render awaits many files, and used to carry on after the user had
// picked another view: it re-opened the forecast panel and replaced the map
// layers there (2026-12-22: 원자재 -> 자원 모니터 on a phone left the crop map
// on top, so no country or facility could be tapped). Each render takes a
// number; a newer render or any setView() makes the older one stale, and it
// stops at its next await instead of touching the screen.
let climateRenderSeq = 0;
const climateRenderGuard = () => {
    const seq = ++climateRenderSeq;
    return () => seq !== climateRenderSeq || currentCommodity !== 'climate';
};

const showClimateWorld = async () => {
    const stale = climateRenderGuard();
    try {
    await loadClimateRegistry();
    if (stale()) return;
    climateLevel = 'world';""")
rep("""    await renderClimateWorldLeft();
    await renderClimateWorldRight();
    // World: left only""", """    await renderClimateWorldLeft();
    if (stale()) return;
    await renderClimateWorldRight();
    if (stale()) return;
    // World: left only""")
rep("""        await loadSeaIce();
        renderSeaIcePanel();
    } else if (selectedOceanRegion) {""", """        await loadSeaIce();
        if (stale()) return;
        renderSeaIcePanel();
    } else if (selectedOceanRegion) {""")
rep("""    await loadSstRegions();
    await loadSeaIce();

    const labels =""", """    await loadSstRegions();
    await loadSeaIce();
    if (stale()) return;

    const labels =""")
rep("""    refreshClimateCityTemps().then(() => {
        if (climateLevel === 'world') renderClimateWorldLeft();""", """    refreshClimateCityTemps().then(() => {
        if (!stale() && climateLevel === 'world') renderClimateWorldLeft();""")
rep("""    const s = await climateCountrySummary(cfg);
    if (climateLevel !== 'world') return;
    const g = await loadClimateGlobal();""", """    const s = await climateCountrySummary(cfg);
    const g = await loadClimateGlobal();
    // climateLevel is reset to 'world' on leaving, so it cannot tell alone.
    if (climateLevel !== 'world' || currentCommodity !== 'climate') return;""")
rep("""const showClimateCountry = async (countryName) => {
    try {
    await loadClimateRegistry();
    const cfg""", """const showClimateCountry = async (countryName) => {
    const stale = climateRenderGuard();
    try {
    await loadClimateRegistry();
    if (stale()) return;
    const cfg""")
rep("""    const points = await buildRegionPoints(cfg);

    currentViewTitle""", """    const points = await buildRegionPoints(cfg);
    if (stale()) return;

    currentViewTitle""")
rep("""    const admin1 = await loadAdmin1(cfg.iso);
    // Req 4""", """    const admin1 = await loadAdmin1(cfg.iso);
    if (stale()) return;
    // Req 4""")
rep("""    await renderCountryPanel(cfg, points);
    // Stage 2: map full width""", """    await renderCountryPanel(cfg, points);
    if (stale()) return;
    // Stage 2: map full width""")
rep("""const setView = (target) => {
    updatePageMeta(target);""", """const setView = (target) => {
    climateRenderSeq += 1; // any navigation invalidates a climate render in flight
    updatePageMeta(target);""")
P.write_text(s, encoding='utf-8')
print('applied')
