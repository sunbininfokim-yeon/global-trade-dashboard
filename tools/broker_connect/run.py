#!/usr/bin/env python3
"""내 증권 계좌의 보유종목을 파일로 받는다 (조회 전용). 사용법은 README.md."""
import argparse
import getpass
import json
import os
import sys
import tempfile
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import kis
import toss
from core import BrokerError, Holding, broker_block, document
from keychain import Keychain

BROKERS = {"toss": toss, "kis": kis}
SETUP = {"toss": toss.FIELDS, "kis": kis.FIELDS, "kis-paper": kis.FIELDS}
DEFAULT_OUT = Path.home() / "Downloads" / "broker-holdings.json"


def demo_block():
    d = Decimal
    return broker_block("demo", "예시 데이터", [
        Holding("KR", "005930", "삼성전자", "KRW", d(10), d(65000), None),
        Holding("US", "KO", "Coca-Cola", "USD", d(5), d("60.5"), None),
    ], True, "가짜 보유내역")


def write_private(path, doc):
    path = Path(path).expanduser().resolve()
    # 이 레포는 공개라, 보유내역이 실수로 커밋되지 않게 git 폴더 안에는 쓰지 않는다
    if any((p / ".git").exists() for p in path.parents):
        raise BrokerError("git 저장소 안에는 보유내역을 저장하지 않습니다. --out 으로 다른 폴더를 지정하세요")
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".broker-")      # mkstemp 는 0600
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return path


def collect(names, store, paper, markets):
    brokers, failed = [], []
    for name in names:
        label = BROKERS[name].LABEL
        try:
            block = BROKERS[name].fetch(store, paper=paper, markets=markets)
            brokers.append(block)
            print(f"{block['label']}: {len(block['holdings'])}종목 ({block['scope']})")
        except (BrokerError, KeyError, TypeError) as err:
            why = str(err) if isinstance(err, BrokerError) else f"응답 형식이 예상과 다릅니다 ({type(err).__name__})"
            failed.append({"id": name + ("-paper" if paper else ""), "label": label, "error": why})
            print(f"{label}: 실패 - {why}", file=sys.stderr)
    return brokers, failed


def main(argv=None, store=None):
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd, text in (("setup", "앱키를 키체인에 등록"), ("remove", "키체인에서 앱키 삭제")):
        sub.add_parser(cmd, help=text).add_argument("broker", choices=SETUP)
    f = sub.add_parser("fetch", help="보유종목 받기")
    f.add_argument("brokers", nargs="*", help="toss kis (생략하면 키를 등록한 곳 모두)")
    f.add_argument("--paper", action="store_true", help="한투 모의투자 계좌")
    f.add_argument("--markets", default="US", help="한투 해외 시장, 쉼표로 구분: US,HK,JP,SH,SZ (기본 US)")
    f.add_argument("--out", default=DEFAULT_OUT)
    f.add_argument("--demo", action="store_true", help="키 없이 예시 파일 만들기")
    a = ap.parse_args(argv)
    store = store or Keychain()
    try:
        if a.cmd == "setup":
            print("입력한 글자는 화면에 보이지 않습니다. 값은 이 Mac 의 키체인에만 저장됩니다.")
            values = {field: getpass.getpass(f"{label}: ").strip() for field, label in SETUP[a.broker]}
            if not all(values.values()):
                raise BrokerError("빈 값이 있어 저장하지 않았습니다")
            store.delete(f"{a.broker}.token")
            for field, value in values.items():
                store.set(f"{a.broker}.{field}", value)
            print("저장했습니다.")
            return 0
        if a.cmd == "remove":
            for field in [x for x, _ in SETUP[a.broker]] + ["token"]:
                store.delete(f"{a.broker}.{field}")
            print("삭제했습니다.")
            return 0

        markets = [m for m in a.markets.upper().split(",") if m]
        if bad := [m for m in markets if m not in kis.EXCHANGES]:
            raise BrokerError(f"모르는 시장입니다: {', '.join(bad)}")
        if bad := [b for b in a.brokers if b not in BROKERS]:
            raise BrokerError(f"모르는 증권사입니다: {', '.join(bad)}")
        if a.demo:
            brokers, failed = [demo_block()], []
        else:
            names = a.brokers or (["kis"] if a.paper else [n for n in BROKERS if store.get(f"{n}.{SETUP[n][0][0]}")])
            if not names:
                raise BrokerError("등록한 증권사가 없습니다. 먼저 setup toss 또는 setup kis 를 실행하세요")
            brokers, failed = collect(dict.fromkeys(names), store, a.paper, markets)
        if not brokers:
            return 1      # 하나도 못 받았으면 이전 파일을 덮어쓰지 않는다
        out = write_private(a.out, document(brokers, failed, datetime.now().astimezone().isoformat(timespec="seconds")))
        print(f"저장: {out}\n사이트의 포트폴리오 계산기 > 직접 입력 > '증권사 잔고 파일 가져오기'에서 이 파일을 고르세요.")
        return 2 if failed else 0
    except BrokerError as err:
        print(err, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
