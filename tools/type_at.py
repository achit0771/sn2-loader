"""Resolve a TPI type index to a readable name, expanding one array level.

pdb_layout.py prints the type index of each member but not what it points at,
which is exactly what is needed when a member is a TArray and the question is
"array of what?". This walks the record at a given index and prints the name,
recursing into the element type of LF_ARRAY / LF_POINTER once.
"""
import struct
import sys

from pdb_layout import (Msf, iter_type_records, pdb_path,  # noqa: E402
                        LF_CLASS, LF_CLASS19, LF_STRUCTURE, LF_STRUCTURE19)

LF_ARRAY = 0x1503
LF_POINTER = 0x1002
LF_MODIFIER = 0x1001
LF_UNION = 0x1506

NAMES = {
    LF_CLASS: "LF_CLASS", LF_STRUCTURE: "LF_STRUCTURE", LF_UNION: "LF_UNION",
    LF_ARRAY: "LF_ARRAY", LF_POINTER: "LF_POINTER", LF_MODIFIER: "LF_MODIFIER",
    LF_CLASS19: "LF_CLASS19", LF_STRUCTURE19: "LF_STRUCTURE19",
}


def read_numeric(buf, pos):
    """Same encoding rules the TPI uses for its variable-length header numbers."""
    value = struct.unpack_from("<H", buf, pos)[0]
    if value < 0x8000:
        return value, pos + 2
    if value == 0x8000:
        return struct.unpack_from("<I", buf, pos + 2)[0], pos + 6
    return 0, pos + 2


def describe(tpi, index, depth=0):
    pad = "  " * depth
    for idx, kind, payload, _body, pos in iter_type_records(tpi):
        if idx != index:
            continue
        label = NAMES.get(kind, "kind 0x%X" % kind)
        if kind == LF_ARRAY:
            # LF_ARRAY: elem_type(idx), index_type(idx), size(numeric), name
            elem, _ = read_numeric(payload, 0)
            _size, after = read_numeric(payload, 8)
            name = payload[after:].split(b"\0")[0].decode("utf-8", "replace")
            print("%s%s elem=%d%s" % (pad, label, elem,
                                      (" name=%r" % name) if name else ""))
            describe(tpi, elem, depth + 1)
        elif kind == LF_POINTER:
            target, _ = read_numeric(payload, 0)
            print("%s%s -> %d" % (pad, label, target))
            describe(tpi, target, depth + 1)
        elif kind in (LF_CLASS, LF_STRUCTURE, LF_UNION, LF_CLASS19, LF_STRUCTURE19):
            size, after = read_numeric(payload, 16)
            name = payload[after:].split(b"\0")[0].decode("utf-8", "replace")
            print("%s%s %r size=%s" % (pad, label, name, size))
        elif kind == LF_MODIFIER:
            target, _ = read_numeric(payload, 0)
            print("%s%s -> %d" % (pad, label, target))
            describe(tpi, target, depth + 1)
        else:
            print("%s%s (unexpanded, %d bytes)" % (pad, label, len(payload)))
        return
    print("%s<index %d not found>" % (pad, index))


def main():
    if len(sys.argv) < 2:
        print("usage: type_at.py INDEX [INDEX...]")
        return 2
    msf = Msf(pdb_path())
    tpi = msf.read_stream(2)
    for arg in sys.argv[1:]:
        describe(tpi, int(arg, 0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
