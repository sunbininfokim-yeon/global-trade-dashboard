"""접근토큰 재사용. 토스는 새로 받으면 앞 토큰이 죽고, 한투는 1분에 한 번만 내준다."""
import json
import time

MARGIN = 600


def cached(store, name, issue, now=time.time, fresh=False):
    if not fresh:
        try:
            saved = json.loads(bytes.fromhex(store.get(name) or "").decode())
            if saved["until"] - MARGIN > now():
                return saved["token"]
        except (ValueError, KeyError, TypeError):
            pass
    token, seconds = issue()
    # 키체인 입력에 따옴표를 쓸 수 없어 hex 로 넣는다
    store.set(name, json.dumps({"token": token, "until": now() + seconds}).encode().hex())
    return token
