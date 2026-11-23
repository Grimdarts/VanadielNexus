"""Explicit retained v1 snapshot and fictional public-resource fixtures for bundle tests."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LEGACY=ROOT/'docs/catalog/gear-guide-production-v1-2026-11-05.json'


def pre_closeout_candidate_bytes():
    """Reconstruct the publication-time candidate and verify it against its historical hash."""
    from hashlib import sha256

    folder = ROOT / 'docs/catalog'
    candidate = json.loads((folder / 'gear-guide-t7-candidate.json').read_bytes())
    closeout = json.loads((folder / 'gear-guide-t7-second-pass-closeout.json').read_bytes())
    for field, size in closeout['baseline_counts'].items():
        candidate[field] = candidate[field][:size]
    coverage = {(row['job'], row['priority']): row for row in closeout['baseline_coverage_rows']}
    candidate['coverage'] = [coverage.get((row['job'], row['priority']), row)
                             for row in candidate['coverage']]
    candidate['delivery_status'] = closeout['baseline_delivery_status']
    candidate['reviewed_on'] = closeout['baseline_reviewed_on']
    raw = (json.dumps(candidate, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    assert sha256(raw).hexdigest() == closeout['baseline_candidate_sha256']
    return raw


def public_resources(tmp_path):
    """Exercise the actual parser with detached, previously verified public metadata."""
    rows=json.loads((ROOT/'docs/catalog/gear-guide-t7-resource-evidence.json').read_text(encoding='utf-8'))['items']
    root=tmp_path/'fictional-windower';res=root/'res';res.mkdir(parents=True,exist_ok=True)
    def value(v):return json.dumps(v,ensure_ascii=False) if isinstance(v,str) else str(v)
    (res/'items.lua').write_text('return {\n'+''.join('    ['+str(r['id'])+'] = {'+','.join(k+'='+value(v) for k,v in r.items())+'},\n' for r in rows)+'}\n',encoding='utf-8')
    return root
