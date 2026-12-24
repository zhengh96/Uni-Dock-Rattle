set confirm off
set disable-randomization off
set pagination off
unset environment LD_LIBRARY_PATH
starti < request > response
python
assert gdb.selected_frame().name() == "_start"
base = int(gdb.parse_and_eval("$pc")) - 0x846e0

def reg(name):
    return int(gdb.parse_and_eval("$" + name))

def read(address):
    data = gdb.selected_inferior().read_memory(address, 8)
    return int.from_bytes(data, "little")

def lane(i, j=0):
    return reg("xmm%d.v2_int64[%d]" % (i, j)) % 2**64

def frame():
    sp = reg("rsp")
    return (gdb.selected_thread().global_num, sp, read(read(sp+0x238))-base, reg("rsi"))

class Cartesian(gdb.Breakpoint):
    def stop(self):
        return frame()[2] in (0x50007, 0x501b3)

def emit(pc, words):
    assert reg("pc") == base + pc and frame() == origin
    print("reach %x %x " % (pc, origin[2]) + " ".join("%016x" % x for x in words))

cart = Cartesian("*%#x" % (base + 0x526f0))
end
continue
python
cart.delete()
origin = frame()
assert origin[2] in (0x50007, 0x501b3)
sp = origin[1]
d = [read(sp+i) for i in (0x180, 0x1a0, 0x1c0)]
h = [read(reg("rdx")+24*origin[3]+i) for i in (0, 8, 16)]
a = [read(sp+0x200), lane(15), lane(14)]
emit(0x526f0, d + h + a + [lane(i) for i in (5,4,9,10,11,6,7,8,0)] + [read(sp+0xc0)])
for pc in (0x52728, 0x527b5):
    gdb.Breakpoint("*%#x" % (base+pc), temporary=True)
end
continue
python
emit(0x52728, [lane(1), lane(1,1), lane(4)])
end
continue
python
emit(0x527b5, [lane(i) for i in (3,5,2,10,9,8,6,7,0)])
end
continue
python
assert int(gdb.parse_and_eval("$_exitcode")) == 0
end
