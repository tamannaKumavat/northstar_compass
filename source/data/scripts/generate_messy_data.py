"""Generates messy synthetic data -> data/raw_projects.json (tests the cleaning pipeline)"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from source import config
from source.data.generator import generate_all_projects, generate_historical_projects
from source.data.messy_generator import generate_messy_projects

if __name__ == "__main__":
    os.makedirs(config.DATA_DIR, exist_ok=True)

    clean = generate_all_projects()
    historical = generate_historical_projects()
    messy = generate_messy_projects(clean)

    with open(config.RAW_PROJECTS_PATH, "w") as f:
        json.dump(messy, f, indent=2)
    with open(config.HISTORICAL_PATH, "w") as f:
        json.dump(historical, f, indent=2)

    total_issues = sum(len(p.get("_raw_issues", [])) for p in messy)
    duplicates = sum(1 for p in messy if "duplicate" in p.get("_raw_issues", []))

    print(f"Generated {len(clean)} source projects -> {len(messy)} raw records")
    print(f"  Duplicates injected:   {duplicates}")
    print(f"  Total issues injected: {total_issues}")
    print(f"\nSaved -> {config.RAW_PROJECTS_PATH}")
    print(f"Saved -> {config.HISTORICAL_PATH}")
    print(f"\nNext: python pipeline.py")
