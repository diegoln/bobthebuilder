import sys
from ldraw import Parts, inspect_model, parse_model
lib, shadow = sys.argv[1], sys.argv[2]
parts = Parts(lib + "/parts.lst")
parts.add_connection_shadow(shadow)
for code in ("32524", "3673", "4519"):
    feats = parts.connections(code)
    print(code, len(feats), [(f.kind.value, f.role.value, str(f.position)) for f in feats][:6])
    rep = parts.connection_metadata(code)
    print("   coverage:", getattr(rep, "coverage", None))
