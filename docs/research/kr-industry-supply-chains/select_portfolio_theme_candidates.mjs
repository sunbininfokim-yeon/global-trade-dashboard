/** Select industry-watch cards by resolved six-character KRX equity codes. */
export function selectPortfolioThemeCandidates(catalogue, holdingCodes) {
    const held = new Set(holdingCodes);
    const matches = [];
    for (const card of catalogue.cards) {
        const matchedAnchorCodes = card.anchor_codes.filter((code) => held.has(code));
        if (matchedAnchorCodes.length === 0) continue;
        matches.push({
            ...card,
            matched_anchor_codes: matchedAnchorCodes,
            already_held: held.has(card.candidate_code),
        });
    }
    return Object.entries(catalogue.themes).map(([id, label]) => ({
        theme_id: id,
        label_ko: label,
        cards: matches.filter((card) => card.theme_id === id),
    })).filter((theme) => theme.cards.length > 0);
}

/** Group direct and two-link supplier paths by company without merging their statistics. */
export function selectPortfolioThemePaths(catalogue, holdingCodes) {
    const held = new Set(holdingCodes);
    const linksByBuyer = new Map();
    for (const edge of catalogue.cards) {
        if (edge.candidate_tier !== edge.source_tier + 1) continue;
        for (const code of edge.anchor_codes) {
            const outgoing = linksByBuyer.get(code) ?? [];
            outgoing.push(edge);
            linksByBuyer.set(code, outgoing);
        }
    }

    const companies = new Map();
    for (const root of held) {
        for (const direct of linksByBuyer.get(root) ?? []) {
            const indirect = linksByBuyer.get(direct.candidate_code) ?? [];
            const nextLinks = indirect.filter((next) =>
                direct.theme_id === next.theme_id
                && direct.candidate_tier === next.source_tier
                && (direct.program_id ?? null) === (next.program_id ?? null)
                && next.candidate_code !== root
            );
            for (const path of [[direct], ...nextLinks.map((next) => [direct, next])]) {
                const last = path[path.length - 1];
                const code = last.candidate_code;
                if (!companies.has(code)) {
                    companies.set(code, {
                        candidate_code: code,
                        candidate_name_ko: last.candidate_name_ko,
                        candidate_tier: last.candidate_tier,
                        already_held: held.has(code),
                        paths: [],
                    });
                }
                const company = companies.get(code);
                company.candidate_tier = Math.min(company.candidate_tier, last.candidate_tier);
                company.paths.push({holding_code: root, edges: path});
            }
        }
    }
    return Array.from(companies.values());
}

/** Look up a listed battery leader and follow its supply paths by end use. */
export function selectBatteryEssLeader(catalogue, leaderCode) {
    const leader = catalogue.leaders?.[leaderCode];
    if (!leader) return null;

    const makeNode = (id) => ({id, ...(catalogue.companies[id] ?? catalogue.unlisted[id])});
    const tracks = Object.entries(catalogue.uses).map(([use_id, label_ko]) => ({
        use_id, label_ko, routes: [],
    }));
    const companies = selectPortfolioThemePaths(catalogue, [leaderCode]);
    for (const company of companies) {
        for (const {edges} of company.paths) {
            const first = edges[0];
            const track = tracks.find(({use_id}) => use_id === first.use_id);
            if (!track) continue;
            const ids = [leaderCode];
            if (first.via_entity_id) ids.push(first.via_entity_id);
            ids.push(...edges.map(({candidate_code}) => candidate_code));
            track.routes.push({
                candidate_code: company.candidate_code,
                supply_depth: edges.length,
                nodes: ids.map(makeNode),
                edges,
            });
        }
    }
    for (const track of tracks) track.routes.sort((a, b) => a.supply_depth - b.supply_depth);
    return {
        company: makeNode(leaderCode),
        business: makeNode(leader.business_entity_id),
        profile: leader,
        tracks,
        price_comparisons: catalogue.leader_price_comparisons[leaderCode],
    };
}
