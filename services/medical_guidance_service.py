"""
Structured WHO & Indian NBTC / MoHFW Blood Donation Guidance Loader.
Maintains medical eligibility criteria, donation intervals, and safety notices in
an updateable external JSON file (`data/medical_guidance.json`).
"""

import json
from pathlib import Path
from typing import Any, Dict

from config import BASE_DIR

GUIDANCE_PATH = BASE_DIR / "data" / "medical_guidance.json"


def load_medical_guidance(path: Path = GUIDANCE_PATH) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)
