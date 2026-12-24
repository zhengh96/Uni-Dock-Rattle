# Loaded before sample.gdb only for the pinned ROWLIVE01 observation.
python
def block(address, count):
    assert 0 <= count <= 1500000
    data = bytes(gdb.selected_inferior().read_memory(address, 8*count))
    return [int.from_bytes(data[i:i+8], "little") for i in range(0, len(data), 8)]

def triples(address, count):
    data = block(address, 3*count)
    return [data[i:i+3] for i in range(0, len(data), 3)]

def pair_site(address):
    flags = bytes(gdb.selected_inferior().read_memory(address+0x1a, 4))
    return [*block(address, 2), *flags]

def local_words(sp):
    return [read(sp+i) for i in (0x500, 0x520, 0x420)]

class Rows(gdb.Breakpoint):
    current = None
    marked = False
    committed = False

    @classmethod
    def select(cls, sp):
        assert cls.current is not None and not cls.marked
        assert cls.owner == (gdb.selected_thread().global_num, sp)
        cls.marked = True
        cls.current["target"] = len(cls.current["hits"])
        cls.selected_position = read(sp+0x6e0)-1

    def stop(self):
        pc = reg("pc") - base
        sp = reg("rsp")
        owner = (gdb.selected_thread().global_num, sp)
        if pc == 0x4fce0:
            assert Rows.current is None and reg("r13") == 0
            Rows.owner = owner
            Rows.pairs = []
            rec = read(sp+0x660)
            i, n = read(sp+0x698), read(sp+0x658)
            assert 0 <= i < n and reg("rbx") == 3*i
            Rows.field = read(sp+0x680)
            Rows.current = dict(i=i, ligand=triples(reg("r12"), n),
                receptor=triples(read(rec+0x18), read(rec+0x28)),
                heavy=block(read(rec+0x30), read(rec+0x40)),
                candidates=block(read(sp+0x6b8), read(sp+0x6a8)),
                initial=read(sp+0x3a0), wall=local_words(sp), before=triples(Rows.field, n),
                hits=[], additions=[], stores=[], events=[])
            return False
        row = Rows.current
        if row is None:
            assert pc in (0x50932, 0x50963) and not Rows.marked
            return False
        assert owner == Rows.owner and reg("rbx") == 3*row["i"]
        assert read(sp+0x680) == Rows.field
        position = read(sp+0x6e0)-1
        if pc == 0x4fe10:
            row["events"].append(["hit", reg("r13")-1, reg("rcx")])
            Rows.pairs.append(dict(position=reg("r13")-1, left=pair_site(reg("rbp")),
                right=pair_site(read(reg("rdi")) + 72*reg("rcx"))))
        elif pc == 0x50182:
            pair = Rows.pairs[-1]
            assert pair["position"] == position and "gaussian" not in pair
            pair.update(gap=read(sp+0x620), gaussian=block(sp+0x140, 8), weights=[
                read(sp+i) for i in (0x260, 0x280, 0x3e0, 0x320, 0x400, 0x360, 0x380)])
        elif pc == 0x5059c:
            pair = Rows.pairs[-1]
            assert pair["position"] == position and "gaussian" in pair and "raw" not in pair
            pair["raw"] = [lane(6), lane(8), lane(5)]
        elif pc == 0x505c3:
            assert len(Rows.pairs) == len(row["hits"])+1 and "raw" in Rows.pairs[-1]
            row["events"].append(["cap", position])
            if Rows.marked and len(row["hits"]) == row["target"]:
                assert position == Rows.selected_position
            flag = read(sp+0x650)
            assert flag in (0, 1)
            side = None
            if flag:
                side = [read(sp+0x648), *block(sp+0x240, 2), read(sp+0x1c0)]
            row["hits"].append(dict(position=position,
                p=[read(sp+i) for i in (0x4c0, 0x4e0, 0x3c0)],
                q=[read(sp+i) for i in (0x5e0, 0x5c0, 0x560)],
                radius=lane(0), radial=lane(8), angular=lane(5), energy=lane(6),
                old=read(sp+0x3a0), local=local_words(sp), weight=read(sp+0x580),
                tangent=[read(sp+i) for i in (0x440, 0x460, 0x480)], side=side))
        elif pc in (0x50650, 0x5083b):
            row["events"].append(["add", position])
            row["additions"].append([position, lane(4 if pc == 0x50650 else 3), lane(6)])
        elif pc == 0x508c4:
            k = reg("rcx")
            assert reg("r10") == Rows.field and reg("rax") == 3*k and k < len(row["before"])
            row["events"].append(["store", position, k])
            row["stores"].append([position, k, *block(Rows.field+24*k, 3)])
        elif pc == 0x50932:
            row["final_local"] = [lane(3), lane(3, 1), read(sp+0x420)]
        else:
            assert pc == 0x50963 and reg("rax") == Rows.field
            if Rows.marked:
                row["events"].append(["commit", reg("rbx")//3])
                row["after"] = triples(Rows.field, len(row["before"]))
                row["final"] = read(sp+0x3a0)
                Rows.committed = True
                return True
            Rows.current = None
        return False

    @classmethod
    def start(cls):
        cls.probes = [cls("*%#x" % (base + pc))
                      for pc in (0x4fce0, 0x4fe10, 0x50182, 0x5059c, 0x505c3, 0x50650, 0x5083b, 0x508c4, 0x50932, 0x50963)]

    @classmethod
    def finish(cls):
        gdb.execute("continue")
        assert cls.committed and reg("pc") == base + 0x50963
        for p in cls.probes:
            p.delete()
        with open("row.json", "x") as stream:
            json.dump(cls.current, stream, allow_nan=False)
        with open("potential.json", "x") as stream:
            json.dump(cls.pairs, stream, allow_nan=False)
end
