import sys
from ldraw import Parts, inspect_model, parse_model
lib, shadow = sys.argv[1], sys.argv[2]
parts = Parts(lib + "/parts.lst")
parts.add_connection_shadow(shadow)
src = """0 spike
0 Name: spike.ldr
1 0 0 0 0 1 0 0 0 1 0 0 0 1 32524.dat
1 4 0 0 200 1 0 0 0 1 0 0 0 1 3673.dat
"""
model = parse_model(src) if not isinstance(parse_model(src), tuple) else parse_model(src)[0]
ins = inspect_model(model, parts)
print("complete:", ins.complete, "occ:", ins.occurrence_count, "skipped:", len(ins.skipped_geometry))
for d in ins.diagnostics[:5]: print(" diag:", d.code, d.message)
print("contacts before:", len(ins.connection_contacts()))
cands = ins.snap_candidates(1, fixed=0, limit=3)
for c in cands:
    print("cand:", c.moving.kind.value, "->", c.fixed.kind.value, "residual:", c.residual)
    t = c.transform
    print("   moved pin to:", t.position if hasattr(t,"position") else t)
gaps = ins.contact_gaps()
print("gaps:", len(gaps), [(g.gap.distance) for g in gaps[:3]])
