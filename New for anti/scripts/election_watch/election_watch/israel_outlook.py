"""Dated risk outlook: what could end the government, and when."""
from datetime import date, timedelta
from urllib.parse import urlparse

BASES = ('reported', 'target', 'calculated')


def election_after(determining_day):
    """Last Tuesday before the end of 90 days (Basic Law: The Knesset, 36a)."""
    day = determining_day + timedelta(days=90)
    return day - timedelta(days=(day.weekday() - 1) % 7)


def validate_outlook(data):
    def check(ok, message):
        if not ok:
            raise ValueError('government outlook: ' + message)
    check(data.get('schema') == 'israel_government_outlook_v1' and data.get('cycle') == 'knesset-26', 'wrong cycle/schema')
    reviewed = date.fromisoformat(data['reviewed_on'])
    check(data['collapse_probability'] is None and data['elections_called'] is None, 'probability or called election')
    sources = data['sources']
    for row in sources.values():
        url = urlparse(row['url'])
        check(url.scheme == 'https' and url.hostname and not url.username and not url.password, 'unsafe source')
        check(row.get('evidence_basis') in ('opened', 'search_excerpt') and date.fromisoformat(row['checked_on']) <= reviewed, 'bad receipt')

    def refs(row):
        check(row.get('source_ids') and all(key in sources for key in row['source_ids']), 'missing evidence')
    deadline = data['deadline']
    refs(deadline)
    passed_by, dissolved, election = (date.fromisoformat(deadline[key]) for key in ('budget_pass_by', 'dissolution_on', 'election_on'))
    check(dissolved == passed_by + timedelta(days=1), 'dissolution is not the day after the deadline')
    check(election == election_after(dissolved) and deadline['election_basis'] == 'calculated', 'election day does not follow the rule')
    days = []
    for row in data['timeline']:
        refs(row)
        check(row['date_basis'] in BASES and type(row['approximate']) is bool, 'date basis')
        check(row['kind'] in ('gate', 'risk', 'deadline', 'break'), 'timeline kind')
        days.append(date.fromisoformat(row['date']))
    check(days == sorted(days), 'timeline order')
    by_id = {row['id']: row['date'] for row in data['timeline']}
    check((by_id['budget-pass'], by_id['dissolution'], by_id['election'])
          == (deadline['budget_pass_by'], deadline['dissolution_on'], deadline['election_on']), 'timeline and deadline differ')
    for key in ('timeline', 'routes', 'stabilizers'):
        check(data[key] and len({row['id'] for row in data[key]}) == len(data[key]), 'duplicate/empty ' + key)
    for row in [*data['routes'], *data['stabilizers']]:
        refs(row)
    for row in data['no_confidence_votes']:
        refs(row)
        check(date.fromisoformat(row['date']) <= reviewed and 0 <= row['for_votes'] <= 120 and row['required'] == 61, 'no-confidence vote')
    return data
