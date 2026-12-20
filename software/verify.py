"""Read-only check for the LittlePaw 完整版 A2.5 voice image. No USB access."""
from pathlib import Path
import hashlib

name = "LittlePaw-Full-A2.5-Voice-0x0.bin"
expected = "57902e8c61027dd967a5af8f6d9edb77b3da527c626b8dd5e1622db8a14187d4"
folder = Path(__file__).resolve().parent
image = (folder / name).read_bytes()
if hashlib.sha256(image).hexdigest() != expected:
    raise SystemExit("Wrong image or checksum")
if not image[0x10000 + 80:0x10000 + 112].startswith(b"littlepaw_full\x00"):
    raise SystemExit("Wrong board profile")
if image[0x9000:0x10000] != b"\xff" * 0x7000:
    raise SystemExit("Provisioning area is not blank")
if (folder / "SHA256SUMS.txt").read_text(encoding="ascii").strip() != expected + "  " + name:
    raise SystemExit("Wrong manifest")
print("OK", name, len(image), expected)
