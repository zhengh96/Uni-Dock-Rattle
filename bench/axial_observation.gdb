set confirm off
set disable-randomization off
set pagination off
unset environment LD_LIBRARY_PATH
starti < request > response
python
import json
assert gdb.selected_frame().name() == "_start"

def reg(name):
    return int(gdb.parse_and_eval("$" + name)) % 2**64

def lane(i, j=0):
    return reg("xmm%d.v2_int64[%d]" % (i, j))

def pair(i):
    return [lane(i), lane(i, 1)]

def read(address):
    return int.from_bytes(gdb.selected_inferior().read_memory(address, 8), "little")

def vector(address, size):
    return [read(address + i*8) for i in range(size)]

base = reg("pc") - 0x83610
gdb.Breakpoint("*%#x" % (base + 0x4e21c), temporary=True)
end
continue
python
assert reg("pc") == base + 0x4e21c
thread, sp, count = gdb.selected_thread().global_num, reg("rsp"), reg("rsi")
assert count in (7, 8, 17)
rows = []
offsets = (0x50f40, 0x51079, 0x510ef, 0x510f8, 0x50c9c, 0x4e221)
points = [gdb.Breakpoint("*%#x" % (base + pc)) for pc in offsets]

def advance(pc, delta):
    gdb.execute("continue", to_string=True)
    assert gdb.selected_thread().global_num == thread
    assert reg("pc") == base + pc, (pc, reg("pc") - base)
    assert reg("rsp") + delta == sp, (delta, sp - reg("rsp"))

for _ in range(count):
    advance(0x50f40, 0x2a8)
    assert read(sp - 8) == base + 0x4e221 and read(reg("rsp")) == base + 0x50c9c
    target = reg("r11")
    row = dict(inputs=vector(reg("rdi"), 12))
    advance(0x51079, 0x380)
    row.update(squares=[lane(3), lane(1), lane(2)], threshold=lane(0))
    advance(0x510ef, 0x380)
    row.update(dots=pair(1), denominator=pair(14), length=lane(2))
    advance(0x510f8, 0x380)
    row.update(gains=pair(0), ratios=pair(1))
    advance(0x50c9c, 0x2a0)
    assert target == reg("rsp") + 0xd0 and read(target) == 1
    row["jac"] = vector(target + 16, 12)
    rows.append(row)

advance(0x4e221, 0)
for point in points:
    point.delete()
end
continue
python
assert int(gdb.parse_and_eval("$_exitcode")) == 0
with open("lanes.json", "x") as stream:
    json.dump(rows, stream)
end
