"""Discover changes to USTR Section 301 listings for review."""
import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'New for anti/policy-investigations/catalog.mjs'
USTR_HOSTS = {'ustr.gov', 'www.ustr.gov', 'site.ustr.gov'}
REFERENCE_HOSTS = USTR_HOSTS | {
    'www.govinfo.gov', 'govinfo.gov', 'www.federalregister.gov',
    'public-inspection.federalregister.gov', 'www.regulations.gov', 'comments.ustr.gov',
}
DOCKET = re.compile(r'\bUSTR[-–—]\d{4}[-–—]\d{4}\b', re.I)
FR_NUMBER = re.compile(r'\b\d{4}-\d{5}\b')
FR_HOST = 'www.federalregister.gov'
FR_API = f'https://{FR_HOST}/api/v1/documents.json'
FR_FIELDS = ('title', 'abstract', 'action', 'document_number', 'publication_date',
             'dates', 'docket_ids', 'html_url', 'correction_of')
GPO_HOST = 'www.govinfo.gov'
GPO_MIME_PDF = 'application/pdf'
EASTERN = ZoneInfo('America/New_York')
CONTENT_RECHECK_INTERVAL = timedelta(days=7)
TEXT_MAX_PER_RUN = 24
PDF_MAX_PER_RUN = 5
PDF_LIMIT = 32 * 1024 * 1024
CONTENT_STATE_KEYS = ('text_sha256', 'text_checked_at', 'pdf_sha256', 'pdf_checked_at')
REVIEW_DECISIONS = ('applied', 'irrelevant')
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


class OfficialRedirects(HTTPRedirectHandler):
    def __init__(self, hosts):
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if (url.scheme != 'https' or url.netloc.lower() not in self.hosts
                or (url.path.lower().endswith('.pdf') and req.get_header('Accept') != GPO_MIME_PDF)):
            raise ValueError('Unexpected redirect away from the official source')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class SourceBlocked(RuntimeError):
    def __init__(self, status, retry_after=None, source='USTR'):
        super().__init__(f'{source} HTTP {status}')
        self.retry_after = retry_after or ''


def cooldown(retry_after, now):
    earliest = now + timedelta(hours=4)
    try:
        retry_at = now + timedelta(seconds=int(retry_after)) if retry_after.isdecimal() else parsedate_to_datetime(retry_after)
        return max(earliest, retry_at.astimezone(timezone.utc))
    except (TypeError, ValueError, OverflowError):
        return earliest


class OfficialClient:
    def __init__(self, source, hosts, content_type):
        self.source = source
        self.hosts = hosts
        self.content_type = content_type
        self.opener = build_opener(OfficialRedirects(hosts))
        self.next_request = 0

    def __call__(self, url):
        return self.read(url, self.content_type, read_text_response)

    def pdf_digest(self, url):
        return self.read(url, GPO_MIME_PDF, read_pdf_response)

    def read(self, url, content_type, reader):
        target = urlsplit(url)
        if target.scheme != 'https' or target.netloc.lower() not in self.hosts:
            raise ValueError(f'Expected the configured {self.source} source')
        time.sleep(max(0, self.next_request - time.monotonic()))
        self.next_request = time.monotonic() + 1.5
        request = Request(url, headers={'Accept': content_type, 'User-Agent': 'ChokeMonitor-USTR-Review/1.0'})
        try:
            with self.opener.open(request, timeout=15) as response:
                if response.headers.get_content_type() != content_type:
                    raise ValueError(f'Expected {content_type} from {self.source}')
                return reader(response)
        except HTTPError as error:
            if error.code in {403, 429}:
                raise SourceBlocked(error.code, error.headers.get('Retry-After'), self.source) from error
            raise


def read_text_response(response):
    content = response.read(BODY_LIMIT + 1)
    if len(content) > BODY_LIMIT:
        raise ValueError('Official text response exceeds the size limit')
    return content.decode(response.headers.get_content_charset() or 'utf-8')


def read_pdf_response(response):
    advertised = response.headers.get('Content-Length')
    if advertised is not None and (not advertised.isdecimal() or int(advertised) > PDF_LIMIT):
        raise ValueError('Invalid or oversized official PDF content length')
    digest = hashlib.sha256()
    size, tail = 0, b''
    for chunk in iter(lambda: response.read(128 * 1024), b''):
        if size == 0 and not chunk.startswith(b'%PDF-'):
            raise ValueError('Missing official PDF header')
        size += len(chunk)
        if size > PDF_LIMIT:
            raise ValueError('Official PDF exceeds the size limit')
        digest.update(chunk)
        tail = (tail + chunk)[-1024:]
    if (advertised is not None and size != int(advertised)) or b'%%EOF' not in tail:
        raise ValueError('Official PDF download is incomplete')
    return digest.hexdigest()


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


def federal_register_rows(fetch, start, end):
    parameters = [
        ('conditions[agencies][]', 'trade-representative-office-of-united-states'),
        ('conditions[publication_date][gte]', start.isoformat()),
        ('conditions[publication_date][lte]', end.isoformat()),
        ('per_page', 100),
        ('order', 'oldest'),
        *(('fields[]', field) for field in FR_FIELDS),
    ]
    rows = {}
    expected_count = None
    for page in range(1, 31):
        listing = json.loads(fetch(f'{FR_API}?{urlencode([*parameters, ("page", page)])}'))
        if not isinstance(listing, dict):
            raise ValueError('Expected a Federal Register response object')
        count, pages, results = listing.get('count'), listing.get('total_pages'), listing.get('results')
        if (not isinstance(count, int) or not isinstance(pages, int)
                or not isinstance(results, list) or pages > 30 or count < 0 or pages < 0):
            raise ValueError('Unexpected Federal Register pagination')
        if expected_count is not None and count != expected_count:
            raise ValueError('Federal Register result count changed during pagination')
        expected_count = count
        for raw in results:
            row = federal_register_record(raw)
            number = row['document_number']
            if number in rows or not start <= date.fromisoformat(row['publication_date']) <= end:
                raise ValueError('Unexpected Federal Register record identity')
            rows[number] = row
        if page >= pages:
            if len(rows) != expected_count:
                raise ValueError('Incomplete Federal Register result set')
            return rows
    raise ValueError('Federal Register page limit exceeded')


def federal_register_record(raw):
    strings = ('document_number', 'publication_date', 'title', 'html_url')
    if not isinstance(raw, dict) or any(not isinstance(raw.get(field), str) for field in strings):
        raise ValueError('Invalid Federal Register record fields')
    dockets = raw.get('docket_ids') or []
    number, url = raw['document_number'], raw['html_url']
    published = date.fromisoformat(raw['publication_date'])
    if (not FR_NUMBER.fullmatch(number) or not raw['title'] or not url
            or not isinstance(dockets, list) or not all(isinstance(value, str) for value in dockets)
            or raw['publication_date'] != published.isoformat()
            or link_url(url, FR_API) != url or urlsplit(url).hostname != FR_HOST
            or document_key(url) != f'fr:{number}'):
        raise ValueError('Unexpected Federal Register record identity')
    return {field: raw.get(field) for field in FR_FIELDS}


def federal_register_by_number(fetch, numbers):
    known = sorted(numbers)
    rows = {}
    query = urlencode([('fields[]', field) for field in FR_FIELDS])
    for offset in range(0, len(known), 20):
        batch = known[offset:offset + 20]
        url = f'{FR_API.removesuffix(".json")}/{",".join(batch)}.json?{query}'
        payload = json.loads(fetch(url))
        if isinstance(payload, dict) and 'results' in payload:
            records = payload['results']
        else:
            records = [payload]
        if not isinstance(records, list):
            raise ValueError('Expected Federal Register records by document number')
        returned = {}
        for raw in records:
            row = federal_register_record(raw)
            returned[row['document_number']] = row
        if len(records) != len(batch) or returned.keys() != set(batch):
            raise ValueError('Incomplete Federal Register document-number lookup')
        rows.update(returned)
    return rows


def review_fingerprint(observation):
    material = [observation['record'], observation.get('text_sha256')]
    if 'pdf_sha256' in observation:
        material.append(observation['pdf_sha256'])
    return hashlib.sha256(json.dumps(material, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def federal_register_candidates(catalog, records, reviews=None):
    reviews = reviews or {}
    by_document, by_docket = {}, {}
    for case in catalog:
        for url in case['links']:
            by_document.setdefault(document_key(url), set()).add(case['id'])
        for docket in case.get('dockets', []):
            by_docket.setdefault(docket, set()).add(case['id'])
    output = []
    for number, item in records.items():
        row = item['record']
        title = row['title']
        header = f"{title} {row.get('action') or ''}"
        description = f"{header} {row.get('abstract') or ''}"
        docket_text = ' '.join(row.get('docket_ids') or [])
        dockets = {docket.upper().replace('–', '-').replace('—', '-') for docket in DOCKET.findall(docket_text)}
        related = FR_NUMBER.findall(json.dumps(row.get('correction_of') or '') + ' ' + description)
        known = by_document.get(f'fr:{number}', set())
        case_ids = set(known)
        for docket in dockets:
            case_ids.update(by_docket.get(docket, ()))
        for reference in related:
            case_ids.update(by_document.get(f'fr:{reference}', ()))
        if (not case_ids and number not in reviews and
                not re.search(r'\bsection\s+301\b|(?:correction|correcting).*harmonized tariff schedule', description, re.I)):
            continue
        if not known or item['change'] == 'changed' or number in reviews:
            kind = 'notice'
            if row.get('correction_of') or re.search(r'\bcorrect(?:ion|ions|ing|ed)\b', header, re.I):
                kind = 'correction'
            elif ('dates' in item.get('changed_fields', []) or
                  re.search(r'\bextension\b|\bextend(?:s|ed|ing)?\b|\bdeadline\b|\b(?:reschedul|postpon)\w*', header, re.I)):
                kind = 'schedule_or_extension'
            elif 'official_pdf' in item.get('changed_fields', []):
                kind = 'pdf_revision'
            fingerprint = review_fingerprint(item)
            review = reviews.get(number, {})
            status = review.get('decision') if fingerprint == review.get('fingerprint') else 'needs_review'
            output.append({**row, 'change': item['change'], 'kind': kind, 'dockets': sorted(dockets),
                           'case_ids': sorted(case_ids), 'in_reviewed_catalog': bool(known),
                           'changed_fields': item.get('changed_fields', []), 'fingerprint': fingerprint,
                           **({'pdf_url': govinfo_pdf_url(row)} if 'pdf_sha256' in item else {}),
                           'review_status': status, **({'review': review} if status != 'needs_review' else {})})
    return sorted(output, key=lambda row: (row['publication_date'], row['document_number']), reverse=True)


def govinfo_text_digest(fetch, record):
    published, number = record['publication_date'], record['document_number']
    url = f'https://{GPO_HOST}/content/pkg/FR-{published}/html/{number}.htm'
    html = fetch(url).replace('\x00', '')
    pre = re.search(r'<pre\b[^>]*>(.*?)</pre>', html, re.I | re.S)
    if not pre or number not in pre[1]:
        raise ValueError('GovInfo document text or identity missing')
    text = ' '.join(unescape(re.sub(r'<[^>]+>', ' ', pre[1])).split())
    return hashlib.sha256(text.encode()).hexdigest()


def govinfo_pdf_url(record):
    return f'https://{GPO_HOST}/content/pkg/FR-{record["publication_date"]}/pdf/{record["document_number"]}.pdf'


def recheck_published_content(checkpoint, watch, read_digest, now, *, kind, limit):
    records = checkpoint['records']
    checked_key, digest_key = f'{kind}_checked_at', f'{kind}_sha256'
    today = now.astimezone(EASTERN).date()
    due = sorted(watch, key=lambda number: (records[number].get(checked_key, ''), number))
    errors = {}
    for number in due[:limit]:
        row = records[number]
        checked_at = row.get(checked_key)
        if checked_at and today - datetime.fromisoformat(checked_at).astimezone(EASTERN).date() < CONTENT_RECHECK_INTERVAL:
            break
        try:
            digest = read_digest(row['record'])
        except SourceBlocked as error:
            checkpoint['blocked_until'] = cooldown(error.retry_after, now).isoformat()
            errors[f'govinfo_{kind}:{number}'] = str(error)
            break
        except (OSError, ValueError, HTTPException) as error:
            errors[f'govinfo_{kind}:{number}'] = str(error)
            continue
        review = checkpoint.get('reviews', {}).get(number)
        baseline_review = review and digest_key not in row and review.get('fingerprint') == review_fingerprint(row)
        if row.get(digest_key) not in (None, digest):
            row['change'] = 'changed'
            row['changed_fields'] = sorted(set(row.get('changed_fields', [])) | {f'official_{kind}'})
        row[digest_key] = digest
        row[checked_key] = now.isoformat()
        if baseline_review:
            review['fingerprint'] = review_fingerprint(row)
    return errors


def discover_federal_register(state, fetch, now, *, watch=(), text_fetch=None, pdf_watch=(), pdf_fetch=None):
    state.setdefault('federal_register', {})
    checkpoint = state['federal_register']
    pending_until = checkpoint.get('blocked_until')
    if pending_until and datetime.fromisoformat(pending_until) > now:
        return {'checked': [], 'errors': {'federal_register': f'Source cooldown until {pending_until}'}}
    end = now.astimezone(EASTERN).date()
    previous = checkpoint.get('through')
    start = min(date.fromisoformat(previous), end) - timedelta(days=14) if previous else end - timedelta(days=45)
    watched = set(watch) | checkpoint.get('reviews', {}).keys()
    checkpoint['last_attempt'] = now.isoformat()
    try:
        current = federal_register_rows(fetch, start, end)
        current.update(federal_register_by_number(fetch, (watched | set(pdf_watch)) - current.keys()))
    except SourceBlocked as error:
        checkpoint['blocked_until'] = cooldown(error.retry_after, now).isoformat()
        return {'checked': [], 'errors': {'federal_register': str(error)}}
    except (OSError, ValueError, HTTPException) as error:
        return {'checked': [], 'errors': {'federal_register': str(error)}}
    existing = checkpoint.get('records', {})
    # Observations outside the look-back window are retained without calling them missing.
    observations = update_observations(
        {key: existing[key] for key in current if key in existing} if previous else None, current,
    )
    for number in observations.keys() & existing.keys():
        observation, old = observations[number], existing[number]
        for key in CONTENT_STATE_KEYS:
            if key in old:
                observation[key] = old[key]
        if observation['change'] == 'changed':
            changed = {key for key, value in observation['record'].items() if old['record'].get(key) != value}
            observation['changed_fields'] = sorted(set(old.get('changed_fields', [])) | changed)
    checkpoint.update({'through': end.isoformat(), 'records': {**existing, **observations}})
    checkpoint.pop('blocked_until', None)
    errors = {}
    if text_fetch:
        errors.update(recheck_published_content(checkpoint, watched, lambda row: govinfo_text_digest(text_fetch, row),
                                                now, kind='text', limit=TEXT_MAX_PER_RUN))
    if pdf_fetch and not checkpoint.get('blocked_until'):
        errors.update(recheck_published_content(checkpoint, pdf_watch, lambda row: pdf_fetch(govinfo_pdf_url(row)),
                                                now, kind='pdf', limit=PDF_MAX_PER_RUN))
    return {'checked': ['federal_register'], 'errors': errors}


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
    fr = state.get('federal_register', {})
    fr_rows = federal_register_candidates(catalog, fr.get('records', {}), fr.get('reviews', {}))
    return {'schema_version': 1, 'checked_at': state['last_attempt'], **outcome,
            'blocked_until': state.get('blocked_until'), 'index_candidates': index_candidates, 'cases': cases,
            'federal_register': {'through': fr.get('through'), 'blocked_until': fr.get('blocked_until'),
                                 'candidates': [row for row in fr_rows if row['review_status'] == 'needs_review'],
                                 'reviewed': [row for row in fr_rows if row['review_status'] != 'needs_review']}}


def mark_reviewed(catalog, state, number, decision, fingerprint, reason, now):
    checkpoint = state.get('federal_register', {})
    rows = federal_register_candidates(catalog, checkpoint.get('records', {}), checkpoint.get('reviews', {}))
    current = next((row for row in rows if row['document_number'] == number), None)
    if not current or current['fingerprint'] != fingerprint:
        raise ValueError('Review the latest candidate and provide its current fingerprint')
    record = {'decision': decision, 'fingerprint': fingerprint, 'reason': reason}
    reviews = checkpoint.setdefault('reviews', {})
    prior = reviews.get(number, {})
    if any(prior.get(key) != value for key, value in record.items()):
        reviews[number] = {**record, 'reviewed_at': now.isoformat()}


def load_catalog():
    code = """
      import { INVESTIGATIONS, INDEX_URL } from './New for anti/policy-investigations/catalog.mjs';
      const cases = INVESTIGATIONS.map(c => ({ id: c.id, title: c.title, url: c.url, group: c.group,
        pdfWatch: c.pdfWatch || [],
        watch: [
          ...(c.countries || []).flatMap(x => x.filing?.url ? [x.filing.url] : []),
          ...c.deadlines.map(d => d.source), c.tariffSource,
        ].filter(Boolean),
        dockets: [...c.dockets, ...(c.countries || []).flatMap(x => [x.filing?.commentDocket, x.filing?.hearingDocket])].filter(Boolean),
        links: [...c.documents.map(d => d.url), ...c.events.map(e => e.source),
          ...c.investigation.map(s => s.source), ...c.measures.map(s => s.source),
          ...c.deadlines.map(d => d.source), ...(c.countries || []).flatMap(x => [x.report, x.proposal, x.filing?.url])].filter(Boolean) }));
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
    parser.add_argument('--source', choices=('ustr', 'federal-register', 'all'), default='ustr',
                        help='USTR links, Federal Register notice metadata, or both')
    parser.add_argument('--mark-reviewed', nargs=2, metavar=('DOCUMENT', 'DECISION'),
                        help='Record an applied or irrelevant decision locally without fetching')
    parser.add_argument('--fingerprint', help='Current Federal Register candidate fingerprint from review.json')
    parser.add_argument('--reason', help='Reason for the review decision')
    args = parser.parse_args()
    if args.mark_reviewed:
        number, decision = args.mark_reviewed
        if (not FR_NUMBER.fullmatch(number) or decision not in REVIEW_DECISIONS
                or not re.fullmatch(r'[a-f0-9]{64}', args.fingerprint or '') or not (args.reason or '').strip()):
            parser.error('--mark-reviewed needs a document number, applied|irrelevant, --fingerprint and --reason')
    elif args.fingerprint or args.reason:
        parser.error('--fingerprint and --reason require --mark-reviewed')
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
        catalog = load_catalog()
        if args.mark_reviewed:
            try:
                mark_reviewed(catalog['cases'], state, number, decision, args.fingerprint, args.reason.strip(), now)
            except ValueError as error:
                parser.error(str(error))
            report = build_report(catalog['cases'], state, {'checked': [], 'errors': {}})
            save_json(path, state)
            save_json(out / 'review.json', report)
            print(json.dumps({'document_number': number, 'review_status': decision}, ensure_ascii=False))
            return 0
        state['last_attempt'] = now.isoformat()
        outcome = {'checked': [], 'errors': {}}
        if args.source in ('ustr', 'all'):
            blocked_until = state.get('blocked_until')
            if blocked_until and datetime.fromisoformat(blocked_until) > now:
                outcome['errors']['index'] = f'Source cooldown until {blocked_until}'
            else:
                state, outcome = discover(catalog['cases'], catalog['INDEX_URL'], state,
                                          OfficialClient('USTR', USTR_HOSTS, 'text/html'), args.include_history, now)
        if args.source in ('federal-register', 'all'):
            keys = {document_key(url) for case in catalog['cases'] for url in case['watch']}
            watch = {key.removeprefix('fr:') for key in keys if key.startswith('fr:')}
            pdf_keys = {document_key(url) for case in catalog['cases'] for url in case['pdfWatch']}
            pdf_watch = {key.removeprefix('fr:') for key in pdf_keys if key.startswith('fr:')}
            govinfo = OfficialClient('GovInfo', {GPO_HOST}, 'text/html')
            fr = discover_federal_register(
                state, OfficialClient('Federal Register', {FR_HOST}, 'application/json'), now,
                watch=watch, text_fetch=govinfo, pdf_watch=pdf_watch, pdf_fetch=govinfo.pdf_digest,
            )
            outcome['checked'].extend(fr['checked'])
            outcome['errors'].update(fr['errors'])
        save_json(path, state)
        report = build_report(catalog['cases'], state, outcome)
        save_json(out / 'review.json', report)
        print(json.dumps({
            **outcome, 'report': str(out / 'review.json'),
            'index_candidates': len(report['index_candidates']),
            'document_candidates': sum(len(case['documents']) for case in report['cases'].values()),
            'federal_register_candidates': len(report['federal_register']['candidates']),
        }, ensure_ascii=False))
        return 1 if outcome['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
