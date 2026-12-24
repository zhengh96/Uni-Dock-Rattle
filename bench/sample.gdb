# Only for the SHA-256 in bench.sample_trace. Refuse a different executable.
set confirm off
set disable-randomization off
set pagination off
unset environment LD_LIBRARY_PATH
python
import hashlib, json
with open(gdb.current_progspace().filename, "rb") as program:
    assert hashlib.sha256(program.read()).hexdigest() == "3c0d47b9ce4c711337565d471fa8106e28c0c220d480f79793b94223c9f49e6f"
end
starti < request > response
python
assert gdb.selected_frame().name() == "_start"
base = int(gdb.parse_and_eval("$pc")) - 0x84930
scans = []
counts = dict(entries=0, returns=0, comparisons=0)
active = None
complete = False

def reg(name):
    return int(gdb.parse_and_eval("$" + name))

def read(address):
    data = gdb.selected_inferior().read_memory(address, 8)
    return int.from_bytes(data, "little")

def vector(address, n):
    return [read(address + 8*i) for i in range(n)]

def lane(i, j=0):
    return reg("xmm%d.v2_int64[%d]" % (i, j)) % 2**64

class Scan(gdb.Breakpoint):
    def stop(self):
        global active, complete
        sp = reg("rsp")
        caller = read(read(sp+0x238)) - base
        if caller not in (0x50004, 0x50222):
            return False
        key = (gdb.selected_thread().global_num, sp, caller, reg("r11"))
        pc = reg("pc") - base
        if pc == 0x527bc:
            assert active is None and reg("rdi") == 0
            indices = vector(reg("r9"), reg("r10"))
            assert indices and max(indices) < reg("rcx")
            roster = [[k, *vector(reg("rdx")+24*k, 3)] for k in indices]
            donor = [read(sp+i) for i in (0x180, 0x1a0, 0x1c0)]
            acceptor = [read(sp+0x200), lane(15), lane(14)]
            counts["entries"] += 1
            scans.append([counts["entries"], dict(caller="%x" % caller, donor=donor, acceptor=acceptor,
                              roster=roster, steps=[])])
            active = key
        elif pc in (0x52968, 0x52a6b):
            assert active == key
            packet = [lane(1), lane(3)] + [lane(i, j) for i in (5, 4, 2, 0) for j in (0, 1)]
            counts["comparisons"] += 1
            scans[-1][1]["steps"].append([reg("rdi"), reg("rsi"), "%x" % pc, read(sp+0x1e0), *packet])
        else:
            assert pc == 0x52aef and active == key
            result = vector(reg("r11"), 12)
            if result[10] == 0:
                result[11] = None
            counts["returns"] += 1
            scans[-1][1]["result"] = result
            active = None
            complete = any(step[2] == "52968" for step in scans[-1][1]["steps"])
            return complete or len(scans) >= 4096
        return False

capture_row = "Rows" in globals()
if capture_row:
    Rows.start()
points = [Scan("*%#x" % (base + offset)) for offset in (0x527bc, 0x52968, 0x52a6b, 0x52aef)]
end
continue
python
assert complete and active is None
if capture_row:
    Rows.select(read(reg("rsp")+0x238)+8)
for point in points:
    point.delete()

def advance(*addresses):
    points = [gdb.Breakpoint("*%#x" % (base + pc)) for pc in addresses]
    gdb.execute("continue")
    for point in points:
        point.delete()
    pc = reg("pc") - base
    assert pc in addresses and gdb.selected_thread().global_num == thread
    assert reg("rsp") == parent
    return "%x" % pc

route = None
if scans[-1][1]["caller"] == "50222":
    thread = gdb.selected_thread().global_num
    parent = read(reg("rsp") + 0x238) + 8
    advance(0x50231)
    old = [read(parent + i) for i in (0x3c0, 0x440, 0x460, 0x480, 0x650)]
    returned = vector(parent + 0x60, 10)
    assert lane(3) == returned[0]
    branch = advance(0x50240, 0x502f9)
    advance(0x500f7)
    selected = [read(parent + 0x580), lane(5), lane(2), lane(1), read(parent + 0x650)]
    route = dict(incumbent=old, returned=returned, branch=branch, selected=selected)
if capture_row:
    Rows.finish()
end
continue
python
assert int(gdb.parse_and_eval("$_exitcode")) == 0
with open("trace.json", "x") as stream:
    json.dump(dict(scans=scans, **counts), stream, allow_nan=False)
if route is not None:
    with open("role.json", "x") as stream:
        json.dump(route, stream, allow_nan=False)
end
