"""Discover changes to USTR Section 301 listings for review."""
import argparse
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'New for anti/policy-investigations/catalog.mjs'
USTR_HOSTS = {'ustr.gov', 'www.ustr.gov', 'site.ustr.gov'}
REFERENCE_HOSTS = USTR_HOSTS | {
    'www.govinfo.gov', 'govinfo.gov', 'www.federalregister.gov',
    'public-inspection.federalregister.gov', 'www.regulations.gov', 'comments.ustr.gov',
}
DOCKET = re.compile(r'\bUSTR[-–—]\d{4}[-–—]\d{4}\b', re.I)
ATTACHMENT = re.compile(r'^(?:exhibits?|attachment(?:s)?)(?:\s|$)', re.I)
BODY_LIMIT = 2_500_000
VOID_TAGS = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}


class OfficialBody(HTMLParser):
    """Read official article body fields, excluding shared menus and footers."""

    def __init__(self):
        super().__init__()
        self.containers = 0
        self.div_depth = 0
        self.anchor = None
        self.blocks = []
        self.links = []
        self.ignored_tags = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'div':
            if self.div_depth:
                self.div_depth += 1
            elif 'field--name-body' in (attrs.get('class') or '').split():
                self.div_depth = 1
                self.containers += 1
        if not self.div_depth:
            return
        if self.ignored_tags:
            if tag not in VOID_TAGS:
                self.ignored_tags.append(tag)
            return
        if tag in {'nav', 'script', 'style'}:
            self.ignored_tags.append(tag)
        elif tag in {'p', 'li'}:
            self.blocks.append((tag, [], []))
        elif tag == 'a':
            self.anchor = (attrs.get('href') or '', [])

    def handle_data(self, data):
        if self.anchor and not self.ignored_tags:
            self.anchor[1].append(data)
        if self.blocks and not self.ignored_tags:
            self.blocks[-1][1].append(data)

    def handle_endtag(self, tag):
        if self.ignored_tags:
            if self.ignored_tags[-1] == tag:
                self.ignored_tags.pop()
        elif tag == 'a' and self.anchor:
            href, chunks = self.anchor
            pair = (href, ' '.join(''.join(chunks).split()))
            if self.blocks:
                self.blocks[-1][2].append(pair)
            else:
                self.links.append((*pair, ''))
            self.anchor = None
        elif self.blocks and tag == self.blocks[-1][0]:
            _, chunks, links = self.blocks.pop()
            context = ' '.join(''.join(chunks).split()) if len(links) == 1 else ''
            self.links.extend((*pair, context) for pair in links)
        if tag == 'div' and self.div_depth:
            self.div_depth -= 1


def link_url(raw, page):
    url = urlsplit(urljoin(page, raw))
    if url.scheme != 'https' or url.netloc.lower() not in REFERENCE_HOSTS:
        return None
    return urlunsplit(('https', url.netloc.lower(), url.path.rstrip('/') or '/', url.query, ''))


def case_slug(url):
    parts = [part for part in urlsplit(url).path.split('/') if part]
    if (len(parts) < 2 or parts[-2] != 'section-301-investigations'
            or not parts[-1].startswith('section-301-')):
        return None
    slug = parts[-1]
    if slug == 'section-301-petition-koreas-acts-policies-and-practices-concerning-coupang':
        return 'section-301-koreas-acts-policies-and-practices-concerning-coupang-petition'
    if slug == 'section-301-china-illicit-fentanyl':
        return 'section-301-china-illicit-fentanyl-petition'
    return slug


def document_key(url):
    parts = urlsplit(url)
    path = unquote(parts.path)
    if parts.hostname in {'govinfo.gov', 'www.govinfo.gov', 'www.federalregister.gov',
                          'public-inspection.federalregister.gov'}:
        number = re.search(r'/(\d{4}-\d{5})(?:[./]|$)', path)
        if number:
            return f'fr:{number[1]}'
    host = 'ustr.gov' if parts.hostname in USTR_HOSTS else parts.hostname
    return f'{host}{path}' + (f'?{parts.query}' if parts.query else '')


def extract(html, url, index=False):
    parser = OfficialBody()
    parser.feed(html)
    parser.close()
    if not parser.containers:
        raise ValueError('USTR page body missing or layout changed')
    result = {}
    for href, title, context in parser.links:
        if not href or href.startswith('#') or not title:
            continue
        candidate = link_url(href, url)
        if not candidate:
            continue
        parsed = urlsplit(candidate)
        slug = case_slug(candidate) if parsed.hostname in USTR_HOSTS else None
        if index:
            if slug:
                result.setdefault(slug, {'title': title, 'url': candidate, 'source_label': context or title})
            continue
        if ATTACHMENT.match(title) or (slug and slug == case_slug(url)):
            continue
        # Preserve official document and docket links, plus explicit body cross-references.
        if parsed.hostname in USTR_HOSTS and not (
            slug or parsed.path.startswith(('/sites/default/files/', '/about/', '/about-us/'))
            or 'section-301-investigations/' in parsed.path
        ):
            continue
        dockets = sorted({number.upper().replace('–', '-').replace('—', '-')
                          for number in DOCKET.findall(f'{title} {context} {unquote(candidate)}')})
        result.setdefault(document_key(candidate), {'title': title, 'url': candidate, 'source_label': context or title,
                                                     'dockets': dockets, 'case_slug': slug})
    if index and not result:
        raise ValueError('Official index contains no Section 301 case links')
    return result


class UstrRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if url.scheme != 'https' or url.netloc.lower() not in USTR_HOSTS or url.path.lower().endswith('.pdf'):
            raise ValueError('Unexpected redirect away from a USTR HTML page')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class SourceBlocked(RuntimeError):
    def __init__(self, status, retry_after=None):
        super().__init__(f'USTR HTTP {status}')
        self.retry_after = retry_after or ''


def cooldown(retry_after, now):
    earliest = now + timedelta(hours=4)
    try:
        retry_at = now + timedelta(seconds=int(retry_after)) if retry_after.isdecimal() else parsedate_to_datetime(retry_after)
        return max(earliest, retry_at.astimezone(timezone.utc))
    except (TypeError, ValueError, OverflowError):
        return earliest


class UstrClient:
    def __init__(self):
        self.opener = build_opener(UstrRedirects())
        self.next_request = 0

    def __call__(self, url):
        target = urlsplit(url)
        if target.scheme != 'https' or target.netloc.lower() not in USTR_HOSTS:
            raise ValueError('Expected a USTR HTML source')
        time.sleep(max(0, self.next_request - time.monotonic()))
        self.next_request = time.monotonic() + 1.5
        request = Request(url, headers={'Accept': 'text/html', 'User-Agent': 'ChokeMonitor-USTR-Review/1.0'})
        try:
            with self.opener.open(request, timeout=15) as response:
                if response.headers.get_content_type() != 'text/html':
                    raise ValueError('Expected HTML from USTR')
                content = response.read(BODY_LIMIT + 1)
                if len(content) > BODY_LIMIT:
                    raise ValueError('USTR HTML page exceeds the size limit')
                return content.decode(response.headers.get_content_charset() or 'utf-8')
        except HTTPError as error:
            if error.code in {403, 429}:
                raise SourceBlocked(error.code, error.headers.get('Retry-After')) from error
            raise


def update_observations(previous, current, *, indexed=False):
    initial = previous is None
    previous = previous or {}
    merged = {}
    for identity, record in current.items():
        old = previous.get(identity)
        if old is None:
            change = 'baseline' if initial else 'new'
        elif old['record'] != record:
            # Index aliases are represented by stable slugs, so changes remain on one case.
            change = 'changed'
        elif old['change'] == 'missing':
            change = old.get('before_missing', 'baseline')
        else:
            change = old['change']
        if indexed and record.get('case_id') and change == 'new':
            change = 'baseline'
        merged[identity] = {'record': record, 'change': change}
    for identity in previous.keys() - current.keys():
        old = previous[identity]
        merged[identity] = {'record': old['record'], 'change': 'missing',
                            'before_missing': old.get('before_missing', old['change'])}
    return merged


def discover(catalog, index_url, state, fetch, include_history, now):
    known = {case_slug(case['url']): case for case in catalog}
    if None in known or len(known) != len(catalog):
        raise ValueError('Catalog contains missing or duplicate USTR index identities')
    errors = {}
    checked = []
    state.setdefault('cases', {})
    state['last_attempt'] = now.isoformat()
    state.pop('blocked_until', None)

    try:
        indexed = extract(fetch(index_url), index_url, index=True)
        if len(indexed.keys() & known.keys()) < max(1, len(known) // 2):
            raise ValueError('Most catalogued cases are absent from the source; index left unchanged')
        state['index'] = update_observations(state.get('index'), {
            slug: {**record, 'case_id': known.get(slug, {}).get('id')}
            for slug, record in indexed.items()
        }, indexed=True)
        checked.append('index')
    except SourceBlocked as error:
        return blocked(state, error, now, errors, checked, 'index')
    except (OSError, ValueError) as error:
        return state, {'checked': checked, 'errors': {'index': str(error)}}

    for case in catalog:
        if case['group'] == 'petitions' or (case['group'] == 'history' and not include_history):
            continue
        case_id, url = case['id'], case['url']
        try:
            links = extract(fetch(url), url)
            old = state['cases'].get(case_id)
            if not links and old and any(row['change'] != 'missing' for row in old.values()):
                raise ValueError('Previously observed case page documents disappeared; saved links preserved')
            for record in links.values():
                reference = known.get(record['case_slug'])
                record['related_case_id'] = reference['id'] if reference else None
            state['cases'][case_id] = update_observations(old, links)
            checked.append(case_id)
        except SourceBlocked as error:
            return blocked(state, error, now, errors, checked, case_id)
        except (OSError, ValueError) as error:
            errors[case_id] = str(error)
    return state, {'checked': checked, 'errors': errors}


def blocked(state, error, now, errors, checked, key):
    state['blocked_until'] = cooldown(error.retry_after, now).isoformat()
    errors[key] = str(error)
    return state, {'checked': checked, 'errors': errors}


def build_report(catalog, state, outcome):
    by_id = {case['id']: case for case in catalog}
    index_candidates = [row for row in state.get('index', {}).values()
                        if row['change'] in {'new', 'changed', 'missing'} or not row['record']['case_id']]
    cases = {}
    for case_id, records in state.get('cases', {}).items():
        case = by_id.get(case_id)
        if case is None:
            continue
        known_links = {document_key(url) for url in case['links']}
        documents = [
            {**row['record'], 'change': row['change'],
             'in_reviewed_catalog': key in known_links, 'review_status': 'needs_review'}
            for key, row in records.items()
            if row['change'] in {'changed', 'missing'} or key not in known_links
        ]
        cases[case_id] = {'title': case['title'], 'documents': documents}
    return {'schema_version': 1, 'checked_at': state['last_attempt'], **outcome,
            'blocked_until': state.get('blocked_until'), 'index_candidates': index_candidates, 'cases': cases}


def load_catalog():
    code = """
      import { INVESTIGATIONS, INDEX_URL } from './New for anti/policy-investigations/catalog.mjs';
      const cases = INVESTIGATIONS.map(c => ({ id: c.id, title: c.title, url: c.url, group: c.group,
        links: [...c.documents.map(d => d.url), ...c.events.map(e => e.source),
          ...c.investigation.map(s => s.source), ...c.measures.map(s => s.source),
          ...c.deadlines.map(d => d.source), ...(c.countries || []).flatMap(x => [x.report, x.proposal])].filter(Boolean) }));
      console.log(JSON.stringify({ cases, INDEX_URL }));
    """
    return json.loads(subprocess.check_output(['node', '--input-type=module', '-e', code], cwd=ROOT, text=True))


def save_json(path, value):
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as file:
        temp = Path(file.name)
        try:
            json.dump(value, file, ensure_ascii=False, indent=2)
            file.write('\n')
            file.flush()
            os.replace(temp, path)
        finally:
            if temp.exists():
                temp.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state-dir', required=True, type=Path, help='Local directory for the checkpoint and review JSON')
    parser.add_argument('--include-history', action='store_true', help='Also check six older case groups')
    args = parser.parse_args()
    out = args.state_dir.expanduser().resolve()
    if out == ROOT or ROOT in out.parents:
        parser.error('Use a state directory outside the repository')
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (out / 'running.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(2, 'Another USTR review check is running\n')
        if (out / 'STOP').exists():
            parser.exit(2, 'USTR review check stopped by STOP file\n')
        now = datetime.now(timezone.utc)
        path = out / 'state.json'
        state = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'schema_version': 1}
        if state.get('schema_version') != 1:
            parser.error('Unsupported USTR checkpoint version')
        if state.get('blocked_until') and datetime.fromisoformat(state['blocked_until']) > now:
            parser.exit(2, f"Source cooldown until {state['blocked_until']}\n")
        catalog = load_catalog()
        state, outcome = discover(catalog['cases'], catalog['INDEX_URL'], state, UstrClient(), args.include_history, now)
        save_json(path, state)
        report = build_report(catalog['cases'], state, outcome)
        save_json(out / 'review.json', report)
        print(json.dumps({
            **outcome, 'report': str(out / 'review.json'),
            'index_candidates': len(report['index_candidates']),
            'document_candidates': sum(len(case['documents']) for case in report['cases'].values()),
        }, ensure_ascii=False))
        return 1 if outcome['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
