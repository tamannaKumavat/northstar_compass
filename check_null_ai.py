import json

with open('data/scored_projects.json') as f:
    results = json.load(f)

for r in results:
    p, a = r['project'], r['assessment']
    if a.get('ai_score') is None:
        narrative = p.get('pm_status_narrative', '') or ''
        print(f"{p['id']} - {p['name']}")
        print(f"  scoring_method: {a.get('scoring_method')}")
        print(f"  llm_reasons:    {a.get('llm_reasons')}")
        print(f"  narrative len:  {len(narrative)} chars")
        print(f"  narrative:      {narrative!r}")
        print()
