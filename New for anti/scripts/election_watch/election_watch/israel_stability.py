"""Evidence-gated inauguration and conditional election-risk review."""
from datetime import date
from urllib.parse import urlparse


def validate_stability(data, known):
    def check(ok, message):
        if not ok:
            raise ValueError('government stability: ' + message)
    check(data.get('schema') == 'israel_government_stability_v1' and data.get('cycle') == 'knesset-26', 'wrong cycle/schema')
    reviewed = date.fromisoformat(data['reviewed_on'])
    inaugurated = date.fromisoformat(data['sworn_in_date'])
    check(inaugurated <= reviewed and data.get('status') == 'sworn_in' and data.get('review_status') == 'reported', 'unsupported event')
    check(data.get('official_event_verified') is False, 'official certification not reviewed')
    check(all(data.get(k) is None for k in ('elections_called', 'next_election_date', 'collapse_probability')), 'unverified election or probability')
    sources = data['sources']
    for s in sources.values():
        url = urlparse(s['url'])
        check(url.scheme == 'https' and url.hostname and not url.username and not url.password, 'unsafe source')
        check(type(s.get('body_opened')) is bool and type(s.get('evidence_eligible')) is bool and date.fromisoformat(s['checked_on']) <= reviewed, 'bad receipt')
        check(not s['evidence_eligible'] or s['body_opened'], 'unopened source')
    def refs(row):
        check(row.get('source_ids') and all(sources.get(id, {}).get('body_opened') and sources[id]['evidence_eligible'] for id in row['source_ids']), 'missing evidence')
    refs({'source_ids': data['event_source_ids']})
    vote = data['vote']
    check(vote.get('date') == data['sworn_in_date'], 'vote date mismatch')
    check(all(type(vote.get(k)) is int and 0 <= vote[k] <= 120 for k in ('for_votes', 'against_votes', 'other')) and sum(vote[k] for k in ('for_votes','against_votes','other')) == 120, 'invalid vote total')
    check(vote['for_votes'] > vote['against_votes'] and vote.get('abstentions') is None and vote.get('absent') is None, 'inferred vote breakdown')
    refs(vote)
    factions = data['coalition_factions']
    check(factions and len({f['id'] for f in factions}) == len(factions), 'duplicate/empty faction')
    for f in factions:
        check(f['id'].startswith('isr26:') and f['id'] not in known and type(f.get('members')) is int and 0 < f['members'] <= 120, 'invalid faction')
        refs(f)
    check(type(data.get('coalition_members')) is int and sum(f['members'] for f in factions) == data['coalition_members'] <= 120, 'coalition total mismatch')
    roles = data['outside_roles']
    check(len({r['list_id'] for r in roles}) == len(roles), 'duplicate outside actor')
    for r in roles:
        check(r['list_id'] in known and r.get('role') in ('outside_support','abstained'), 'invalid outside role')
        refs(r)
    for key in ('risks','checkpoints','legal_paths'):
        rows = data[key]
        check(rows and len({r['id'] for r in rows}) == len(rows), 'duplicate/empty ' + key)
        for row in rows:
            refs(row)
    for m in data['key_ministers']:
        refs(m)
    for c in data['checkpoints']:
        check(c.get('official_date_verified') is False and c.get('completion_status') == 'unverified', 'unreviewed deadline/completion')
        check(c.get('date_status') in ('reported','agreement_relative'), 'invalid date source')
        check((c.get('date') is None) == (c['date_status'] == 'agreement_relative'), 'relative period converted to deadline')
        if c['date']:
            date.fromisoformat(c['date'])
    return data
