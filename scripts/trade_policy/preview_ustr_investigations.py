"""Loopback-only policy navigation preview; public source snapshot, empty DB fixture."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import json

ROOT = Path(__file__).resolve().parents[2] / 'New for anti'
HTML = '''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ChokeMonitor · USTR 통상조사 검토</title><link rel="stylesheet" href="/style.css"><style>body{display:block!important;overflow:auto!important;background:#0b1220;color:#e2e8f0;margin:0;font-family:system-ui,sans-serif}#preview{position:static!important;display:block!important;width:100%;max-width:1320px;margin:auto;min-height:100vh;overflow:visible!important}.policy-surface-inner{padding:24px!important;max-width:none!important}.preview-label{padding:10px 24px;border-bottom:1px solid #27364a;color:#9caec4;font-size:11px}@media(max-width:540px){.policy-surface-inner{padding:12px!important}}</style></head><body><div class="preview-label">ChokeMonitor · 로컬 UI 검토 · 기관·법안 DB는 빈 테스트 자료</div><main id="preview"></main><script src="/policy-evidence.js"></script><script src="/policy.js"></script><script>const render=()=>USPolicy.render('us-executive',document.getElementById('preview'));window.addEventListener('popstate',render);render();</script></body></html>'''
RICE_HTML = '''<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>ChokeMonitor · 쌀 원자재 검토</title>
<link rel="stylesheet" href="/style.css"><style>body{display:block!important;overflow:auto!important;background:#0b1220;color:#e2e8f0;margin:0;font-family:system-ui,sans-serif}main{padding:18px;max-width:550px}</style>
</head><body><main><p>ChokeMonitor · 원자재 로컬 검토</p><h1>쌀</h1>
<button id="rice-view">쌀</button> <button id="wheat-view">밀</button>
<div id="news-content"><div class="trade-focus-card"><div id="futures-slot"></div></div></div></main>
<script>let currentCommodity='rice';let tradeFocusCountry=null;</script><script src="/grain-balance.js"></script>
<script>
for (const id of ['rice', 'wheat']) document.getElementById(id+'-view').onclick=()=>{
    currentCommodity=id; document.querySelector('h1').textContent=id==='rice'?'쌀':'밀'; GrainBalance.render();
};
GrainBalance.render();
</script></body></html>'''
ASSETS = {
    '/style.css', '/policy.js', '/policy-evidence.js', '/grain-balance.js',
    '/policy-investigations/view.mjs', '/policy-investigations/catalog.mjs', '/policy-investigations/style.css',
    '/policy-investigations/country-notices.mjs',
    '/rice-monitor/view.mjs', '/rice-monitor/data.mjs', '/rice-monitor/style.css',
    '/agriculture-policy/view.mjs', '/agriculture-policy/data.mjs', '/agriculture-policy/states.mjs', '/agriculture-policy/style.css',
}

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/' or path.startswith('/policy/us'):
            body, mime = HTML.encode(), 'text/html'
        elif path == '/rice':
            body, mime = RICE_HTML.encode(), 'text/html'
        elif path == '/public/data/grain_balance_v1.json':
            body, mime = b'{"crops":{}}', 'application/json'
        elif path == '/api/us/overview':
            body, mime = json.dumps({'congress_overview': {'committees': [], 'stage_counts': {}}, 'executive_overview': {'agencies': []}, 'policy_areas': [], 'cfr_titles': []}).encode(), 'application/json'
        elif path in ASSETS:
            file = ROOT / path.lstrip('/')
            if not file.is_file():
                self.send_error(404); return
            body, mime = file.read_bytes(), 'text/css' if file.suffix == '.css' else 'text/javascript'
        else:
            self.send_error(404); return
        self.send_response(200); self.send_header('Content-Type', mime+'; charset=utf-8'); self.send_header('Cache-Control', 'no-store'); self.end_headers(); self.wfile.write(body)
if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--port', type=int, default=8790); args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print(f'http://127.0.0.1:{args.port}/policy/us/ustr', flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: server.server_close()
