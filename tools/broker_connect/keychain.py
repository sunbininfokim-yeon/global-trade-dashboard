"""앱키·토큰을 macOS 키체인에만 둔다. 파일·환경변수·명령줄 인자에는 남기지 않는다."""
import re
import subprocess

from core import BrokerError

ACCOUNT = "broker-connect"


class Keychain:
    def __init__(self, path=None):
        self.path = path      # 테스트에서 임시 키체인을 쓸 때만 지정

    def _service(self, name):
        return f"broker-connect.{name}"

    def get(self, name):
        cmd = ["/usr/bin/security", "find-generic-password", "-a", ACCOUNT, "-s", self._service(name), "-w"]
        res = subprocess.run(cmd + ([self.path] if self.path else []), capture_output=True, text=True)
        if res.returncode == 44:      # errSecItemNotFound
            return None
        if res.returncode:
            raise BrokerError("키체인을 읽지 못했습니다. 잠겨 있거나 접근을 거부한 상태인지 확인하세요")
        return res.stdout.rstrip("\n")

    def set(self, name, value):
        # `security ... -w` 의 입력 창은 128자에서 잘린다(한투 시크릿은 더 길다).
        # -i 로 표준입력에 넘기면 길이 제한도 없고 프로세스 목록에도 보이지 않는다.
        if not re.fullmatch(r"[\x21-\x7e]+", value) or re.search(r"[\"'\\]", value):
            raise BrokerError("값에 공백이나 따옴표가 섞여 있습니다. 다시 복사해 주세요")
        line = f'add-generic-password -a {ACCOUNT} -s {self._service(name)} -U -w "{value}"'
        if self.path:
            line += f' "{self.path}"'
        subprocess.run(["/usr/bin/security", "-i"], input=line + "\n", capture_output=True, text=True)
        if self.get(name) != value:
            raise BrokerError("키체인에 저장하지 못했습니다")

    def delete(self, name):
        cmd = ["/usr/bin/security", "delete-generic-password", "-a", ACCOUNT, "-s", self._service(name)]
        subprocess.run(cmd + ([self.path] if self.path else []), capture_output=True)
