const DATA_ROOT = '/public/data';
let currentPromise = null;
let expiresAt = 0;
let callsPromise = null;
let callsExpireAt = 0;

const fetchJson = async (name) => {
    const response = await fetch(`${DATA_ROOT}/${name}`, { cache: 'no-cache' });
    if (!response.ok) throw new Error(`${name} (${response.status})`);
    return response.json();
};

// Both files are optional until the backend PR is deployed. A failed request
// stays visible as unavailable; it must not silently become an empty poll.
export const loadUsRaceCalls = () => {
    if (!callsPromise || Date.now() >= callsExpireAt) {
        callsExpireAt = Date.now() + 15 * 60 * 1000;
        callsPromise = fetchJson('usa_election_media_calls_v1.json')
            .then((data) => data?.schema === 'usa_election_media_calls_v1' && data.cycle === 2026 ? data : null)
            .catch(() => null)
            .then((data) => {
                if (!data) callsExpireAt = Date.now() + 60 * 1000;
                return data;
            });
    }
    return callsPromise;
};

export const loadLivePolls = () => {
    if (!currentPromise || Date.now() >= expiresAt) {
        expiresAt = Date.now() + 15 * 60 * 1000;
        currentPromise = Promise.all([
        fetchJson('usa_election_live_polls_v1.json').catch(() => null),
        fetchJson('usa_election_live_polls_status_v1.json').catch(() => null),
        // Lower-confidence layer (원문 미검토). Optional: missing just means none.
        fetchJson('usa_election_unreviewed_polls_v1.json').catch(() => null),
        // Election-night media calls (AP 등, 비공식). Optional.
        loadUsRaceCalls(),
        // State-published uncertified counts (collect_official_results.py). Optional.
        fetchJson('usa_election_official_results_v1.json').catch(() => null),
        ]).then(([polls, health, unreviewed, calls, official]) => {
            if (!polls || !health) expiresAt = Date.now() + 60 * 1000;
            const board = polls || (calls || official ? { races: {} } : null);
            if (polls && unreviewed?.schema === 'usa_election_unreviewed_polls_v1' && unreviewed.as_of === polls.as_of) board.unreviewed = unreviewed;
            if (board && calls) board.mediaCalls = calls;
            if (board && official?.schema === 'usa_election_official_results_v1') board.officialResults = official;
            return { board, health };
        });
    }
    return currentPromise;
};
