"""Rebuild independent national and well feeds in staging. No publication or raw data in Git."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from fetch_gem import CACHE, DATA, HERE


def refresh(folder=None, write=False, cache=CACHE, monthly_only=False):
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        jobs = [("energy_production/build_csv.py","energy_production/national_v1.json"),
                ("wells/build_anp.py","wells/BRA"), ("wells/expand.py",".")]
        if monthly_only:
            jobs = jobs[1:]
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
        for index in (Path("wells/BRA/index.json"), Path("wells/coverage_v1.json")):
            if not (DATA.parent/index).exists():
                continue
            old = json.loads((DATA.parent/index).read_bytes())
            new = json.loads((stage/index).read_bytes())
            if old.get("shards",{}).keys() != new.get("shards",{}).keys():
                raise ValueError("Review shard layout")
            for name, src in new["inputs"].items():
                if name not in old["inputs"]:
                    continue
                prev = old["inputs"][name]
                key = "content_sha256" if name == "wells.zip" else "sha256"
                if "links" in src:
                    key = "links"
                if prev[key] == src[key] and prev["url"] == src["url"]:
                    new["inputs"][name] = prev
            (stage/index).write_text(json.dumps(new, ensure_ascii=False, separators=(",",":"))+"\n")
        for rel in ("wells/SGC","wells/THA"):
            if {p.relative_to(DATA.parent) for p in (DATA.parent/rel).rglob("*.json")} - {
                    p.relative_to(stage) for p in (stage/rel).rglob("*.json")}:
                raise ValueError("Review obsolete shards: "+rel)
        # A complete download can still be an incomplete upstream revision.
        # Do not silently prune previously released observations or points.
        for rel in ("wells/BRA/index.json","wells/SGC/index.json","wells/THA/index.json"):
            if not (DATA.parent/rel).exists():
                continue
            prior = json.loads((DATA.parent/rel).read_bytes())
            candidate = json.loads((stage/rel).read_bytes())
            if sum(candidate["shards"].values()) < sum(prior["shards"].values()):
                raise ValueError("Review inventory decrease: "+rel)
            for key in ("matched_months", "volume_months"):
                if candidate.get("counts",{}).get(key,0) < prior.get("counts",{}).get(key,0):
                    raise ValueError("Review fewer observations: "+key)
        monthly = Path("energy_production/monthly_v1.json")
        if (DATA.parent/monthly).exists():
            old = json.loads((DATA.parent/monthly).read_bytes())["countries"]
            new = json.loads((stage/monthly).read_bytes())["countries"]
            for iso, series in old.items():
                if not series.keys() <= new[iso].keys():
                    raise ValueError("Missing EIA months for "+iso)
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
    parser.add_argument("--monthly-only", action="store_true", help="Skip the annual EIA inputs")
    args = parser.parse_args()
    refresh(args.offline, args.write_draft, args.cache, args.monthly_only)
