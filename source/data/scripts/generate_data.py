"""Generates clean synthetic project data -> data/raw_projects.json"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from source import config
from source.data.generator import generate_all_projects, generate_historical_projects, CATEGORY_DISTRIBUTION

if __name__ == "__main__":
    os.makedirs(config.DATA_DIR, exist_ok=True)

    projects = generate_all_projects()
    historical = generate_historical_projects()

    with open(config.RAW_PROJECTS_PATH, "w") as f:
        json.dump(projects, f, indent=2)
    with open(config.HISTORICAL_PATH, "w") as f:
        json.dump(historical, f, indent=2)

    print(f"Generated {len(projects)} projects:")
    for cat, count in CATEGORY_DISTRIBUTION.items():
        print(f"  {cat}: {count}")
    print(f"\nSaved -> {config.RAW_PROJECTS_PATH}")
    print(f"Saved -> {config.HISTORICAL_PATH}")
    print(f"\nNext: python pipeline.py")
