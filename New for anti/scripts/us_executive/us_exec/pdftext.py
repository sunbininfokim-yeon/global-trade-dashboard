"""Text of a PDF's first pages, read in a process of its own.

pypdf is pure Python: one page of dense vector charts can keep it busy for many
minutes while holding every other thread back. A process can be stopped.

  python -m us_exec.pdftext <pages> < file.pdf   -> {"text": ..., "made": "YYYY-MM-DD"|null}
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional

SECONDS = 45


def read(body: bytes, pages: int, seconds: float = SECONDS) -> Dict[str, Optional[str]]:
    try:
        done = subprocess.run([sys.executable, "-m", "us_exec.pdftext", str(pages)], input=body, capture_output=True,
                              timeout=seconds, cwd=Path(__file__).resolve().parents[1])
    except subprocess.TimeoutExpired:
        raise ValueError("PDF too slow to read") from None
    if done.returncode:
        raise ValueError("PDF unreadable: " + (done.stderr.decode("utf-8", "replace").strip().splitlines() or ["?"])[-1][:60])
    return json.loads(done.stdout)


def main() -> None:
    import logging
    from pypdf import PdfReader
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    reader = PdfReader(io.BytesIO(sys.stdin.buffer.read()))
    raw = "\n".join((page.extract_text() or "") for page in reader.pages[:int(sys.argv[1])])
    made = None
    try:
        created = reader.metadata and reader.metadata.creation_date
        made = created.date().isoformat() if created else None
    except Exception:  # noqa: BLE001 -- malformed PDF dates are common
        pass
    print(json.dumps({"text": raw, "made": made}))


if __name__ == "__main__":
    main()
