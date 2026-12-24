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

def read(address):
    return int.from_bytes(gdb.selected_inferior().read_memory(address, 8), "little")

def lane(index):
    return reg("xmm%d.v2_int64[0]" % index)

base = reg("pc") - 0x84930

def stop(pc):
    gdb.Breakpoint("*%#x" % (base + pc), temporary=True)

def at(pc, delta):
    assert reg("pc") == base + pc
    assert gdb.selected_thread().global_num == thread and reg("rsp") + delta == sp

stop(0x51c6c)
end
continue
python
thread, sp = gdb.selected_thread().global_num, reg("rsp")
at(0x51c6c, 0)
n, count, xyz = reg("rcx"), reg("rsi"), reg("rdx")
assert n > 0 and count > 0 and reg("r9") == n
stop(0x54479)
end
continue
python
at(0x54479, 0x2a0)
assert reg("rbx") == xyz and reg("rdi") == n
caller = read(sp - 8) - base
assert caller == 0x51c71
indices = [reg(r) for r in ("r12", "r13", "rcx", "rdx")]
assert max(indices) < n
indexed = [read(xyz + i*24 + j*8) for i in indices for j in range(3)]
stop(0x54820)
end
continue
python
at(0x54820, 0x2a8)
inner = read(reg("rsp")) - base
assert inner == 0x5457c
inputs = [read(reg("rdi") + j*8) for j in range(12)]
assert inputs == indexed
stop(0x54949)
end
continue
python
at(0x54949, 0x400)
local = reg("rsp")
out = [lane(i) for i in (10, 11, 12, 1, 2, 3, 7, 9)] + [read(local+0x70), read(local+0x60)]
out += [lane(i) for i in (8, 13, 14, 15)] + [read(local+0x80)] + [lane(i) for i in (4, 5, 6)]
cutoff = lane(0)
stop(0x5495b)
stop(0x5496a)
end
continue
python
pc = reg("pc") - base
assert pc in (0x5495b, 0x5496a)
at(pc, 0x400)
for point in gdb.breakpoints():
    point.delete()
with open("frame.json", "x") as stream:
    json.dump(dict(size=n, count=count, indices=indices, indexed=indexed, inputs=inputs,
                   outputs=out, threshold=cutoff, skip=pc == 0x5495b,
                   callers=[caller, inner]), stream)
end
continue
python
assert int(gdb.parse_and_eval("$_exitcode")) == 0
end
