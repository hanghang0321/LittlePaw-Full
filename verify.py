"""Verify an unmodified LittlePaw hardware download. Python 3.10+, offline, read only.
SPDX-License-Identifier: CERN-OHL-P-2.0
"""
from collections import Counter
from csv import DictReader
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE / "hardware"
PANEL = ROOT / "上传嘉立创"
N_PARTS = 75
N_FILES = 524
LAYERS = {"Top": 110, "Bottom": 121}
GERBER = "LittlePaw-A2.5-SMT80-Gerber.zip"
MANIFEST = "aa85edb7521fe65ecd2f89241ec261d2683a37c3f9f6e67764b0ff2a5c7b7c33"


def require(condition, label):
    if not condition:
        raise SystemExit("FAIL  " + str(label))


def digest(p):
    h = sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check_hardware():
    manifest = ROOT / "SHA256SUMS.txt"
    require(manifest.is_file() and digest(manifest) == MANIFEST, "hardware/SHA256SUMS.txt")
    seen = set()
    for record in manifest.read_text(encoding="utf-8-sig").splitlines():
        expected, name = record.split("  ", 1)
        p = ROOT / name
        require(p.is_file() and ROOT in p.resolve().parents and name not in seen, name)
        seen.add(name)
        require(digest(p) == expected, name)
    require(len(seen) == N_FILES, "hardware file count")
    print("SHA256 OK", len(seen), "original hardware files")
    extra = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file()}
    extra -= seen | {"SHA256SUMS.txt"}
    if extra:
        print("Note:", len(extra), "additional files outside the original manifest")


def rows(filename):
    with (PANEL / filename).open("r", encoding="utf-8-sig", newline="") as fh:
        return list(DictReader(fh))


def check_production():
    bom = rows("BOM.csv")
    cpl = rows("CPL.csv")
    require(len(bom) == len({r["LCSC Part #"] for r in bom}) == N_PARTS, "BOM")
    refs = [ref.strip() for r in bom for ref in r["Designator"].split(",")]
    require(len(refs) == len(set(refs)), "duplicate BOM designator")
    require(Counter(refs) == Counter(r["Designator"] for r in cpl), "BOM/CPL designators")
    require(Counter(r["Layer"] for r in cpl) == LAYERS, "CPL counts")
    with ZipFile(PANEL / GERBER) as archive:
        require(archive.testzip() is None, "Gerber archive")
        expected = ".gtl .g1 .g2 .gbl .gts .gbs .gto .gbo .gtp .gbp .gm1 .drl .drl"
        require(sorted(Path(name).suffix for name in archive.namelist()) == sorted(expected.split()), "Gerber layers")
    print("Gerber OK", "BOM", len(bom), "CPL", len(cpl), LAYERS)
    print("File checks only. PCB fabrication, assembly and hardware tests are still required.")


if __name__ == "__main__":
    check_hardware()
    check_production()

