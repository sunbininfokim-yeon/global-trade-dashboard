"""Refresh reviewed public inputs, rebuild and verify a draft, without publishing."""
import argparse
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from build import PORT_CARGO
from fetch_gem import CACHE, DATA, HERE, check_updates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--offline", action="store_true", help="only use previously verified cache files")
    parser.add_argument("--write-draft", action="store_true", help="replace changed draft JSON after validation")
    args = parser.parse_args()
    cache = args.cache.resolve()
    if cache == HERE.parents[1] or HERE.parents[1] in cache.parents:
        parser.error("Use a cache outside New for anti")
    if not args.offline:
        cache.mkdir(parents=True, exist_ok=True)
        check_updates(public_cache=cache)
    # Validation rebuilds independently from the same locked inputs. A failed
    # download, schema, hash or linkage check cannot overwrite the current draft.
    with TemporaryDirectory() as temp:
        for script, flag in [("build.py", "--output"), ("validate.py", "--data")]:
            subprocess.run([sys.executable, "-B", str(HERE / script), "--cache", str(cache),
                            "--draft", flag, temp], check=True)
        generated = {p.relative_to(temp) for p in Path(temp).rglob("*.json")}
        obsolete = {p.relative_to(DATA) for p in DATA.rglob("*.json")} - generated - {Path(PORT_CARGO)}
        # updates/ is checked by hand and never built. updates.py validates it.
        obsolete = {p for p in obsolete if p.parts[0] != "updates"}
        if obsolete:
            raise SystemExit(f"Review obsolete JSON before replacing the draft: {sorted(obsolete)}")
        changed = 0
        for name in sorted(generated):
            new = (Path(temp) / name).read_bytes()
            dest = DATA / name
            if dest.exists() and dest.read_bytes() == new:
                continue
            changed += 1
            print("changed", name)
            if args.write_draft:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(new)
        print(changed, "draft files changed" if args.write_draft else "differences (dry run)")


if __name__ == "__main__":
    main()
