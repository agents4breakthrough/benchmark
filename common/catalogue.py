"""Problem catalogue loading (JSON export of the workbook's Optimization (EN) sheet)."""

import json
from pathlib import Path

_cache: dict = {}


def load_catalogue(path: str) -> dict:
    if path not in _cache:
        _cache[path] = json.loads(Path(path).read_text(encoding="utf-8"))
    return _cache[path]


def list_problems(catalogue_path: str) -> list[dict]:
    return load_catalogue(catalogue_path)["problems"]


def get_problem(catalogue_path: str, problem_id: str) -> dict | None:
    for p in list_problems(catalogue_path):
        if p["id"] == problem_id:
            return p
    return None


def verifiable_problem_ids(problems_dir: str) -> set[str]:
    """Problem ids that have a verifier on disk (problems/<id>/meta.json)."""
    root = Path(problems_dir)
    if not root.is_dir():
        return set()
    return {d.name for d in root.iterdir() if (d / "meta.json").is_file()}
