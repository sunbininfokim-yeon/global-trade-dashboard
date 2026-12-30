"""Check the resource monitor draft, linked GEM shards and display together."""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    subprocess.run([sys.executable, "-B", "validate.py", "--draft"],
                   cwd=HERE.parent / "resource_monitor", check=True)
    subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
                   cwd=HERE, check=True)
    subprocess.run(["node", "--test", "tests/display.test.cjs"], cwd=HERE, check=True)


if __name__ == "__main__":
    main()
