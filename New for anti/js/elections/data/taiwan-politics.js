import { contestEntryFor, loadContest } from './contest-service.js';

export const TAIWAN_PARTIES = {
    KMT: '국민당',
    DPP: '민진당',
    TPP: '민중당',
    IND: '무소속',
    OTHER: '기타',
};

export const absoluteMajority = (seats) => Math.floor(seats / 2) + 1;

export const loadTaiwanPolitics = async (index) => {
    const entry = contestEntryFor({ id: 'twn-2026-local' }, index);
    const [snapshot, contest] = await Promise.all([
        fetch('/public/data/twn_political_analysis_v1.json', { cache: 'no-store' })
            .then((response) => response.ok ? response.json() : null).catch(() => null),
        loadContest(entry),
    ]);
    if (snapshot?.schema !== 'twn_political_analysis_v1' || !snapshot.local || !snapshot.legislature) return null;
    return { ...snapshot, contest };
};

export const taiwanLocalRows = ({ local, contest }) => (contest?.columns || [])
    .flatMap((column) => column.districts || [])
    .map((district) => {
        const winner = district.candidates?.find((candidate) => candidate.elected === true);
        const council = local.councils[district.id];
        const majority = council ? absoluteMajority(council.total) : null;
        // Unaffiliated members and several minor parties don't vote as a single party.
        const majorityParty = council && ['KMT', 'DPP', 'TPP'].find((party) => council.seats[party] >= majority);
        return { district, winner, council, majority, majorityParty, recount: local.recounts[district.id] };
    });

export const taiwanLegislatureScenario = (legislature, winners = {}, excludedDistricts = new Set()) => {
    const seats = { ...legislature.caucuses, OTHER: 0 };
    for (const district of legislature.districts) {
        if (excludedDistricts.has(district.id)) continue;
        const choice = winners[district.id];
        const party = Object.hasOwn(seats, choice) ? choice : district.incumbent_party;
        seats[district.incumbent_party] -= 1;
        seats[party] += 1;
    }
    return { seats, majority: absoluteMajority(legislature.seats_total) };
};
