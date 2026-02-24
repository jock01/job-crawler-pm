from __future__ import annotations

from pathlib import Path

import pandas as pd

from .models import JobRecord, NormalizedJobRow


def export_normalized_csv(rows: list[NormalizedJobRow], output_path: str) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [row.to_template_row() for row in rows]
    df = pd.DataFrame(data)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def export_raw_csv(records: list[JobRecord], output_path: str) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame([record.model_dump() for record in records])
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path

