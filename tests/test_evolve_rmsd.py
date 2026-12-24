"""RE-002-UDR-01. An exposed, fixed-correspondence binary64 clustering input."""

import struct

from bench import check_rmsd


REQUEST = (b"rmsd 4620693217682128896 4616189618054758400 4619486481798941866 0 "
           b"13600870874658897919 13600870874658897919 0\n")
EXPECTED = b"0 4634204016564240384\n"


def _ticks(bits):
    """Decode the normal words and positive zeros in this packet in units of 2^-104."""
    if bits == 0:
        return 0
    exponent = (bits >> 52) & 2047
    shift = exponent - 1023 - 52 + 104
    assert shift >= 0 and exponent < 2047
    significand = (1 << 52) | (bits & ((1 << 52) - 1))
    return (-1 if bits >> 63 else 1) * (significand << shift)


def test_exact_rmsd_has_opposite_sign_to_the_rounded_comparison():
    words = [int(w) for w in REQUEST.split()[1:]]
    radius, *xyz = map(_ticks, words)
    distance = sum((a-b)**2 for a, b in zip(xyz[:3], xyz[3:], strict=True))
    threshold = radius**2
    assert threshold == 64 << 208
    assert distance - threshold == 2 * 852409627209223418783694626512264483778037022721
    assert _ticks(int(EXPECTED.split()[1])) == 64 << 104

    r, a, b, c, u, v, w = (struct.unpack(">d", n.to_bytes(8))[0] for n in words)
    x, y, z = a-u, b-v, c-w
    assert x*x + y*y + z*z - r*r == -(2.**-47)
    answer, certified, changed = check_rmsd.oracle(r, [(a, b, c, u, v, w)])
    assert answer[0] == int(distance < threshold)
    assert f"{answer[0]} {answer[1]}\n".encode() == EXPECTED
    assert not certified and changed


def test_single_exposed_request_reaches_the_existing_numeric_probe():
    assert sum(check_rmsd.packet(*case).encode() == REQUEST for case in check_rmsd.cases()) == 1
