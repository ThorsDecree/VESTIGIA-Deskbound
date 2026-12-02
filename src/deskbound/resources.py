from pathlib import Path


def example_pack_path():
    return Path(__file__).resolve().parent / "data" / "example"


def scenery_art_path(name):
    return Path(__file__).resolve().parent / "data" / "scenery" / name
