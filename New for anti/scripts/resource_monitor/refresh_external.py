"""Rebuild independent EIA and ANP feeds in staging. No publication or raw data in Git."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from fetch_gem import CACHE, DATA, HERE


def refresh(folder=None, write=False, cache=CACHE):
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        jobs = [("energy_production/build_csv.py","energy_production/national_v1.json"),
                ("wells/build_anp.py","wells/BRA")]
        for script, rel in jobs:
            command = [sys.executable, "-B", str(HERE.parent/script), "--out", str(stage/rel)]
            if folder:
                command += ["--offline", str(folder)]
            if script.startswith("wells/"):
                command += ["--cache", str(cache)]
            elif (DATA.parent/rel).exists():
                # The EIA builder rejects silent loss of historical periods.
                (stage/rel).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(DATA.parent/rel, stage/rel)
            subprocess.run(command,check=True)
        index = Path("wells/BRA/index.json")
        if (DATA.parent/index).exists():
            old = json.loads((DATA.parent/index).read_bytes())
            new = json.loads((stage/index).read_bytes())
            if old["shards"].keys() != new["shards"].keys():
                raise ValueError("Review shard layout")
            for name, src in new["inputs"].items():
                prev = old["inputs"][name]
                key = "content_sha256" if name == "wells.zip" else "sha256"
                if prev[key] == src[key] and prev["url"] == src["url"]:
                    new["inputs"][name] = prev
            (stage/index).write_text(json.dumps(new, ensure_ascii=False, separators=(",",":"))+"\n")
        changed = []
        for path in sorted(stage.rglob("*.json")):
            target = DATA.parent/path.relative_to(stage)
            if not target.exists() or path.read_bytes() != target.read_bytes():
                changed.append((path,target))
        for path, target in changed:
            print("changed", target.relative_to(DATA.parent))
            if write:
                target.parent.mkdir(parents=True, exist_ok=True)
                temp = target.with_suffix(".json.tmp")
                shutil.copyfile(path, temp)
                temp.replace(target)
        print(len(changed), "draft files changed" if write else "differences (dry run)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    refresh(args.offline, args.write_draft, args.cache)
