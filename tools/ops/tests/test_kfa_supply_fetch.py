"""build_kfa_supply 의 받기: 호출 간격은 스레드 수와 무관, 실패와 '원문 없음' 구분."""
import io
import sys
import threading
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_kfa_supply as B  # noqa: E402


def _zip(receipt, text):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w') as z:
        z.writestr(f'{receipt}.xml', text)
    return buf.getvalue()


def _serve(body):
    res = mock.MagicMock()
    res.__enter__.return_value.read.return_value = body
    return mock.patch.object(B.urllib.request, 'urlopen', return_value=res)


class FetchTest(unittest.TestCase):
    def test_pacer_spaces_calls_across_threads(self):
        pacer, at = B.Pacer(0.05), []
        ts = [threading.Thread(target=lambda: (pacer.wait(), at.append(time.monotonic()))) for _ in range(6)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertGreaterEqual(max(at) - min(at), 0.05 * 5 * 0.9)

    def test_fetch_ahead_keeps_order_bounds_and_stops(self):
        now, peak, lock, seen = [0], [0], threading.Lock(), []

        def fetch(x):
            with lock:
                now[0] += 1
                peak[0] = max(peak[0], now[0])
            time.sleep(0.01)
            with lock:
                now[0] -= 1
            if x == 3:
                raise B.DownloadFailed('x')
            return x
        for x, r in B.fetch_ahead(range(1, 40), fetch, 4, lambda: len(seen) < 10):
            seen.append((x, r))
        self.assertEqual([x for x, _ in seen], list(range(1, len(seen) + 1)))
        self.assertIsInstance(seen[2][1], B.DownloadFailed)
        self.assertLessEqual(peak[0], 4)
        self.assertLess(len(seen), 16)

    def test_status_codes(self):
        with _serve(_zip('1', '<a/>')):
            self.assertEqual(B.main_doc('k', '1'), '<a/>')
        with _serve(b'<result><status>014</status></result>'):
            self.assertIsNone(B.main_doc('k', '1'))
        with _serve(b'<result><status>020</status></result>'), self.assertRaises(B.BudgetExhausted):
            B.main_doc('k', '1')
        with _serve(b'<result><status>800</status></result>'), self.assertRaises(B.DownloadFailed):
            B.main_doc('k', '1')

    def test_retries_count_as_calls(self):
        spend = mock.Mock()
        with mock.patch.object(B.urllib.request, 'urlopen', side_effect=OSError('x')), mock.patch.object(B.time, 'sleep'), \
                self.assertRaises(B.DownloadFailed):
            B.main_doc('k', '1', spend=spend)
        self.assertEqual(spend.call_count, 3)


if __name__ == '__main__':
    unittest.main()
