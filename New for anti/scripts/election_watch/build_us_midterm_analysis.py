"""Join reviewed 2026 outcomes to returns, archived polls and reported finance."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.request import urlopen
import re
import unicodedata

from build_superpac import atomic_json

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / 'public/data'
CONFIG = Path(__file__).resolve().parent / 'config'
ELECTION = '2026-11-03'
NPR = 'https://apps.npr.org/2026-election-results/'
HOUSE_ROSTER = 'https://clerk.house.gov/xml/lists/MemberData.xml'
MAP_SOURCE = 'https://ballotpedia.org/Election_results,_2026:_U.S._House'
STATE_FINANCE_SOURCES = {
    'CA_governor': 'https://www.sos.ca.gov/campaign-lobbying/cal-access-resources',
    'NY_governor': 'https://publicreporting.elections.ny.gov/',
    'WA_governor': 'https://www.pdc.wa.gov/political-disclosure-reporting-data',
}
REDRAWN = set('AL CA FL LA NC OH TN TX UT'.split())
PARTIES = {'Dem': 'DEM', 'GOP': 'GOP', 'REP': 'GOP', 'Ind': 'IND', 'Lib': 'LIB', 'Grn': 'GRN',
           'Democratic': 'DEM', 'Republican': 'GOP', 'Independent': 'IND',
           'GRE': 'GRN', 'Oth': 'OTH', 'NoL': 'NOL', 'Una': 'UNA'}
SUFFIXES = {'jr', 'sr', 'ii', 'iii', 'iv'}
OFFICES = {'H': 'house', 'S': 'senate', 'G': 'governor'}
RESULT_ALIASES = {
    'USA:AL:governor': ('Tommy Tuberville', 'Thomas Tuberville'),
    'USA:MA:senate': ('Ed Markey', 'Edward Markey'),
    'USA:NY:house:03': ('Tom Suozzi', 'Thomas Suozzi'),
    'USA:RI:senate': ('Jack Reed', 'John Reed'),
    'USA:KY:house:02': ('Steven Brett "Brett" Guthrie', 'S. Guthrie'),
    'USA:PA:house:04': ('Madeleine Dean Cunnane', 'Madeleine Dean'),
}
# The Clerk uses Robert, while the member's own office uses Rob.
# https://clerk.house.gov/members/B001327
# https://bresnahan.house.gov/about/biography
INCUMBENT_ALIASES = {('B001327', 'USA:PA:house:08'): 'Rob Bresnahan'}
UNCONTESTED = {
    'USA:FL:house:10': 'https://dos.elections.myflorida.com/candidates/CanList.asp?elecid=20261103-GEN&status=All',
}
OUTPUT = PUBLIC / 'usa_midterm_analysis_v1.json'


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def party(value):
    return PARTIES.get(value, value)


def tokens(value):
    text = unicodedata.normalize('NFKD', value.casefold())
    return [token for token in re.findall(r'[a-z0-9]+', ''.join(c for c in text if not unicodedata.combining(c)))
            if token not in SUFFIXES]


def name_forms(value):
    names = [part.strip() for part in value.replace('“', '"').replace('”', '"').split(',')]
    if len(names) > 1 and tokens(names[-1]):
        value = f'{names[-1]} {names[0]}'
    else:
        value = names[0]
    quoted = re.search(r'"([^"]+)"', value)
    legal = re.sub(r'"[^"]+"', '', value)
    forms = [tokens(legal)]
    if quoted:
        forms.append(tokens(f'{quoted[1]} {legal[quoted.start():]}'))
    return [form for form in forms if len(form) >= 2]


def same_person(left, right):
    return any([part for part in a if len(part) > 1] == [part for part in b if len(part) > 1]
               and a[0] == b[0] and a[-1] == b[-1]
               for a in name_forms(left or '') for b in name_forms(right or ''))


def shortened_name(left, right):
    # Require matching first and last names, with the shorter whole name
    # embedded in order. A conflicting middle name or nickname stays held.
    for a in name_forms(left or ''):
        for b in name_forms(right or ''):
            short, full = sorted((a, b), key=len)
            if short[0] != full[0] or short[-1] != full[-1]:
                continue
            remaining = iter(full)
            if all(token in remaining for token in short):
                return True
    return False


def match_person(rows, name, affiliation, name_fields=None):
    names = name_fields or (lambda row: [row['name']])
    for comparator in (same_person, shortened_name):
        matches = [row for row in rows if row.get('party') == affiliation
                   and any(comparator(name, variant) for variant in names(row))]
        if matches:
            return matches[0] if len(matches) == 1 else None
    return None


def state_returns(directory, state):
    if directory:
        return load(directory / f'{state}.json')['results']
    with urlopen(f'{NPR}data/states/{state}.json', timeout=25) as response:
        return json.load(response)['results']


def npr_returns(directory, states, at_large, as_of):
    results = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        captures = dict(zip(states, pool.map(lambda state: state_returns(directory, state), states)))
    for state, slug in states.items():
        for race in captures[state]:
            office = OFFICES.get(race.get('office'))
            if not office or race.get('test') or race.get('state') != state:
                continue
            kind = race.get('type')
            is_runoff = state == 'LA' and kind == 'Nonpartisan Runoff Election'
            if kind not in {'General', 'Special General'} and not (state == 'LA'
                    and kind in {'Nonpartisan Election', 'Nonpartisan Runoff Election'}):
                continue
            race_id = f'USA:{state}:{office}'
            if office == 'house':
                district = '00' if state in at_large else f"{int(race['seatNumber']):02}"
                race_id += f':{district}'
            candidates = []
            for row in race['candidates']:
                name = ' '.join(filter(None, (row.get('first'), row.get('last'))))
                if not row.get('first') or str(row.get('id', '')).startswith('other-'):
                    continue
                if not isinstance(row.get('percent'), (float, int)) or not 0 <= row['percent'] <= 1:
                    continue
                candidates.append({'name': name, 'party': party(row['party']), 'pct': round(row['percent'] * 100, 2),
                                   'votes': row['votes'], 'reported_winner': row.get('winner') == 'X'})
            updated = datetime.fromtimestamp(race['updated'] / 1000, tz=timezone.utc).date().isoformat()
            if updated > as_of:
                raise ValueError(f'Unexpected source date for {race_id}')
            if race_id in results:
                existing = results[race_id]
                if is_runoff == existing['is_runoff']:
                    raise ValueError(f'Multiple returns for {race_id}')
                if existing['is_runoff']:
                    continue
            results[race_id] = {
                'source_url': f'{NPR}{slug}.html', 'source': 'NPR · AP 개표',
                'as_of': updated, 'status': 'reported_count', 'ranked_choice': bool(race.get('rankedChoice')),
                'candidates': sorted(candidates, key=lambda row: -row['votes']), 'is_runoff': is_runoff,
            }
    return results


def result_person(call, candidates):
    name = call.get('winner')
    winner = match_person(candidates, name, party(call.get('party')))
    alias = RESULT_ALIASES.get(call['race_id'])
    if not winner and alias and name == alias[0]:
        winner = match_person(candidates, alias[1], party(call.get('party')))
    return winner


def matching_return(call, candidates):
    winner = result_person(call, candidates)
    return winner if winner and winner['votes'] == max(row['votes'] for row in candidates) else None


def vote_return(call, official, media, roster):
    if call['status'] != 'called':
        return None
    if call.get('recount'):
        receipt = call['recount']
        return {**receipt, 'source': '주 선거당국 재검표', 'status': 'recount', 'ranked_choice': False,
                'candidates': [{**row, 'party': party(row['party'])} for row in receipt['candidates']]}
    if official and not media['ranked_choice'] and not media['is_runoff']:
        rows = [{**row, 'party': party(row['party'])} for row in official['candidates']]
        rows.sort(key=lambda row: -row['votes'])
        if matching_return(call, rows):
            return {'source_url': official['source_url'], 'source': official['authority_ko'],
                    'as_of': (official.get('source_published_at') or official['fetched_at'])[:10],
                    'status': 'official_count', 'ranked_choice': False, 'candidates': rows}
    if media:
        reported = [row for row in media['candidates'] if row['reported_winner']]
        if result_person(call, reported):
            return media
        # An explicit, reviewed ballot alias can reconcile the two displays.
        checked = match_person(roster, call['winner'], party(call['party']),
                               lambda row: [row['name'], *row.get('reported_name_aliases', [])])
        if checked and any(match_person(reported, variant, party(call['party']))
                           for variant in [checked['name'], *checked.get('reported_name_aliases', [])]):
            return media
    return None


def poll_for(race_id, history, rows, ranked_choice, as_of, election_kind='regular'):
    if ranked_choice:
        return None, 'ranked_choice'
    if len(rows) < 2:
        return None, 'no_comparable_votes'
    pair = rows[:2]
    options = []
    for obs in history:
        contest = f'{race_id}:2026:general'
        if (obs.get('contest_id') not in {contest, f'{contest}:{election_kind}'}
                or not obs.get('aggregation_eligibility', {}).get('eligible')
                or obs.get('display_group') != 'general' or obs.get('population') not in {'lv', 'rv'}
                or not obs.get('sample_n') or not obs.get('source_url', '').startswith('https://')
                or not obs.get('field_start') or not obs.get('field_end')
                or not obs['field_start'] <= obs['field_end'] < ELECTION):
            continue
        quality = obs.get('source_quality') or {}
        release = (quality.get('disclosure_review') or {}).get('primary_release_date') or obs.get('provider_record_date')
        if not release or not obs['field_end'] <= release <= ELECTION or release > as_of:
            continue
        ballot = quality.get('ballot_format') or ''
        if any(marker in ballot for marker in ('forced', 'simulated', 'first_preference', 'after_full_ballot', 'primary_', 'party_internal')):
            continue
        answers = [{**row, 'party': party(row.get('party'))} for row in obs['answers']]
        matched = [match_person(answers, row['name'], row['party']) for row in pair]
        if not all(row and isinstance(row.get('pct'), (float, int)) and 0 <= row['pct'] <= 100 for row in matched):
            continue
        margin = round(matched[0]['pct'] - matched[1]['pct'], 2)
        options.append({
            'pollster': obs['pollster'], 'field_end': obs['field_end'], 'field_start': obs['field_start'],
            'released_on': release, 'population': obs['population'].upper(), 'sample_n': obs['sample_n'],
            'source_url': obs['source_url'], 'sponsors': obs.get('sponsors', []),
            'quality': quality.get('label_ko'), 'ballot_format': ballot or None,
            'toplines': [row['pct'] for row in matched],
            'margin_pp': margin, 'gap_pp': round(pair[0]['pct'] - pair[1]['pct'] - margin, 2),
            'tie_break_id': obs['id'],
        })
    if not options:
        return None, 'no_matched_pre_election_poll' if history else 'no_archived_poll'
    newest = max(options, key=lambda row: (row['field_end'], row['population'] == 'LV',
                                           'initial' in (row['ballot_format'] or ''),
                                           row['released_on'], row['sample_n'], row['tie_break_id']))
    newest.pop('tie_break_id')
    return newest, 'compared'


def finance_rows(index, public):
    national = load(public / index['national_file'])
    result = {}
    for state in national['states'].values():
        for race in load(public / state['data_file'])['races']:
            result[race['race_id']] = load(public / race['data_file'])
    return result


def spending_bucket(buckets, categories):
    observed = [buckets[key] for key in categories if buckets.get(key, {}).get('records', 0)]
    if not observed:
        return None
    return [sum(row[f'{side}_cents'] for row in observed if row.get(f'{side}_cents') is not None)
            if any(row.get(f'{side}_cents') is not None for row in observed) else None
            for side in ('support', 'oppose')]


def candidate_finance(result, race, roster, display_alias=None, stage='G2026'):
    if not race:
        return {'status': 'unconnected'}
    official = (match_person(roster, result['name'], result['party'])
                or match_person(roster, display_alias, result['party']))
    fec_id = official.get('reported_fec_id') if official else None
    candidates = [{**row, 'party': result['party']} for row in race.get('candidates', [])
                  if result['party'] in {party(value) for value in row.get('reported_parties', [])}]
    matches = [row for row in candidates if fec_id and row['candidate_id'] == fec_id]
    aliases = lambda row: [row['name'], *row.get('reported_names', [])]
    candidate = matches[0] if len(matches) == 1 else (
        match_person(candidates, result['name'], result['party'], aliases)
        or match_person(candidates, display_alias, result['party'], aliases))
    if not candidate:
        return {'status': 'no_identity_match'}
    buckets = candidate.get('election_types', {}).get(stage, {}).get('totals_by_category', {})
    campaign = candidate.get('campaign_fundraising') or {}
    amounts = campaign.get('amounts') or {}
    outside = {}
    for key, categories in {
        'super_pac': ('super_pac',), 'hybrid': ('hybrid_pac',), 'single_candidate': ('single_candidate_ie',),
        'other_federal': ('other_independent_spender', 'unclassified'),
        'state_independent': ('state_independent_expenditure_committee', 'state_independent_spender_unclassified'),
    }.items():
        values = spending_bucket(buckets, categories)
        if values is not None:
            outside[key] = values
    return {
        'status': 'matched', 'receipts_cents': amounts.get('receipts_cents'),
        'coverage_end': campaign.get('coverage_end'), 'campaign_source_url': campaign.get('source_url'),
        'outside': outside, 'outside_status': race.get('status'),
        'has_unknown_stage': spending_bucket(
            candidate.get('election_types', {}).get('UNKNOWN', {}).get('totals_by_category', {}),
            ('state_independent_expenditure_committee', 'state_independent_spender_unclassified'),
        ) is not None,
    }


def match_incumbent(rows, incumbent, race_id):
    alias = INCUMBENT_ALIASES.get((incumbent['id'], race_id))
    return match_person(rows, incumbent['name'], incumbent['party']) or (
        alias and match_person(rows, alias, incumbent['party']))


def faction_results(incumbents, office, races, groups):
    by_id = {}
    contests = [r for r in races if r['office'] == office and r['status'] == 'called']
    runoffs = [r for r in races if r['office'] == office and r['status'] == 'runoff']
    for incumbent in incumbents:
        winner = any(match_incumbent([r['winner']], incumbent, r['race_id'])
                     or (r['_winner_alias'] and match_incumbent([r['_winner_alias']], incumbent, r['race_id']))
                     for r in contests)
        on_ballot = any(match_incumbent(r['_ballot'], incumbent, r['race_id']) for r in contests)
        pending = any(match_incumbent(r['candidates'], incumbent, r['race_id']) for r in runoffs)
        outcome = 'won' if winner else 'lost' if on_ballot else 'pending' if pending else 'ballot_unconfirmed'
        by_id[incumbent['id']] = {'name': incumbent['name'], 'outcome': outcome}
    output = []
    seen = set()
    for affiliation, affiliations_groups in groups.items():
        for group in affiliations_groups:
            members = [row for row in group['member_ids'] if row in by_id]
            if not members:
                continue
            seen.update(members)
            output.append({'name_ko': group['name_ko'], 'party': party(affiliation), 'source_url': group['source_url'],
                           'as_of': group.get('as_of'), 'kind': group['kind'],
                           'outcomes': [by_id[key] for key in members]})
    for affiliation in sorted({row['party'] for row in incumbents}):
        remaining = [by_id[row['id']] for row in incumbents if row['party'] == affiliation and row['id'] not in seen]
        if remaining:
            output.append({'name_ko': '분류 자료 없음', 'party': affiliation, 'outcomes': remaining})
    return output


def incumbent(row):
    name = row['name']
    if ', ' in name:
        last, first = name.split(', ', 1)
        name = f'{first} {last}'
    return {'id': row['bioguideId'], 'name': name, 'party': party(row['abbr'])}


def build(public, config, npr_dir, as_of):
    board = next(row['ui_ready'] for row in load(public / 'elections_board_v1.json')['countries'] if row['iso3'] == 'USA')
    congress = board['congress']
    gov = {row['state']: row for row in load(public / 'usa_governors_dashboard_v1.json')['states']}
    states = {row['id']: row['state'].lower().replace(' ', '-') for row in board['state_drilldown']['states']}
    calls_asset = load(public / 'usa_election_media_calls_v1.json')
    calls = calls_asset['calls']
    counts = Counter(row['race_id'].split(':')[2] for row in calls)
    if set(states) != set(gov) or len(states) != 50 or counts != {'house': 435, 'senate': 35, 'governor': 36}:
        raise ValueError('The reviewed 2026 race universe changed')
    if len({row['race_id'] for row in calls}) != len(calls):
        raise ValueError('Duplicate race in call registry')
    media = npr_returns(npr_dir, states, {row['race_id'].split(':')[1] for row in calls
                                        if row['race_id'].endswith(':house:00')}, as_of)
    if set(media) != {row['race_id'] for row in calls}:
        raise ValueError(f'Returns universe changed: {sorted(set(media) ^ {row["race_id"] for row in calls})}')
    official = load(public / 'usa_election_official_results_v1.json')['races']
    archive = load(public / 'usa_election_poll_history_2026.json')
    additional = load(config / 'usa_polls/post_election_review_2026.json')
    caucuses = load(public / 'usa_congress_dashboard_v1.json')
    federal = load(config / 'federal_matchups/2026.json')['races']
    governors = load(config / 'governor_matchups/2026.json')['contests']
    finances = load(public / 'usa_election_finance_index_v1.json')['cycles']['2026']
    if as_of < max(calls_asset['updated_at'][:10], archive['as_of']):
        raise ValueError('Analysis date precedes a source snapshot')
    spending = finance_rows(finances, public)
    states_result = {state: {'redrawn': state in REDRAWN, 'races': []} for state in states}
    house = defaultdict(dict)
    for row in congress['house_members']:
        if not row.get('is_delegate'):
            house[row['state_abbr']][f"{row['district']:02}"] = incumbent(row)
    for row in congress['vacancies']:
        if row['chamber'] == 'house':
            house[row['state']][row['district']] = {'id': None, 'name': row['prior_member'],
                                                    'party': row['prior_party_abbr'], 'vacant': True}
    state_ids = {slug.replace('-', ' '): state for state, slug in states.items()}
    senate = {state_ids[row['state'].lower()]: incumbent(row) for row in congress['senate_members']
              if row.get('up_in_2026')}
    if set(senate) != {row['race_id'].split(':')[1] for row in calls if row['race_id'].endswith(':senate')}:
        raise ValueError('The pre-election Senate roster does not match the races')
    source_keys = {}
    for call in calls:
        race_id = call['race_id']
        _, state, office, *district = race_id.split(':')
        reviewed = governors.get(state, {}) if office == 'governor' else federal.get(race_id, {})
        roster = [{**row, 'party': party(row.get('party'))} for row in reviewed.get('candidates', [])]
        prior = None
        if office == 'house' and state not in REDRAWN:
            prior = house[state].get(district[0])
        elif office == 'senate':
            prior = senate.get(state)
        elif office == 'governor':
            prior = {key: gov[state][key] for key in ('name', 'party')}
        result = vote_return(call, official.get(race_id), media[race_id], roster)
        raw_candidates = result['candidates'] if result else []
        # A named ballot may come from reviewed returns even when the vote
        # shares are held back. The canonical winner is always the call.
        names = [dict(name=row['name'], party=row['party']) for row in (raw_candidates or roster)]
        named_winner = {'name': call['winner'], 'party': party(call['party'])} if call.get('winner') else None
        counted_winner = result_person(call, raw_candidates)
        available = raw_candidates if counted_winner else roster
        winner_in_field = counted_winner or (match_person(available, named_winner['name'], named_winner['party'])
                                            if named_winner else None)
        people = ([named_winner] if named_winner else []) + [row for row in available if row is not winner_in_field]
        if not named_winner:
            people = [{**row, 'party': party(row['party'])} for row in call.get('runoff_candidates', [])]
        uncontested = UNCONTESTED.get(race_id) if named_winner and not result else None
        if uncontested:
            people = [named_winner]
        comparisons = []
        finance = spending.get(race_id)
        source_key = finance.get('source_status_key') if finance else None
        if source_key in finances['source_status']:
            source = finances['source_status'][source_key]
            source_keys[source_key] = {'as_of': source.get('last_filing_date')
                                       or (source.get('source_data_updated_at') or '')[:10] or None,
                                       'status': source['status'],
                                       'source_url': STATE_FINANCE_SOURCES.get(source_key)}
        for person in people[:2]:
            shares = counted_winner if person is named_winner else person if counted_winner else None
            comparisons.append({
                'name': person['name'], 'party': person['party'], 'pct': shares['pct'] if shares else None,
                'votes': shares['votes'] if shares else None,
                'finance': candidate_finance(person, finance, roster,
                                             shares['name'] if shares else None,
                                             stage='R2026' if media[race_id]['is_runoff'] or call['status'] == 'runoff' else 'G2026'),
            })
        shares_pair = [counted_winner, people[1]] if counted_winner and len(people) > 1 else []
        history = archive['races'].get(race_id, {}).get('observations', [])
        poll, poll_status = poll_for(race_id, history + additional.get(race_id, []), shares_pair,
                                     media[race_id]['ranked_choice'], as_of,
                                     'special' if race_id in {'USA:FL:senate', 'USA:OH:senate'} else 'regular')
        if media[race_id]['is_runoff']:
            poll, poll_status = None, 'runoff_round'
        card = {'race_id': race_id, 'office': office, 'status': call['status'], 'winner': named_winner,
                'prior': prior, 'candidates': comparisons, 'poll': poll, 'poll_status': poll_status,
                'result_url': uncontested or call['source_url'], 'finance_source_key': source_key,
                '_ballot': names, '_winner_alias': counted_winner}
        if uncontested:
            card['uncontested'] = True
        if result:
            card['return'] = {key: result[key] for key in ('source_url', 'source', 'status', 'as_of', 'ranked_choice')}
            if len(comparisons) == 2 and all(p['pct'] is not None for p in comparisons) and not result['ranked_choice']:
                card['margin_pp'] = round(comparisons[0]['pct'] - comparisons[1]['pct'], 2)
        elif call.get('runoff_date'):
            card['runoff_date'] = call['runoff_date']
        states_result[state]['races'].append(card)

    for state, record in states_result.items():
        races = record['races']
        prior = Counter(row['party'] for row in house[state].values())
        house_races = [row for row in races if row['office'] == 'house']
        if sum(prior.values()) != len(house_races):
            raise ValueError(f'{state} pre-election House baseline is incomplete')
        winners = Counter(row['winner']['party'] for row in house_races if row['winner'])
        pending = len(house_races) - sum(winners.values())
        record['house'] = {'before': dict(prior), 'won': dict(winners), 'pending': pending}
        record['factions'] = {}
        for office, people in (('house', [row for row in house[state].values() if row['id']]),
                                ('senate', [senate[state]] if state in senate else [])):
            record['factions'][office] = faction_results(people, office, races, caucuses['chambers'][office]['factions'])
        for race in races:
            del race['_ballot']
            del race['_winner_alias']
    return {'schema': 'usa_midterm_analysis_v1', 'cycle': 2026, 'as_of': as_of,
            'sources': {'house_roster': HOUSE_ROSTER, 'house_roster_as_of': congress['context_coverage']['house_source_published_on'],
                        'maps': MAP_SOURCE, 'returns': NPR, 'calls_as_of': calls_asset['updated_at'][:10],
                        'poll_archive_as_of': archive['as_of'],
                        'fec_schedule_e': 'https://www.fec.gov/data/independent-expenditures/?cycle=2026',
                        'governor_disclosures': 'https://www.fec.gov/introduction-campaign-finance/how-to-research-public-records/combined-federalstate-disclosure-and-election-directory/',
                        'finance': source_keys},
            'states': states_result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--npr-dir', type=Path, help='Use 50 saved source files; otherwise fetch the public NPR state feeds')
    parser.add_argument('--as-of', required=True, type=lambda text: datetime.strptime(text, '%Y-%m-%d').date().isoformat())
    parser.add_argument('--output', default=OUTPUT, type=Path)
    args = parser.parse_args()
    analysis = build(PUBLIC, CONFIG, args.npr_dir, args.as_of)
    atomic_json(args.output, analysis)


if __name__ == '__main__':
    main()
