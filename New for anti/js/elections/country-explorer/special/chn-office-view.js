// Apply only office changes from explicit appointment notices to the existing organization chart.
export const chinaOfficeView = (country, briefing) => {
    country = { ...country, china_politics_feed: briefing };
    const council = country.leadership?.party_state?.state_council;
    if (!council?.constituent_departments || !briefing.office_events?.length) return country;
    const affected = new Set(briefing.office_events.map(({ title }) => title));
    const terms = briefing.office_terms || [];
    const departments = council.constituent_departments.map((department) => {
        const history = terms.filter((term) => term.office_id === department.id);
        if (!history.some((term) => affected.has(term.title_pattern))) return department;
        const current = history.find((term) => !term.until);
        if (current?.name === department.minister?.name_zh) return department;
        return {
            ...department,
            minister: current ? {
                name_zh: current.name, name_ko: current.label, since: current.since,
                status: 'incumbent', official_url: current.source_url,
            } : { name_ko: '공석', status: 'vacant' },
            predecessor: history.filter((term) => term.until).map((term) => ({ name_ko: term.label })).at(-1)
                || department.predecessor,
        };
    });
    return {
        ...country,
        leadership: {
            ...country.leadership,
            party_state: {
                ...country.leadership.party_state,
                state_council: { ...council, constituent_departments: departments },
            },
        },
    };
};
