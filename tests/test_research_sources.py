"""The original F1/F2 Markdown files are kept byte for byte (research/sources)."""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "research" / "sources"


def _sums(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split(maxsplit=1)
            out[Path(name.strip()).name] = digest
    return out


def test_copies_match_their_recorded_hashes():
    recorded = _sums(SOURCES / "SOURCES.sha256")
    assert set(recorded) == {"PROVENIENCIA_NLP_V1.md", "RECONSTRUCAO_V1_MATRIZ.md"}
    for name, digest in recorded.items():
        assert hashlib.sha256((SOURCES / name).read_bytes()).hexdigest() == digest, name


def test_copies_are_the_files_the_protocol_cites():
    protocol = _sums(ROOT / "docs" / "protocolo" / "SHA256SUMS")
    for name, digest in _sums(SOURCES / "SOURCES.sha256").items():
        assert protocol[name] == digest, name
