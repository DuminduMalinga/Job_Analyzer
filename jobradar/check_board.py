"""Tests a company board name before you add it to config.toml.

    python -m jobradar.check_board greenhouse <name>
    python -m jobradar.check_board lever <name>
    python -m jobradar.check_board workable <name>
"""
import sys

from .sources import ats

if len(sys.argv) != 3 or sys.argv[1] not in ("greenhouse", "lever", "workable"):
    raise SystemExit(__doc__)
kind, name = sys.argv[1], sys.argv[2]
try:
    jobs = getattr(ats, kind)(name)
except Exception as e:  # noqa: BLE001
    raise SystemExit(f"Not found or not readable: {e}")
print(f"{kind}/{name}: {len(jobs)} open jobs")
for j in jobs[:10]:
    print(f"  - {j.title}  ({j.location})")
