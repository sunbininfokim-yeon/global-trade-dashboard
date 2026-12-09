"""Validate a reported formation announcement separately from election returns."""
from datetime import date
from urllib.parse import urlparse


def validate_government(data, known):
    def check(ok, message):
        if not ok:
            raise ValueError('government formation: ' + message)
    check(data.get('schema') == 'israel_government_formation_v1' and data.get('cycle') == 'knesset-26', 'wrong schema or cycle')
    reviewed = date.fromisoformat(data['reviewed_on'])
    event = date.fromisoformat(data['event_as_of'])
    announcement = date.fromisoformat(data['announcement_date'])
    check(announcement <= event <= reviewed, 'future event')
    check(data.get('status') == 'formation_announced' and data.get('review_status') == 'reported', 'unsupported state transition')
    check(all(data.get(key) is None for key in ('government_formed', 'sworn_in_date', 'plenum_notification_date', 'confidence_vote_date', 'confidence_deadline')), 'unverified vote or inauguration must remain null')
    vote = data['confidence_vote']
    check(vote.get('status') == 'awaiting_vote' and all(vote.get(k) is None for k in ('for_votes', 'against_votes', 'abstentions')), 'unverified vote counts')
    check(date.fromisoformat(data['mandate_reported_date']) <= announcement, 'mandate after announcement')
    sources = data['sources']
    for source in sources.values():
        url = urlparse(source['url'])
        check(url.scheme == 'https' and url.hostname and not url.username and not url.password, 'unsafe source')
        check(type(source.get('body_opened')) is bool and type(source.get('evidence_eligible')) is bool and date.fromisoformat(source['checked_on']) <= reviewed, 'invalid source receipt')
        check(not source['evidence_eligible'] or source['body_opened'], 'unopened evidence')
    def refs(ids):
        check(ids and all(sources.get(id, {}).get('body_opened') and sources[id]['evidence_eligible'] for id in ids), 'unreviewed event evidence')
    refs(data['announcement_source_ids'])
    refs(data['mandate_source_ids'])
    factions = data['factions']
    check(factions and len({f['id'] for f in factions}) == len(factions), 'duplicate or empty faction set')
    for f in factions:
        check(f['id'].startswith('isr26:') and f['id'] not in known, 'current faction cannot overwrite electoral list')
        check(type(f.get('reported_members')) is int and 0 < f['reported_members'] <= 120, 'invalid reported members')
        check(f.get('electoral_list_refs') and set(f['electoral_list_refs']) <= known, 'unknown electoral provenance')
        refs(f['source_ids'])
    check(type(data.get('reported_base_members')) is int and 0 < data['reported_base_members'] <= 120 and sum(f['reported_members'] for f in factions) == data['reported_base_members'], 'reported base does not match factions')
    roles = data['support_roles']
    check(len({r['list_id'] for r in roles}) == len(roles), 'duplicate support actor')
    for r in roles:
        check(r['list_id'] in known and r.get('role') in {'reported_external_support', 'possible_external_support', 'negotiating'}, 'invalid outside role')
        check(type(r.get('reported_members')) is int and 0 < r['reported_members'] <= 120, 'invalid outside members')
        refs(r['source_ids'])
    for step in data['next_steps']:
        check(step.get('date') is None, 'unverified next-step date')
        refs(step['source_ids'])
    return data
