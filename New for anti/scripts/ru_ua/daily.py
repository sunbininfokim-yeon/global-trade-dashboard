"""Refresh independent maps and publish the reviewed news to the local HTML."""
import argparse
from datetime import date
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'public/data'
BUNDLE = ROOT / 'js/elections/ru-ua'
HOME = Path.home() / 'Documents'
sys.path.insert(0, str(HOME / '.ru-ua-runtime/libs'))


def file(key):
    return DATA / f'ru_ua_{key}_v1.json'


def read(path):
    return json.loads(path.read_text())


def atomic(path, text):
    tmp = path.with_suffix(path.suffix+'.pending')
    tmp.write_text(text)
    tmp.replace(path)


def download(url, dest):
    subprocess.run(['curl','-L','--max-time','120','--retry','2','-fsS',url,'-o',str(dest)],check=True)


def compare_latest(folder):
    import compare
    year = date.today().year
    prior = read(file('compare'))
    root = 'zhukovyuri/VIINA/main/Data/'
    download('https://raw.githubusercontent.com/'+root+'gn_UA_tess.geojson',folder/'gn_UA_tess.geojson')
    for y in sorted({year,int(prior['day'][:4])},reverse=True):
        try:
            # front() has usually just fetched this file.
            same = folder/'fronts'/f'control_latest_{y}.zip'
            if same.exists():
                shutil.copyfile(same,folder/'ctrl.zip')
            else:
                download('https://media.githubusercontent.com/media/'+root+f'control_latest_{y}.zip',folder/'ctrl.zip')
            out = folder/'new.json'
            compare.build(folder,y,out)
            d = read(out)
            if not prior['day'] <= d['day'] <= date.today().isoformat() or d['places'] != 33141:
                raise ValueError('Check source date or extent')
            if not all(d['levels']) or set(d['stats'])!=set(prior['stats']):
                raise ValueError('Incomplete regions')
            for stats in d['stats'].values():
                low,major,high = stats['agreement']
                if not (0<=low<=major<=high<=100 and all(low<=s<=high for s in stats['shares']) and 85<stats['coverage']<101):
                    raise ValueError('Invalid spatial comparison')
            # The access date alone is not news; keep the file so nothing is committed or deployed.
            if any(d[k]!=prior.get(k) for k in d if k!='accessed'):
                atomic(file('compare'),out.read_text())
            return
        except Exception as err:
            if y==int(prior['day'][:4]):
                raise
            print('New year source unavailable',err)


def front(folder):
    import fronts
    # Past years no longer change; each is a 40 MB file, so only the current one is fetched.
    last = int(max(read(file('map'))['frames'])[:4])
    for y in sorted({date.today().year, last}, reverse=True):
        try:
            return fronts.update(folder/'fronts', y, last)
        except Exception as err:
            if y == last:
                raise
            print('New year source unavailable', err)


def publish():
    subprocess.run(['node','--test','js/elections/tests/ru-ua.test.mjs'],cwd=ROOT,check=True)
    data=','.join(file(k).read_text().replace('<','\\u003c') for k in ('study','map','news','compare'))
    page='''<!DOCTYPE html><html lang="ko"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>러-우 전쟁 · 피해 및 복구 추적</title><style>body{margin:0;background:#0a121e}'''+(BUNDLE/'style.css').read_text()+'''</style><body><main class="ru-study"></main><script type="module">'''+(BUNDLE/'index.js').read_text()+'''
mountStudy(document.querySelector('main'), ['''+data+''']);
</script></body></html>'''
    atomic(HOME/'ru-ua-reconstruction-20261227.html',page)
    print('News',read(file('news'))['asOf'],'전선',max(read(file('map'))['frames']),'VIINA',read(file('compare'))['day'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--export-only',action='store_true')
    parser.add_argument('--site',action='store_true',help='refresh the two maps for the site; no local HTML')
    args=parser.parse_args()
    failed=[]
    if not args.export_only:
        with TemporaryDirectory() as tmp:
            for task in (front,compare_latest):
                try:
                    task(Path(tmp))
                except Exception as e:
                    failed.append(f'{task.__name__}: {e}')
    if args.site:
        for line in failed:
            print('::warning::kept the last verified data —',line)
        sys.exit(len(failed)==2)
    publish()
    if failed:
        sys.exit('Last verified data retained for '+str(failed))
