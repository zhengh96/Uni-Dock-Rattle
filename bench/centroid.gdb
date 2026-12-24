set confirm off
set disable-randomization off
set pagination off
unset environment LD_LIBRARY_PATH
starti < request > response
python
import json
assert gdb.selected_frame().name() == "_start"
base = int(gdb.parse_and_eval("$pc")) - 0x84880

def reg(name):
    return int(gdb.parse_and_eval("$" + name)) % 2**64

def read(address):
    data = gdb.selected_inferior().read_memory(address, 8)
    return int.from_bytes(data, "little")

def lane(i, j=0):
    return reg("xmm%d.v2_int64[%d]" % (i, j))

def frame():
    return gdb.selected_thread().global_num, reg("rsp"), reg("r13")

def emit(pc, words):
    assert reg("pc") == base + pc and frame() == origin
    print("reach %x " % pc + " ".join("%016x" % x for x in words))

for pc in (0x50acc, 0x50ad4, 0x50b0e, 0x50b54, 0x50b9d, 0x50be6):
    gdb.Breakpoint("*%#x" % (base+pc), temporary=True)
end
continue
python
origin = frame()
_, sp, search = origin
lig = read(sp+0x668)
n = read(lig+0x10)
sizes = [n, read(sp+0x670), read(sp+0x658)]
assert n > 0 and sizes == [n]*3
sites, xyz, gradients = read(lig), reg("r12"), read(sp+0x680)

def triple(buf, i):
    return [read(buf + 24*i + 8*j) for j in range(3)]

before = [[read(sites+72*i)] + triple(xyz, i) + triple(gradients, i) for i in range(n)]
faces = [read(search+0x78+8*n) for n in range(6)]
emit(0x50acc, [reg("rdx"), lane(3), lane(4), lane(1), lane(0), lane(8)] + faces + [read(sp+0x3a0)])
end
continue
python
emit(0x50ad4, [lane(4), lane(3)])
end
continue
python
emit(0x50b0e, [lane(5)])
end
continue
python
emit(0x50b54, [lane(5)])
end
continue
python
emit(0x50b9d, [lane(k) for k in (0,3,10,9,7)])
end
continue
python
emit(0x50be6, [read(sp+0x3a0), lane(3), lane(3,1), lane(6)])
assert (reg("r11"), reg("rsi"), reg("rbp"), reg("r8")) == (sites, gradients, n, n)
gdb.Breakpoint("*%#x" % (base+0x4f8b9), temporary=True)
end
continue
python
assert frame() == origin and reg("pc") == base+0x4f8b9
after = [triple(gradients, i) for i in range(n)]
with open("sites.json", "x") as out:
    json.dump(dict(sizes=sizes, before=before, after=after), out)
end
continue
python
assert int(gdb.parse_and_eval("$_exitcode")) == 0
end
