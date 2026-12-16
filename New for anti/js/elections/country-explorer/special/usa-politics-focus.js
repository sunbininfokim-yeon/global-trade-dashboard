const FOCUS = {
    'senate-dem-leadership': ['상원 민주당 지도부', /\b(?:schumer|van hollen|schatz|baldwin|senate democrats?|senate democratic)\b.*\b(?:leader(?:ship)?|whip|succession|successor|caucus|majority|committee term limits)\b|\b(?:leader(?:ship)?|whip|succession|successor)\b.*\b(?:schumer|van hollen|schatz)\b/i],
    'senate-gop-leadership': ['상원 공화당 지도부', /\b(?:thune|barrasso|senate republicans?|senate republican)\b.*\b(?:leader(?:ship)?|whip|conference|minority|majority)\b|\b(?:leader(?:ship)?|whip)\b.*\b(?:thune|barrasso)\b/i],
    'ny-senate-2028': ['2028년 뉴욕 상원', /\b(?:ocasio[ -]cortez|aoc|schumer)\b.*(?=.*\b(?:senate|schumer['’]s seat)\b)(?=.*\b(?:2028|new york|ny|run|bid|campaign|retir\w*)\b)|\b(?:2028|new york)\b.*\bsenate\b.*\b(?:ocasio[ -]cortez|aoc|schumer)\b/i],
    'president-2028': ['2028년 대선·부통령', /^(?=.*\b2028\b)(?=.*\b(?:presiden\w*|white house|running mate|vp pick)\b)/i],
    'USA:MN:house:01': ['미네소타 연방하원 1구', /^(?=.*\b(?:brad finstad|jake johnson|minnesota(?:['’]s)? (?:1st|first))\b)(?=.*\b(?:recount|election|congress\w*|ballot\w*|certif\w*)\b)/i],
    'USA:NE:house:02': ['네브래스카 연방하원 2구', /^(?=.*\b(?:denise powell|nebraska(?:['’]s)? (?:2nd|second))\b)(?=.*\b(?:house|congress\w*|elect\w*|seat|midterm\w*)\b)/i],
    'USA:NC:house:09': ['노스캐롤라이나 연방하원 9구', /^(?=.*\b(?:richard ojeda|north carolina(?:['’]s)? (?:9th|ninth))\b)(?=.*\b(?:house|congress\w*|elect\w*|seat|speaker|midterm\w*)\b)/i],
    'house-cpc': ['의회 진보 코커스', /\b(?:congressional progressive caucus|house progressive caucus)\b/i],
    'house-newdem': ['뉴민주연대', /\b(?:new democrat coalition|new dems)\b/i],
    'house-bluedog': ['블루독 연대', /\bblue[ -]dog(?:s| coalition| caucus)\b/i],
    'house-psc': ['문제해결 코커스', /\bproblem solvers caucus\b/i],
    'house-hfc': ['하원 프리덤 코커스', /\bhouse freedom caucus\b|^(?=.*\bfreedom caucus\b)(?=.*\b(?:jim jordan|andrew clyde|u\.s\. house)\b)/i],
    'house-mainstreet': ['메인스트리트 코커스', /\b(?:republican main street caucus|house main street caucus|main street caucus)\b/i],
    'house-rsc': ['공화당 연구위원회', /\brepublican study committee\b/i],
    'house-rg2': ['공화당 거버넌스 그룹', /\brepublican governance group\b/i],
    'governors-dga': ['민주당 주지사협회', /\bdemocratic governors association\b|^(?=.*\b(?:hobbs|healey|beshear)\b)(?=.*\b(?:governors association|DGA)\b)/i],
    'governors-rga': ['공화당 주지사협회', /\brepublican governors association\b|^(?=.*\b(?:tate reeves|sarah (?:huckabee )?sanders|kelly armstrong)\b)(?=.*\b(?:governors association|RGA)\b)/i],
};

export const usaPoliticsFocusLabels = Object.fromEntries(Object.entries(FOCUS).map(([id, [label]]) => [id, label]));

// Use English headlines as evidence. A general article about a member cannot
// establish relevance to their caucus, or create a membership record.
export const matchesUsaPoliticsFocus = (row, id) => Object.hasOwn(FOCUS, id) && FOCUS[id][1].test(row.title || '');
