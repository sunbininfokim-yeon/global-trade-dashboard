#!/usr/bin/env python3
"""DART 고유번호 목록(corpCode.xml, 한 번 호출) -> 비상장 회사 이름 검색용 조각 파일.

New for anti/public/data/dart_names/<받침 뺀 첫 음절>.json = {corp_code: name}. 기업 가치 계산기 검색이
상장사·사업보고서 제출사에서 못 찾으면 검색어 첫 글자의 조각 하나만 받아 찾는다 (하이호금속처럼
감사보고서만 내는 비상장사). 고른 회사의 재무는 빌더가 최신 감사보고서로 만든다.

Usage: DART_API_KEY=... python3 tools/ops/build_dart_name_shards.py
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools' / 'ops'))
from build_kfa_pecr_snapshots import Dart  # noqa: E402

OUT = ROOT / 'New for anti' / 'public' / 'data' / 'dart_names'


def shard(name: str) -> str:
    """검색어와 이름이 같은 조각에 떨어지도록: 정규화한 첫 글자의 초성 (영문·숫자는 '_')."""
    s = re.sub(r'\(주\)|㈜|주식회사|\(유\)|유한회사|\(재\)|\(사\)|\s', '', name)
    c = s[:1]
    if '가' <= c <= '힣':
        # 받침을 뺀 첫 음절 ('한국' -> '하'): 조각 하나가 수십 KB
        i = ord(c) - 0xAC00
        return chr(0xAC00 + (i // 28) * 28)
    return '_'


def main() -> int:
    key = os.environ.get('DART_API_KEY', '').strip()
    if not key:
        print('DART_API_KEY is not set', file=sys.stderr)
        return 2
    dart = Dart(key, Path(os.environ.get('TMPDIR', '/tmp')) / 'kfa_pecr_cache')
    with zipfile.ZipFile(io.BytesIO(dart.get_bytes('corpCode.xml'))) as z:
        s = z.read(z.namelist()[0]).decode('utf-8')
    rows = re.findall(r'<corp_code>(\d+)</corp_code>\s*<corp_name>([^<]*)</corp_name>.*?<stock_code>([^<]*)</stock_code>', s, re.S)
    out: dict[str, dict] = {}
    for corp, name, stock in rows:
        if stock.strip():          # 상장사는 기존 검색 목록에 있다
            continue
        out.setdefault(shard(name), {})[corp] = name.strip()
    OUT.mkdir(parents=True, exist_ok=True)
    for k, v in out.items():
        (OUT / f'{k}.json').write_text(json.dumps(dict(sorted(v.items())), ensure_ascii=False, separators=(',', ':')) + '\n')
    sizes = sorted(len(v) for v in out.values())
    print(f'{len(out)} shards, largest {sizes[-1]} names, median {sizes[len(sizes) // 2]}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
