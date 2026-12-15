"""Canonicalize tokei JSON without recomputing statistics or deduplicating paths."""
import json
import sys

data = json.load(sys.stdin)
for language in data.values():
    # Total.children repeats the per-language file lists in scan order.
    for reports in [language['reports'], *language['children'].values()]:
        reports.sort(key=lambda report: report['name'])
json.dump(data, sys.stdout, sort_keys=True, separators=(',', ':'))
print()
