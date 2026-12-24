"""Point the Power BI model's DataFolder parameter at this checkout.

Power BI's file connector requires an absolute path, so a cloned project
cannot ship with one fixed path. Run this script after cloning:

    python sql-reporting/bi/set_data_folder.py

or simply run `python sql-reporting/export_bi_data.py`, which calls it.
"""

from __future__ import annotations

import re
from pathlib import Path

BI_DIR = Path(__file__).resolve().parent
EXPRESSION_FILE = (
    BI_DIR
    / "crm-sales-dashboard"
    / "CRM Sales Dashboard.SemanticModel"
    / "definition"
    / "expressions.tmdl"
)
DATA_DIR = BI_DIR / "data"


def set_data_folder() -> str:
    """Set the TMDL DataFolder text parameter to this checkout's data folder."""
    data_folder = DATA_DIR.resolve().as_posix() + "/"
    text = EXPRESSION_FILE.read_text(encoding="utf-8")
    updated, count = re.subn(
        r'(?m)^expression DataFolder = "[^"]*"',
        f'expression DataFolder = "{data_folder}"',
        text,
        count=1,
    )
    if count != 1:
        raise RuntimeError(f"Could not find DataFolder expression in {EXPRESSION_FILE}")
    EXPRESSION_FILE.write_text(updated, encoding="utf-8")
    return data_folder


if __name__ == "__main__":
    folder = set_data_folder()
    print(f"Power BI DataFolder -> {folder}")
    print("Open the .pbip in Power BI Desktop and click Refresh if the report is blank.")
