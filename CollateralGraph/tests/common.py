from pathlib import Path
from collateralgraph.codec import read_book

ROOT = Path(__file__).resolve().parents[1]


def fixture(name):
    return read_book(ROOT / "fixtures" / (name + ".json"))
