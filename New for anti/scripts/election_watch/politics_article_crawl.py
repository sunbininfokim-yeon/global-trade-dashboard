"""Read public article paragraphs for evidence without retaining the article text."""

from collections import Counter
from gzip import GzipFile
from html.parser import HTMLParser
import re
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

USER_AGENT = "GlobalTradeDashboard"
MAX_RESPONSE = 2_000_000
MAX_ARTICLE_CHARS = 12_000
VOID_TAGS = set("area base br col embed hr img input link meta param source track wbr".split())
HIDDEN_TAGS = {"aside", "footer", "header", "nav", "script", "style", "template", "figcaption", "form"}
TEXT_BLOCKS = {"p", "li"}
HIDDEN_CONTAINER = re.compile(r"(?:^|[\s_-])(?:byline|related|recommended|newsletter|comments|paywall|navigation|cookie)(?:[\s_-]|$)", re.I)
ROBOTS_BLOCK = re.compile(r"\b(?:noindex|noarchive|nosnippet|none)\b", re.I)
PAYWALL_MARKUP = re.compile(r'"isAccessibleForFree"\s*:\s*(?:false|"false")', re.I)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def public_response(url):
    request = Request(url, headers={
        "User-Agent": f"{USER_AGENT}/1.0 (public news source verification)",
        "Accept": "text/html, text/plain",
    })
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        if response.headers.get("Content-Encoding", "").lower() == "gzip":
            with GzipFile(fileobj=response) as stream:
                raw = stream.read(MAX_RESPONSE + 1)
        else:
            raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ValueError("Article response too large")
        return raw.decode(response.headers.get_content_charset() or "utf-8", errors="replace"), response.headers


def robots_rules(text):
    groups = []
    agents, rules = [], []
    for line in text.lstrip("\ufeff").splitlines():
        key, _, value = line.partition("#")[0].partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent" and value:
            if rules:
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(value.casefold())
        elif key in {"allow", "disallow"} and agents:
            rules.append((key == "allow", value))
    groups.append((agents, rules))
    specific = [rule for agents, rules in groups if USER_AGENT.casefold() in agents for rule in rules]
    if any(USER_AGENT.casefold() in agents for agents, _ in groups):
        return specific
    return [rule for agents, rules in groups if "*" in agents for rule in rules]


def robots_allows(rules, url):
    parts = urlsplit(url)
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    matches = []
    for allow, rule in rules:
        if not rule:
            continue
        pattern = re.escape(rule.removesuffix("$")).replace(r"\*", ".*")
        if rule.endswith("$"):
            pattern += "$"
        if re.match(pattern, path):
            matches.append((len(rule.replace("*", "").removesuffix("$")), allow))
    return max(matches, default=(0, True))[1]


class ArticleParagraphs(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.text = None
        self.text_start = 0
        self.scope = ""
        self.paragraphs = {"article": [], "main": []}
        self.blocked = False

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "meta" and (attrs.get("name") or "").lower() == "robots":
            self.blocked |= bool(ROBOTS_BLOCK.search(attrs.get("content") or ""))
        if tag in VOID_TAGS:
            return
        if tag in TEXT_BLOCKS and self.text is not None:
            self.finish_text()
        inherited = self.stack[-1][1] if self.stack else False
        container = " ".join(attrs.get(key) or "" for key in ("class", "id", "data-testid"))
        hidden = (inherited or tag in HIDDEN_TAGS or "hidden" in attrs or attrs.get("aria-hidden") == "true"
                  or attrs.get("role") in {"navigation", "dialog", "complementary"}
                  or HIDDEN_CONTAINER.search(container))
        self.stack.append((tag, hidden))
        if tag in TEXT_BLOCKS and not hidden:
            scopes = {name for name, _ in self.stack}
            self.scope = "article" if "article" in scopes else "main" if "main" in scopes else ""
            self.text = [] if self.scope else None
            self.text_start = len(self.stack) - 1

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] != tag:
                continue
            del self.stack[index:]
            if self.text is not None and index <= self.text_start:
                self.finish_text()
            break

    def finish_text(self):
        text = " ".join("".join(self.text).split())
        if text:
            self.paragraphs[self.scope].append(text)
        self.text = None

    def handle_data(self, text):
        if self.text is not None and self.stack and not self.stack[-1][1]:
            self.text.append(text)


def article_paragraphs(text):
    if PAYWALL_MARKUP.search(text):
        return []
    parser = ArticleParagraphs()
    parser.feed(text)
    parser.close()
    if parser.blocked:
        return []
    result = []
    remaining = MAX_ARTICLE_CHARS
    for paragraph in dict.fromkeys(parser.paragraphs["article"] or parser.paragraphs["main"]):
        if remaining <= 0:
            break
        result.append(paragraph[:remaining])
        remaining -= len(paragraph)
    return result


class ArticleCrawler:
    def __init__(self, hosts, reader=public_response, *, limit=24, per_host=6):
        self.hosts = set(hosts)
        self.reader = reader
        self.limit = limit
        self.per_host = per_host
        self.requests = Counter()
        self.stats = Counter()
        self.policies = {}

    def eligible(self, url):
        parts = urlsplit(url)
        return parts.scheme == "https" and parts.netloc in self.hosts and parts.path not in {"", "/"}

    def policy(self, origin):
        if origin not in self.policies:
            try:
                text, headers = self.reader(f"https://{origin}/robots.txt")
                policy = robots_rules(text) if "text/plain" in headers.get("Content-Type", "").lower() else None
            except HTTPError as error:
                policy = [] if error.code in {404, 410} else None
            except (OSError, ValueError, EOFError):
                policy = None
            self.policies[origin] = policy
        return self.policies[origin]

    def read(self, url):
        if not self.eligible(url):
            return []
        origin = urlsplit(url).netloc
        if self.stats["attempted"] >= self.limit or self.requests[origin] >= self.per_host:
            return []
        policy = self.policy(origin)
        if policy is None or not robots_allows(policy, url):
            self.stats["robots_blocked"] += 1
            return []
        self.requests[origin] += 1
        self.stats["attempted"] += 1
        try:
            text, headers = self.reader(url)
            if "text/html" not in headers.get("Content-Type", "").lower() or ROBOTS_BLOCK.search(headers.get("X-Robots-Tag", "")):
                raise ValueError("Article response does not permit extracting paragraphs")
            paragraphs = article_paragraphs(text)
        except (OSError, ValueError, EOFError, LookupError):
            paragraphs = []
        self.stats["read" if paragraphs else "unavailable"] += 1
        return paragraphs
