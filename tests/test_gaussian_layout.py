"""Small Intel-syntax fragments for the two pinned GCALL02 images."""

import pytest

from bench import gaussian_layout as layout


def test_elf_offsets_and_relative_calls_must_match_disassembly():
    # The virtual address differs from the ELF file offset.
    assert layout.calls({0x50: ("e8abffffff", "call 1000 <sample>")}, 0x1000, "sample", 0x1000) == [0x1050]
    for code, asm in (("e8acffffff", "call 1000 <sample>"),
                      ("e8abffffff", "call 1000 <sample+0x1>"),
                      ("e8abffffff", "call 1010 <sample>"),
                      ("ff10", "call 1000 <sample>")):
        with pytest.raises(ValueError):
            layout.calls({0x50: (code, asm)}, 0x1000, "sample", 0x1000)


def test_result_pointer_is_contiguous_and_has_the_expected_width():
    body = ["push rbx", "mov rbx,r11", "vmovups XMMWORD PTR [rbx],xmm1",
            "vmovsd QWORD PTR [rbx+0x10],xmm0", "pop rbx", "ret"]
    assert layout.result_stores(body, 24) == [16, 8]
    for change in ("vmovsd QWORD PTR [rbx+0x8],xmm0", "vmovsd xmm0,QWORD PTR [rbx+0x10]",
                   "vmovups XMMWORD PTR [rbx+0x10],xmm0", "vmovsd QWORD PTR [rbx+0x18],xmm0"):
        with pytest.raises(ValueError):
            layout.result_stores(body[:3] + [change] + body[4:], 24)
    with pytest.raises(ValueError):
        layout.result_stores(body[:2] + ["mov rbx,rcx"] + body[2:], 24)


def test_count_only_explicit_vector_stack_moves_and_scalar_arithmetic():
    body = ["lea rax,[rsp+0x38]", "vmovups ymm1,YMMWORD PTR [rsp+0x20]",
            "vmovsd QWORD PTR [rbp-0x8],xmm0", "vmovups xmm0,XMMWORD PTR [r13+rbp*8]",
            "vmovsd xmm0,xmm1,xmm2", "vmulsd xmm0,xmm0,QWORD PTR [rsp]",
            "vmulpd xmm1,xmm1,xmm2", "vsubsd xmm1,xmm1,xmm2", "vucomisd xmm1,xmm2"]
    stats = layout.features(body, frame_pointer=True)
    assert stats["stack_loads"] == [1, 32] and stats["stack_stores"] == [1, 8]
    assert stats["scalar"] == {"vmulsd": 1, "vsubsd": 1}
    # Cartesian uses rbp as an ordinary register.
    assert layout.features(body)["stack_stores"] == [0, 0]


def test_fixed_allocation_excludes_guard_and_dynamic_alignment():
    assert layout.frame(["lea rax,[rsp-0x7a0]", "mov rax,rsp", "and rsp,0xffffffffffffffc0",
                         "sub rsp,0x8", "mov QWORD PTR [rsp],rax", "sub rsp,0x758"]) == (1888, 64)
    assert layout.frame(["push rbx", "lea rsp,[rsp-0xf0]"]) == (248, 1)
    assert layout.frame(["sub rsp,0x78", "cmp rsp,r15"]) == (120, 1)
    with pytest.raises(ValueError):
        layout.frame(["lea rax,[rsp-0x100]", "mov rsp,rdi"])


def test_wrong_arm_rejected_before_disassembly(tmp_path):
    fake = tmp_path / "dock"
    fake.write_bytes(b"not the reviewed image")
    with pytest.raises(ValueError, match="digest"):
        layout.inspect("B", fake, tmp_path)


def test_only_the_objdump_path_can_change(tmp_path, monkeypatch):
    nm = ["000000000004f140 T gaussian::gaussian_pair"]
    dump = ["", "original/dock:     file format elf64-x86-64", "",
            "4c72d:\te8 0e 2a 00 00       \tcall   4f140 <gaussian::gaussian_pair>"]
    monkeypatch.setattr(layout, "_tool", lambda name, *args: nm if name == "nm" else dump)
    (tmp_path / "A-nm.txt").write_text(nm[0] + "\n")
    path = tmp_path / "A-objdump.txt"
    text = "\n".join(dump).replace("original", "copy")
    path.write_text(text)
    assert layout.archived_calls("A", "dock", tmp_path) == [0x4c72d]
    path.write_text(text.replace("4c72d", "4c72e"))
    with pytest.raises(ValueError, match="listing"):
        layout.archived_calls("A", "dock", tmp_path)
