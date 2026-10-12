"""Patch v5-unsigned AAB manifest: minSdkVersion 23->24 (Play automatic
protection floor) and versionCode 5->6. Reuses patch_manifest primitives."""
import sys
sys.path.insert(0, "/app/tmp/aab_v5")
from patch_manifest import parse_fields, serialize_fields, get_str, attr_matches

STATS = {"minsdk": 0, "vc": 0}


def patch_int_attr(attr_bytes, old_s, new_s, old_i, new_i):
    fields = parse_fields(attr_bytes, 0, len(attr_bytes))
    changed = False
    for fld in fields:
        f, wt, p = fld
        if f == 3 and wt == 2 and p == old_s:
            fld[2] = new_s; changed = True
        elif f == 6 and wt == 2:
            item = parse_fields(p, 0, len(p))
            for it in item:
                if it[0] == 7 and it[1] == 2:
                    prim = parse_fields(it[2], 0, len(it[2]))
                    for pr in prim:
                        if pr[0] == 6 and pr[1] == 0 and pr[2] == old_i:
                            pr[2] = new_i; changed = True
                    it[2] = serialize_fields(prim)
            fld[2] = serialize_fields(item)
    return serialize_fields(fields), changed


def rewrite(elem_bytes):
    fields = parse_fields(elem_bytes, 0, len(elem_bytes))
    name = get_str(fields, 3)
    out = []
    for f, wt, p in fields:
        if f == 5 and wt == 2:
            node = parse_fields(p, 0, len(p))
            for nf in node:
                if nf[0] == 1 and nf[1] == 2:
                    nf[2] = rewrite(nf[2])
            out.append([f, wt, serialize_fields(node)])
        elif f == 4 and wt == 2 and name == b"uses-sdk" and attr_matches(p, b"minSdkVersion"):
            patched, ok = patch_int_attr(p, b"23", b"24", 23, 24)
            if ok: STATS["minsdk"] += 1
            out.append([f, wt, patched])
        elif f == 4 and wt == 2 and name == b"manifest" and attr_matches(p, b"versionCode"):
            patched, ok = patch_int_attr(p, b"5", b"6", 5, 6)
            if ok: STATS["vc"] += 1
            out.append([f, wt, patched])
        else:
            out.append([f, wt, p])
    return serialize_fields(out)


def main(src, dst):
    buf = open(src, "rb").read()
    root = parse_fields(buf, 0, len(buf))
    for rf in root:
        if rf[0] == 1 and rf[1] == 2:
            rf[2] = rewrite(rf[2])
    open(dst, "wb").write(serialize_fields(root))
    print(f"minSdk patched: {STATS['minsdk']}, versionCode patched: {STATS['vc']}")
    assert STATS["minsdk"] == 1 and STATS["vc"] == 1


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
