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

def lane(i):
    return reg("xmm%d.v2_int64[0]" % i)

def read(address, size=8):
    return int.from_bytes(gdb.selected_inferior().read_memory(address, size), "little")

def vector(address, count):
    return [read(address + i*8) for i in range(count)]

base = reg("pc") - 0x84930
gdb.Breakpoint("*%#x" % (base + 0x51c6c), temporary=True)
end
continue
python
thread, sp = gdb.selected_thread().global_num, reg("rsp")
assert reg("pc") == base + 0x51c6c
n, count, xyz, grad = reg("rcx"), reg("rsi"), reg("rdx"), reg("r8")
roster = reg("rdi")
assert n > 0 and count > 0 and reg("r9") == n and grad
trace = dict(n=n, initial=vector(grad, 3*n), xyz=vector(xyz, 3*n),
             weight=lane(0), before=read(sp+0x240), rows=[])
stores = (0x5433a, 0x5437e, 0x543ca, 0x54417)
offsets = (0x54479, 0x54820, 0x54949, 0x5495b, 0x5496a, 0x542a5,
           0x542ef, *stores, 0x545ac, 0x51c71, 0x51c87, 0x51c8b)
points = [gdb.Breakpoint("*%#x" % (base + pc)) for pc in offsets]

def advance(delta, *want):
    gdb.execute("continue", to_string=True)
    pc = reg("pc") - base
    assert pc in want, ("unexpected pc", pc, want)
    assert gdb.selected_thread().global_num == thread and reg("rsp") + delta == sp
    return pc

for i in range(count):
    advance(0x2a0, 0x54479)
    bp = reg("rsp")
    assert reg("rbx") == xyz and reg("rdi") == n and reg("rbp") == roster
    assert read(sp - 8) == base + 0x51c71 and reg("rsi") == i+1
    ids = [reg(r) for r in ("r12", "r13", "rcx", "rdx")]
    assert max(ids) < n and ids == vector(roster+i*56, 4)
    row = dict(ordinal=i, ids=ids, kind=read(bp+48, 1),
               tolerance=read(bp+32), share=read(bp+40), writes=[])
    trace["rows"].append(row)
    advance(0x2a8, 0x54820)
    assert read(reg("rsp")) == base + 0x5457c
    row["inputs"] = vector(reg("rdi"), 12)
    advance(0x400, 0x54949)
    local = reg("rsp")
    out = [lane(j) for j in (10, 11, 12, 1, 2, 3, 7, 9)] + [read(local+0x70), read(local+0x60)]
    out += [lane(j) for j in (8, 13, 14, 15)] + [read(local+0x80)] + [lane(j) for j in (4, 5, 6)]
    row.update(outputs=out, threshold=lane(0))
    row["skip"] = advance(0x400, 0x5495b, 0x5496a) == 0x5495b
    if row["skip"]:
        continue
    advance(0x2a0, 0x542a5)
    assert reg("r8") == grad
    row.update(energy=lane(11), rate=lane(1), prior=lane(0))
    advance(0x2a0, 0x542ef)
    row.update(subtotal=read(bp+0x190), factor=lane(1))
    row["jac"] = [v for j, xy in enumerate((0x150, 0x180, 0x170, 0x160))
                  for v in (*vector(bp+xy, 2), read(bp+0xf0+j*24))]
    for j, pc in enumerate(stores):
        advance(0x2a0, pc)
        index = reg("rax")
        assert reg("r8") == grad and index == 3*ids[j]
        row["writes"].append([j, index, *vector(grad+8*index, 3)])
advance(0x2a0, 0x545ac)
advance(0, 0x51c71)
trace.update(total=lane(0), final=vector(grad, 3*n))
assert trace["xyz"] == vector(xyz, 3*n) and trace["weight"] == read(sp+0x1e0)
advance(0, 0x51c87)
assert trace["before"] == lane(0)
trace["weighted"] = lane(1)
advance(0, 0x51c8b)
trace["score"] = lane(0)
for point in points:
    point.delete()
end
continue
python
assert int(gdb.parse_and_eval("$_exitcode")) == 0
with open("roster.json", "x") as stream:
    json.dump(trace, stream)
end
