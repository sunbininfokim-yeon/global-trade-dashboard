"""Failed stages print a masked stderr tail to the Actions log, never to public status."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import refresh_pipeline  # noqa: E402
from refresh_pipeline import run_stage, stderr_tail  # noqa: E402


def _run(code, stderr=b'', stdout=b''):
    return subprocess.CompletedProcess(args=[], returncode=code, stdout=stdout, stderr=stderr)


class StderrTailTests(unittest.TestCase):
    def test_masks_credentials_and_query_strings(self):
        raw = (b'line0\n' * 10 + b'GET https://api.example.org/data?reporter=842&subscription_key=abc123 failed\n'
               b'retry api_key=SECRETKEY service_key=K0R token=t0k secret=s3 Authorization=Bearer-x\n'
               b'ValueError: legacy monthly invalid: factors=0, bad_mass=192\n')
        tail = stderr_tail(raw)
        text = '\n'.join(tail)
        self.assertEqual(len(tail), 6)
        self.assertEqual(tail[-1], 'ValueError: legacy monthly invalid: factors=0, bad_mass=192')
        for secret in ('abc123', 'SECRETKEY', 'K0R', 't0k', 's3', 'Bearer-x', 'reporter=842'):
            self.assertNotIn(secret, text)
        self.assertIn('https://api.example.org/data?***', text)
        self.assertIn('api_key=***', text)

    def test_failed_stage_prints_tail_but_status_keeps_no_text(self):
        status = {'stages': []}
        err = b'Traceback (most recent call last):\nValueError: coverage asset is stale\n'
        out = io.StringIO()
        with patch('refresh_pipeline.subprocess.run', return_value=_run(1, stderr=err)), redirect_stdout(out):
            self.assertFalse(run_stage('release_gate', ['validate_release.py'], status))
        log = out.getvalue()
        self.assertIn('release_gate: exit=1', log)
        self.assertIn('release_gate stderr: ValueError: coverage asset is stale', log)
        public = json.dumps(status)
        self.assertNotIn('stale', public)
        self.assertNotIn('Traceback', public)
        self.assertEqual(status['stages'][0]['exit_code'], 1)

    def test_success_and_timeout_print_no_stderr(self):
        status = {'stages': []}
        out = io.StringIO()
        with patch('refresh_pipeline.subprocess.run', return_value=_run(0, stderr=b'warning: noisy\n')), redirect_stdout(out):
            self.assertTrue(run_stage('coverage', ['monthly_coverage.py'], status))
        with patch('refresh_pipeline.subprocess.run', side_effect=subprocess.TimeoutExpired('x', 1)), redirect_stdout(out):
            self.assertFalse(run_stage('coverage', ['monthly_coverage.py'], status))
        self.assertNotIn('stderr:', out.getvalue())
        self.assertEqual([s['exit_code'] for s in status['stages']], [0, 124])


if __name__ == '__main__':
    unittest.main()
