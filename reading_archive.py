"""Helpers for keeping generated reading artifacts grouped by run."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).parent
DEFAULT_READINGS_DIR = ROOT / "data/records/readings"


def safe_label(value: object, fallback: str = "reading") -> str:
    text = str(value or "").strip()
    if not text:
        text = fallback
    text = re.sub(r"[\\/:\0]+", "-", text)
    text = re.sub(r"\s+", "-", text)
    text = re.sub(r"-+", "-", text).strip("-_. ")
    return text[:48] or fallback


def label_from_question(question: dict) -> str:
    if question.get("name"):
        return safe_label(question["name"])
    topic = question.get("topic") or "reading"
    brief = str(question.get("question") or "").strip()
    if brief:
        return safe_label(f"{topic}-{brief[:18]}")
    return safe_label(topic)


def prepare_run_dir(out_dir: Path | None, label: str, stamp: str | None = None) -> tuple[Path, str]:
    stamp = stamp or datetime.now().strftime("%Y%m%d_%H%M%S")
    base_dir = out_dir or DEFAULT_READINGS_DIR
    target_dir = base_dir / f"{stamp}_{safe_label(label)}"
    target_dir.mkdir(parents=True, exist_ok=False)
    return target_dir, stamp
