# RINGOVERLAP01 · shared ring destinations

Verified Rattle CPU time share is unmeasured. This is an open UDR-R1
R2 test following [RINGGEOM01](ring-geometry.md). It uses its released
diagnostic format and the official diagnostic image with SHA-256
`32f96cb3a2954a7d2a399633546ff98ddb50ee5af7d48554dd9cbc8532419327`.
The driver comes from `7e1c8a30` and the physics dependency including
`ring_write` comes from `f0d43fcc`. No docking data are used.

## Plan before execution

Test separate fixed five- and six-member panels with m + 1 sites. Multiply
the first m + 1 triples by m/8. Use (3,0,1), (1,2,−1), (−1,2,1),
(−3,0,−1), (−1,−2,0), (1,−2,0), (4,−3,2). Each panel has four
successive rings. In order, omit site m, 1, 0 and m from the ascending
list, reversing the last list. The centroid minus target vectors are
(1,2,2), (−2,1,2), (2,−2,1) and (2,1,−2). Retain the diagnostic
normal, strengths and slope with midpoint 3. Atom 0 must change twice
in succession, remain bitwise unchanged on the third ring and receive
a third contribution on the fourth ring.

Start the incoming field at zero except 5.625 on atom 0 x, representing
a separate alignment anchor of strength 1/2 at distance one with bias
weight 1/2 on a heavy site. Its energy is 3.75. For each ring submit
two rows, one from zero and one from the **complete observed** previous
field. Require identical finite energies and the component words from
one rounded addition of the zero-field increment to the prior, preserving
the omitted site exactly. Compare each single energy and increment with
the independent uncentered rational reference to absolute error 2⁻⁴⁰.
At prefix j require the field and externally added energy within j × 2⁻⁴⁰
of their exact sums. Reject incorrect bindings, overwritten history, stale
requests, missing evidence, changed inactive sites and partial output.

Separately, in a Rust development export parse synthetic RD3 including
that anchor and run the real `Search::cartesian` on every prefix from
zero through four rings. Require the same prefix checks including the
stored field and energy order using isolated single-ring calls. Deliberately
drop earlier history in a negative control. The official-image test is
a controlled succession of calls. Only the development test exercises
the search loop in one process. Neither proves all geometries or measures
docking outcomes.

## Results

The two controlled histories each produced the required sequence at
atom 0. It changed on the first two writes, stayed unchanged on the
third, and changed again on the fourth. All eight native processes
returned two complete rows, no stderr and exit 0. Every energy and all
156 field components agreed with the per-step addition or untouched
word rule. The largest absolute deviations from the uncentered rational
reference are rounded up below. The prefix energy is folded externally
in this diagnostic.

| Members | Single ring maximum | Cumulative maximum |
| --- | ---: | ---: |
| 5 | 3.620 × 10⁻¹⁶ | 6.024 × 10⁻¹⁶ |
| 6 | 3.041 × 10⁻¹⁶ | 2.360 × 10⁻¹⁶ |

The [driver](../bench/ring_geometry.py) was reused with new input rows.
The [replay](../bench/ring_overlap.py) submits the previous response
field as the next input, including all inactive sites. A separate
readback compared those inputs and outputs directly with the development
search prefixes, including all isolated increments, the total energy
words and every field word. All matched. The two distinct ring sizes
use separate coordinate arrays.

In a disposable development variant clearing the entire field erased
the anchor on the first ring. A second variant restored only atom 0 to
its pre-ring value immediately before ring two. Its first prefix was
correct. At prefix two all energies and other atoms were unchanged,
yet the x component was 5.406532779316713 instead of 5.499055241632002
for five members and 5.3980246453619145 instead of 5.472501962916155
for six. Both variants were rejected.

The [tests](../tests/test_ring_overlap.py) at `080780a5` initially
failed six times on the missing module. The first implementation at
`121d68e1` passed all 38 checks including adjacent suites. The stricter
control initially exposed that clearing the field changed the first
prefix. A first attempt at a second variant shadowed a bias parameter
and failed to compile. This failure did not count as a rejection.
After correcting the disposable variant, all 39 checks passed on
Linux with Python 3.12.2 and Rust 1.99.0-nightly. These counts record
the original runs.

## Reproduction

The original plan at `080780a5` has SHA-256
`9231e2ff001af0d1a65840245a84d1bc9308d6c605b928fa153e799d2d272242`.
Use the retained diagnostic build root as `BUILD` and a fresh path
on an executable filesystem as `OUT`. Check its source and binary
manifests from the build subdirectory. The capture also requires the
driver source, two production source pins, approved executable digest,
complete build status and equality to the corresponding verdict.

```sh
python3 -B -m scripts.research skills
python3 -B -m pytest -q tests/test_ring_overlap.py tests/test_ring_geometry.py tests/test_skill_discovery.py
(cd "$BUILD/build" && sha256sum -c --quiet ../observed/sources.sha256 && sha256sum -c --quiet ../observed/binary.sha256)
python3 -B -m bench.ring_overlap capture "$BUILD" "$OUT"
python3 -B -m bench.ring_overlap verify "$OUT" 6236aaba95b9bc05a630e2f5187e21d1584b06848a726fe02a21859ebfa2237a
```

Verification alone checks the saved requests and replies without
executing the image. It cannot reconstruct compiler provenance or
establish that a full native search used the same sequence.

## Supplemental native Search run

After the separate callbacks, we compiled the same prefix fixture as
a Rattle diagnostic with the actual physics dependency at `f0d43fcc`.
This follow-up uses the production parser and calls
`Search::cartesian` inside the numerical program. It does not enter
Monte Carlo search. In each size panel, five calls supplied prefixes
of length zero through four. Four further calls isolated single rings.
The probe initialized every field component with NaN. The prefix with
no rings contained the anchor alone.

All 18 calls returned finite results. For each of eight nonempty
prefixes the entire field matched the externally chained diagnostic
bit for bit. Every isolated contribution, including energy, matched.
The in-process energy also passed the ordered prefix and rational
checks. Each response row holds one energy and either 18 or 21
Cartesian components. These examples do not establish a universal
bound or an observed frequency.

| SHA-256 input or output | Digest |
| --- | --- |
| Supplemental driver | `49baf1f6674ab3b386fe6a86000ad333a123c55ddb400e21eec696a29bb3b859` |
| Diagnostic ELF and verdict | `d0f2f41679948ec01efdef88f7de8c95022027f1cb811e28830da611e45ace6d` |
| Five-site ring responses | `d3bbec0f47828f3a192f700fd1569a7fae079c385f5e7c8d4d05c186f7b6a234` |
| Six-site ring responses | `908adb17efdedb6097a5766f7f298dbb6d7d74046d7a67463c6cdbdb943bbde8` |

To reproduce, work from a fresh export of `0df10fcd` in a new
directory named `project`. Set `SAVED` to the absolute path of the
verified original callback records. The following creates the driver
and requests in the previously empty parent directory.

```sh
python3 -B - <<'PY'
from tests.test_ring_overlap import SEARCH, rd3
from bench import ring_overlap as o
from pathlib import Path
import os
saved=Path(os.environ['SAVED'])
o.verify(saved,o.PROGRAM,'6236aaba95b9bc05a630e2f5187e21d1584b06848a726fe02a21859ebfa2237a')
Path('../main.rt').write_text('#![dialect(Rust)]\nuse physics::{input,objective,vina};\n' + SEARCH.replace('fn main() {','fn main() -> u8 {').rstrip()[:-1]+'    0\n}\n')
for size in (5,6):
    cases=o.history(size)
    lines=[rd3(cases,True,cases[:j]) for j in range(5)] + [rd3(cases,False,[case]) for case in cases]
    Path(f'../{size}.request').write_text(''.join(lines))
PY
```

In a separate copy of that export use the generated `main.rt` in
place of `enum_probe/src/main.rt`. Follow the official native build
path for `//enum_probe:enum_probe`, preserving the five stage logs,
physics dependency digests and verdict. Place the resulting verified
executable at `../observed/enum_probe` relative to the original
`project` directory. Check its identity against the table above before
running the following from that directory. Use fresh paths for each run.

```sh
python3 -B - <<'PY'
from pathlib import Path
import os,subprocess,hashlib
from bench import ring_overlap as o
from bench.ring_geometry import bits,_decode
saved=Path(os.environ['SAVED'])
for size in (5,6):
    stem=Path('..')/str(size)
    rec=subprocess.run(['../observed/enum_probe'],input=stem.with_suffix('.request').read_bytes(),capture_output=True,timeout=15)
    stem.with_suffix('.stdout').write_bytes(rec.stdout)
    stem.with_suffix('.stderr').write_bytes(rec.stderr)
    stem.with_suffix('.exit').write_text(str(rec.returncode)+'\n')
    rec.check_returncode()
    assert not rec.stderr
    n=1+3*(size+1)
    rows=[_decode(line,n) for line in rec.stdout.splitlines()]
    assert len(rows)==9
    o.prefixes(o.history(size),rows[:5],rows[5:])
    for j in range(1,5):
        delta,actual=( _decode(line,n) for line in (saved/f'{size}-{j}'/'stdout').read_bytes().splitlines())
        assert list(map(bits,delta))==list(map(bits,rows[4+j]))
        assert list(map(bits,actual[1:]))==list(map(bits,rows[j][1:]))
    print(size,len(rows),n,hashlib.sha256(rec.stdout).hexdigest())
PY
```
