# Ordered backtracking in the unbounded minimizer

Verified Rattle CPU time share is unmeasured for this diagnostic. The
study uses synthetic evaluator replies, with no molecular observations,
timing comparison or convergence claim.

## What the state transition means

[Workspace::minimize](../physics/src/minimize.rs) calls `projected` with
an infinite step cap and an identity projection. After the direction
has been chosen, the unbounded loop tries up to 16 step sizes from
1 through 2⁻¹⁵. At each attempt it recomputes the position from the
incumbent and the same direction. In binary64 arithmetic its prediction
is the ordered sum of `(trial[i] - x[i]) * g[i]`, starting at positive
zero. Rounding the position can make this quantity zero. Attempts with
a nonnegative or unordered prediction, or a nonfinite coordinate,
consume a slot without a call to the evaluator.

The [model](../roundoff/src/LineTrial.antt) carries the position, gradient
and stored energy as one state. `norm` models the **squared** gradient
norm accumulated by the host. The public `Minimum.norm` is its square
root. The caller supplies a direction and replies indexed by the 16
distinct step sizes. A reply cannot change the trial coordinate. The
trial's Boolean `arm` must match the [armijo contract](../physics/src/lib.rt)
on every call reached with a finite returned energy.

* `matches` connects the decision using the contracted Boolean to the
  specification using [Physics.accept](../physics/specs/Lib.antt).
  `equal` rejects energy ties. `bad_norm` rejects a nonfinite squared
  norm even after an energy improvement.
* `rejected` removes one rejected attempt without replacing any part of
  the incumbent. `halved` relates this case to the next trial using the
  same start and direction. `exhausted` returns the entire original state.
* `budget` counts 16 available slots. Given a finite incumbent energy
  and the live call contracts, `unbounded` applies `ordered` to that
  schedule. The result either records a miss for each slot or commits
  the first eligible state, including its gradient. `decreases` proves
  a strict decrease in the rational values of the stored energies.
* `margin` reuses [Optimization.sufficient](../roundoff/src/Optimization.antt)
  on finite binary64 inputs with |E| ≤ 2²⁰ and |prediction| ≤ 2³⁰.
  The rounded threshold is within 2⁻³¹ of E + prediction/10,000.
  The accepted energy can equal that threshold while remaining below E.
* `witness` supplies the live contracts for a concrete line from x = 0,
  g = 1, E = 1, direction = 1. Both trial energies are zero. An infinite
  gradient rejects the first, and the second commits x = −½, g = 0.

The proof starts inside one line search. Its application to the host
requires equal vector lengths, the supplied post-reset direction,
actual callback replies, the stated binary64 operation order and the
contract for each live call. It does not verify the Rust loop, callback
side effects, the direction calculation or the secant update. It
excludes the bounded projection, its 24 attempts and its retry path.
The incumbent excludes scratch storage. A computed energy decrease
can be smaller than the physical objective's evaluation error.

## Exercise the host

[The driver](../bench/line_trial.rt) calls the production workspace in
one dimension with zero gradient tolerance. The input is a sequence of
unsigned decimal integers. Start with the initial x word, iteration limit
(0 to 64), and reply count including the initial evaluation. For each
reply send either `0` for `None` or `1 energy_word gradient_word`. Floats
use binary64 bit patterns. Each `visit x_word` records an actual evaluator
call. The final line is
`end x_word energy_word norm_word steps evaluations reason`.
A missing, surplus or malformed script or a failed initialization
must return status 2 with empty standard output.

The [regression cases](../tests/test_line_trial.py) supply independent
expected positions and results. At g = 2⁻²⁶ the full-step prediction is
−2⁻⁵² and the threshold rounds back to 1. Equal energy must still fail.
A second equality control uses g = 2⁻¹⁶ and E = 2²⁰. The initial
gradient exceeds the usual search tolerance of 10⁻⁵ and the threshold
still rounds to the incumbent. The script uses the same zero tolerance
as the other diagnostics.
A finite derivative 2⁵¹² overflows when squared. A step from x = 2⁶⁴
with g = 1 rounds back to x on all attempts, so the evaluator receives
only the initial call. A second exhausted line retains its preceding
accepted half step.

In a disposable export with the pinned development compiler and Python
dependencies run the following commands from the project root. Set
`ANTT` to the absolute path of the pinned release checker.

```sh
python3 -m pytest -q tests/test_line_trial.py
work=$(mktemp -d "$PWD/.line-trial-XXXXXXXX")
mkdir "$work/src"
cp -R roundoff/antt-project.json roundoff/core-spec "$work/"
for m in Cap Optimization LineTrial
do
  cp "roundoff/src/$m.antt" "$work/src/"
  printf 'pub mod %s\n' "$m" >> "$work/src/Lib.antt"
done
(cd "$work" && "$ANTT" report --declared --no-cache -j 1 src > report.json)
```

The Linux development check at base `25be0121` passed eight scripted
histories and rejected five invalid requests. The mutation-site check
also passed. The preview uses rustc with extracted scalar bodies.
In separate disposable exports, rerun the same tests for each single
edit below. The original 13 executable checks exposed every change.

| File | Single change | Failed checks |
| --- | --- | ---: |
| physics/src/lib.rt | Accept equality in the strict comparison of `armijo` | 1 |
| physics/src/minimize.rs | Accept the Armijo result without checking `norm2.is_finite()` | 2 |
| physics/src/minimize.rs | Limit the unbounded search to 15 attempts | 3 |
| physics/src/minimize.rs | Copy the rejected trial into x before halving | 7 |
| physics/src/minimize.rs | Copy the last trial into x at `Stop::LineSearch` | 2 |

The isolated AnTT check admitted 40 declarations in `LineTrial`, 80 in
the three selected modules together and checked 182 modules including
imports. The `nat` extension remains trusted. The report contains no
assumed declarations, holes or unadmitted dependencies. For each tuple
in `tests/test_line_trial.py::MUTATIONS`, replace the unique fragment
in a fresh copy of the selected project and repeat the uncached command.
Require exit 1, `rejected:user` and a direct rejection of the named
declaration in `DockRoundoff.LineTrial` without any unadmitted dependency.
All 11 directed mutations produced the required `TypeMismatch`. This
includes reversing the trial displacement in the closed witness,
reusing the step size after rejection and shortening the budget.
The [native replay](line-trial-native.md) checks the same scripts on
the official compiler. Full project qualification remains separate.
