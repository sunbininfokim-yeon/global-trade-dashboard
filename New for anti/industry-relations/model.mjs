export const categoryLabels = {
    supply: '거래·공급',
    ownership: '지분 관계',
    other: '사업 협력',
    reference: '업종·과거 참고',
};

export function krxCode(symbol) {
    return /^(\d{6})(?:\.(?:KS|KQ))?$/i.exec(String(symbol ?? '').trim())?.[1] ?? null;
}

function companyNameKey(name) {
    return String(name ?? '').normalize('NFKC').replace(/\(주\)|주식회사|\s/g, '').toLowerCase();
}

export function companyId(data, instrument) {
    const code = krxCode(instrument?.yahoo);
    if (code) return Object.hasOwn(data.nodes, code) ? code : null;
    if (!instrument?.unlisted) return null;
    const name = companyNameKey(instrument.name_ko);
    if (!name) return null;
    const matches = Object.entries(data.nodes)
        .filter(([, node]) => !node.code && companyNameKey(node.name) === name)
        .map(([id]) => id);
    return matches.length === 1 ? matches[0] : null;
}

export function industryGroups(data, codes) {
    const holdings = [...new Set(codes)].filter((code) => Object.hasOwn(data.nodes, code));
    return Object.entries(data.themes).flatMap(([id, name]) => {
        const industry = data.paths.filter((path) => path.theme === id);
        const matched = holdings.filter((code) => industry.some((path) => path.nodes.includes(code)));
        return matched.length ? [{ id, name, holdings: matched }] : [];
    });
}

export function companyPaths(data, focus, theme = null) {
    return data.paths.filter((path) => path.nodes.includes(focus) && (!theme || path.theme === theme))
        .sort((a, b) => b.nodes.length - a.nodes.length || a.id.localeCompare(b.id));
}

export function bestPathIndex(paths, focus) {
    const bothSides = paths.findIndex((path) => {
        const position = path.nodes.indexOf(focus);
        return position > 0 && position < path.nodes.length - 1;
    });
    return Math.max(0, bothSides);
}

export function positionedNodes(path, focus) {
    const center = path.nodes.indexOf(focus);
    if (center < 0) return [];
    return path.nodes.map((id, i) => ({ id, offset: i - center, previous: path.steps[i - 1] ?? null }));
}

export function bandLabel(key) {
    return key.split('-').join('~') + '거래일';
}

export function observationBands(data, measure) {
    return data.bands.map(([lo, hi]) => {
        const key = lo + '-' + hi;
        const raw = measure.observations[key];
        return { key, ...raw };
    });
}
