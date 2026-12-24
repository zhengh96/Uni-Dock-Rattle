# One live atom witnesses both direct coverage failures

At `f37986b9` two declarations reject the same altered bound in
[CartesianLigandRows](../roundoff/src/CartesianLigandRows.antt). A failed
tactic does not establish that a statement is false. This separate AnTT
check uses a nonempty aligned ligand, its actual frame journal and an
enabled inner box. `both_live` proves both original covers and both
singleton index lists. `both_impossible` refutes the changed conjunct on
each list, since index zero would have to be strictly less than zero.
No receptor contact is needed. This checks the formal model and does
not prove that the loader constructs these particular records.

## Reproduce

In a fresh disposable export of `f37986b9` with the pinned toolchain
in the sibling directory, run the following block at the project root.
Keep the same module graph. The test reuses the setup declarations from
the field example without its masked ligand. The original two theorems
and their proofs stay intact. The script creates one module and adds
one registration at the start of the library header. A first attempt
appended this registration after the declarations and was rejected as
a non-module. That diagnostic carries no mathematical evidence.

```bash
set -eu
test ! -e roundoff/src/CoverCounter.antt
python3 -B -u - <<'PY'
from pathlib import Path
from scripts import proof_audit as a
import json
src=Path('roundoff/src')
base=(src/'CartesianFieldExample.antt').read_text().split('abbrev sites :',1)[0]
base=base.replace('from Prim.Native.Nat use ℕ','from Prim.Native.Nat use ℕ, ◌<◌\nuse DockRoundoff.InnerDispatch as Inner\nfrom std.Option use some\nfrom std.Logic use inl')
(src/'CoverCounter.antt').write_text(base+'''-- One unmasked, aligned site with an empty receptor row.
abbrev live : List U.Input
live = [ (2, R.point H.model 0) ]

abbrev single : B.Journals config (I.indices 0 (L.mask live))
single = ((M.slope, tt), tt)

abbrev cell : Inner.Box
cell = (box.low, box.high)

abbrev outerIds : List ℕ
outerIds = L.indices (B.actual_frames config (I.indices 0 (L.mask live)) single)

abbrev innerIds : List ℕ
innerIds = Inner.targets (some cell) live

abbrev FalseBound : List ℕ → Type 0
FalseBound is = (i : ℕ) → I.Has i is → (i < 0) × L.Source H.model 0 live i

pub both_live :
    (outerIds ≡ [ 0 ]) × (innerIds ≡ [ 0 ]) ×
    L.Cover H.model live outerIds × L.Cover H.model live innerIds
both_live = (refl, refl,
    L.covered config live single (refl, tt),
    Inner.covered H.model (some cell) live cell (refl, tt) refl)

pub both_impossible : (¬ FalseBound outerIds) × (¬ FalseBound innerIds)
both_impossible = (λ h. omega ((h 0 (inl refl)).0), λ h. omega ((h 0 (inl refl)).0))\n''')
lib=src/'Lib.antt'
lib.write_text('pub mod CoverCounter\n'+lib.read_text())
old=a.report
def capture(root,entry):
    r=old(root,entry)
    Path('cover-counter.json').write_text(json.dumps(r,ensure_ascii=False))
    for m in r['modules']:
        if m['name'].endswith('CoverCounter'):
            print('control',m['counts'])
            for d in m['declaration_reports']:
                print(d['name'],d['status'],str(d['errors'])[:270])
    return r
a.report=capture
result=a.audit('roundoff','src')
r=json.loads(Path('cover-counter.json').read_text())
assert set(r['declared']['DockRoundoff.CoverCounter']) >= {'both_live','both_impossible'}
print('admitted',result['declarations'])
PY
echo "8957888728cdd7e0cf86ed4633a322d1815830d2f3444bc6bde630760b1669ca  roundoff/src/CoverCounter.antt" | sha256sum -c -
echo "1b12b049235500070cedfbf0495349c0c48599b26969b3295d85e0f879ccd5a2  roundoff/src/Lib.antt" | sha256sum -c -
```

The pinned no-cache run accepted 4,626 declarations across the project,
including 13 in the additional module. The audit checked 510 modules
including dependencies and used only the native `nat` extension.
These additional declarations are separate from the 4,613 declarations
in the original roundoff audit. The two direct mutation receipts remain
required. The script checks the conjunct's negation independently.
