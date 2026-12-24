# Cartesian docking objective and verification scope

## Two independent measures

Report the [verified Rattle CPU sample share](verified-share.md) for one
named production binary, workload, sampling rule and denominator. Mark a
changed binary unmeasured until its own capture has been verified. The
remaining events can include code in the same Rattle functions.
The 25c8a48 preview (private record, not included in this release) reports nine captures for that
image only. The gate was still pending at capture.

Track algorithm assurance using the 22 properties below. The first 16
decompose the Cartesian objective and its contract. Six follow the result
to the output. They overlap and have different consequences. Do not average
rows or use a theorem count. An end-to-end claim requires every applicable
premise, implementation, transition and numerical bound, including the
failure paths. Keep the bootstrap, build identity, quality, timing and
interface acceptance evidence separate.

## Mathematical target

The inputs are immutable prepared sites, coordinates in Å, ligand topology,
validated restraint indices, options and weights. Interpret finite stored
scalars as real numbers. Distinguish this target from the same functions
evaluated at rounded intermediate geometries. A bound on the latter needs
a further perturbation argument to apply to the former. Force is the
negative of the reported energy gradient.

Let $H$ be ligand sites with nonzero kind. $R$ is the ordered list of
nonzero-kind receptor sites in the closed, statically expanded input box
used by [preparation](../physics/src/input.rs). Write $P$ for the distinct,
ascending unordered intraligand pairs on opposite sides of at least one
rotor cut, excluding the two axis sites for that cut. Remove explicit
exclusions when supplied. Otherwise exclude paths of at most three bonds.
The [independent scan](../bench/cartesian_enumeration.py) constructs these
sets from the input without using a grid. For $i\in H$, visit $j\in R$
in receptor order exactly once if $\sum_k(x_{ik}-y_{jk})^2<64$.
Apply the same strict rule to $P$. This is an exact predicate on stored
coordinates, including the case when the computed radius rounds to 8.

Static cropping matters. For a box spanning $[-1,1]^3$, ligand sites at
$x=\pm2$ have center zero. A receptor at $x=9.5$ is removed even though
its distance to the first ligand site is 7.5. Completeness for the full
receptor needs an extra pose-domain condition or a different preprocessing
rule. Agreement on the RD3 pair set also leaves upstream fragment metadata
as a separate compatibility obligation.

For radius $r$, gap $d=r-r_i-r_j$, and decreasing ramp
$L(t;a,b)=\max(0,\min(1,(b-t)/(b-a)))$, define

$$
B(d,\omega)=g_1e^{-4d^2}+g_2e^{-(d-3)^2/4}
 + w_r\min(d,0)^2
 + I_h w_h L(d;0.5,1.5)
 + I_b w_b\omega L(d;-0.7,0).
$$

$I_h$ requires two hydrophobic sites. $I_b$ requires a donor and an
acceptor in either order. Use the actual search coefficients. Aromatic
contact and polar environment are inactive here. For intermolecular
contacts add $V=83w_e q_iq_j s_i L(r;6,8)/\max(1,r)^2$, where $s_i$ is
the charged scale only when the prepared ligand site has `Site.charged`.
Use `Site.charge` including bonded hydrogens. The charged flag propagates
to equivalent group sites and accounts for adjacent opposite formal charges. Apply
$C(t)=t$ for $t\le0$ and $10t/(10+t)$ otherwise. The positive derivative
is $100/(10+t)^2$. In particular the internal scale acts before the cap.

With direction corrections off, set $\omega=1$. Otherwise use the maximum
applicable donor weight, keeping the first tie. For an explicit H take
$L(\widehat{HD}\cdot\widehat{HA};-0.76604444,0)$. For a free donor with
antecedent X, minimize the angle between the allowed unit D–H direction
and D–A over the cone around D–X with cosine $-0.33380686$. If $c$ is
the resulting cosine and $\rho=|A-D|$, the D–H–A cosine is
$(1-\rho c)/\sqrt{1+\rho^2-2\rho c}$. Use the same ramp. Missing
direction data give weight one. A required length below $10^{-6}$ gives
zero. Include derivatives of the active donor geometry at all movable
sites, including attached hydrogen or antecedent. Receptor sites are fixed.

For a box $Q$, $W_Q(x)=10\sum_k \operatorname{dist}(x_k,Q_k)$. Then

$$
E=\sum_{i\in H}W_Q(x_i)+\sum_{(i,j)\in H\times R,\ r<8} C(B(d,\omega)+V)
 + W_{inner}(\bar x_H)
 + \sum_{(i,j)\in P,\ r<8} C(w_{intra}B(d,1))
 + A + F + w_{torsion}\sum_l T_l.
$$

Omit the inner wall if absent or $H$ is empty. Its gradient is divided
equally among heavy sites. $A$ sums anchors independently, including
repeated site IDs. For anchor strength $v$, scale $k$, distance $t$ and
positive squared width $b$, the positional energy is $kv e^{-t^2/b}$.
Alignment uses $kv m/(1+e^{3(1-t)})$ with $m=30$ for heavy sites and
$0.1$ otherwise. Only alignment contributes $F$. Each ring adds
$-vk K (n\cdot n_0)^2/(1+e^{s(t-t_0)})$ with centroid distance $t$ and
normalized oriented area $n$. Ignore area lengths below $10^{-6}$.

For signed dihedral $\phi$, let $u$ be distance to the nearest multiple
of period $p$, $a$ the tolerance and $b=p/2-a>0$. The three strain
potentials before multiplying by share are $\max(0,(u-a)/b)$ for
$p=\pi$, $\max(0,1-u/b)$ for $p=2\pi/3$, and $(1-\cos\phi)/2$.
Omit degenerate dihedrals when the axis or either defining cross product
has squared length below $10^{-16}$. Bias off omits both $A$ and $F$.

## Gradient, ordering and singular points

At smooth inputs the required result is $(E,\nabla_x E)$, including
zero initialization, opposite internal signs, and contributions to sites
visited earlier or later. For each intermolecular term add the radial
partial times $(x_i-y_j)/r$ and the angular partial times the full
derivative of the selected weight, each multiplied by $C'$. For rings
differentiate both centroid and normalized area. At zero radius select
zero radial projection. Choose zero wall derivative on its faces and
flat derivatives at ramp endpoints and torsional tips. The distance
clamp selects the right derivative at 1. At exact cone collinearity the
azimuthal derivative convention is zero. These selections do not assert
differentiability. Keep the discontinuity at 8 Å and all direction ties,
length guards, periodic cusps and branch margins explicit.

The numerical trace must start from positive zero, interleave one wall
and the ordered admitted contacts per heavy site, optionally add the
inner wall once, then internal contacts, the anchor subtotal, active rings
and weighted strain subtotal. A skipped pair makes no addition. The
gradient trace has separate local, attached and final component sums.
Proving a fold on arbitrary events cannot establish that the actual loop
produces precisely these events. Each subtotal needs a local error bound.
Near switches an interval spanning two branches requires a case split.

## Independent native regression

The release gate builds `//enum_probe:enum_probe` with the production
physics library and checks its action inputs and verdict. The two
observers run in the actual Cartesian loop. One records the original
ligand index, grid choice, wall energy and initial gradient for every
heavy site before any contacts. The other records the indices at each
admitted pair's energy update. The test compares ordered contacts with
a rational-distance scan and independent graph exclusions. The plain
objective must reproduce every bit of the observed energy and gradient.
Disabling the grid must preserve those bits, pair indices, row indices
and wall tuples. Every full-scan route must report an unindexed lookup.

Only `enum_probe` emits the new diagnostic. Its existing eight stdout
lines and the production docking protocol are unchanged. Stderr starts
with `rows 1 N` for N heavy ligand sites. Each following line has the form
`row i indexed energy gx gy gz`. The last four fields are decimal unsigned
binary64 bit patterns. The row index is zero-based in the original ligand,
including gaps for skipped hydrogens. The validator independently clamps
each coordinate to the closed box and sums the absolute offsets in axis
order before multiplying once by ten. It requires positive zero for a
derivative on a face. Keep both streams when recording diagnostics.
`check_report` can inspect archived stdout, while a new `run_probe` always
requires the row stream too.

For fifteen synthetic cases, a separate 90-digit Decimal implementation
evaluates the energy and all coordinate derivatives at the stored
binary64 inputs. It covers both radial Gaussians, repulsion, hydrophobicity,
the positive cap, internal scale, non-axial gradients and walls. Two mixed
fixtures use neutral carbon, nitrogen and oxygen with angular weighting
off. Changing oxygen type 10 to type 8 keeps its radius and coordinates
fixed while disabling the N–O hydrogen bond. The C–C gradient must remain
unchanged. Absolute and relative tolerances of 5e-14 are empirical regression
thresholds. They do not extend to arbitrary molecules.

Run `scripts/ci.sh rattle` with the pinned toolchain. To add the actual
Astex inputs to that build's synthetic checks, use its captured program.

```sh
python -m bench.cartesian_enumeration "$NATIVE/enum_probe" \
  --system "$ASTEX_INPUTS/Astex/1G9V" --system "$ASTEX_INPUTS/Astex/1S19" \
  --system "$ASTEX_INPUTS/Astex/2BSM"
```

For real systems the numerical comparison is between the indexed,
uninstrumented and full-scan paths. Independent checks cover row identities,
wall words, contact membership and order. The optional three-system check
expects a successful indexed lookup for every heavy site. No sampled CPU
time from the diagnostic program contributes to the production metric.

### Development controls for the row observer

The following Linux preview uses the Rattle bodies rendered for rustc.
The adapter replaces the Rattle entry point convention with a process exit.
It does not verify contracts or establish a native release result.

```sh
export UNIDOCK_DEV_DIALECT="$(mktemp -d)"
out="$UNIDOCK_DEV_DIALECT"
python3 -m scripts.dev_dialect "$out"
rustc --edition=2024 -C overflow-checks=yes --crate-type=lib --crate-name=physics \
  bench/dev_search.rs -o "$out/libphysics.rlib"
sed '1d;s/^fn main() -> u8 {/fn run_main() -> u8 {/' enum_probe/src/main.rt > "$out/main.rs"
echo 'fn main() { std::process::exit(i32::from(run_main())); }' >> "$out/main.rs"
rustc --edition=2024 -C overflow-checks=yes --extern physics="$out/libphysics.rlib" \
  "$out/main.rs" -o "$out/enum_probe"
python3 -m bench.cartesian_enumeration "$out/enum_probe"
rustc --edition=2024 -C overflow-checks=yes --test bench/derivatives.rs -o "$out/derivatives"
"$out/derivatives" --test-threads=1
python3 -m pytest -q tests/test_cartesian_enumeration.py tests/test_search_pair.py \
  tests/test_native_driver.py tests/test_cartesian_energy.py
```

Each isolated change below was rejected in the development preview.
Apply one at a time to `physics/src/objective.rs` in fresh copies and rebuild.

| Change | Distinguishing case | Observable failure |
| --- | --- | --- |
| Replace ligand index 2 by 0 after skipping hydrogens | `empty-rows` | The second empty row repeats 0. The eight stdout lines stay identical. |
| Exchange local x and y in the row callback | `query-fallback` | The first wall derivative moves to y. The eight stdout lines stay identical. |
| Read contact marks from receptor site 0 for every intermolecular pair | `mixed-roles` | Energy changes from 31.586612892235426 to 32.13091782808113. |

The observer checks these executions. A complete proof still needs the
link between the live ligand sites, their nonzero kinds, the contact marks
at the visited indices and the model journals.

## Evidence matrix

This matrix includes historical production evidence from 22c31bc,
targeted Rattle execution at 381d3f1 and subsequent conditional proofs. A named lemma or kernel applies only to its
own contract. Preview means a development test. A native probe is separate
from production docking. None of the rows certifies the entire application.

| Property | Scientific specification | Mathematical proof | Native contract | Composition | Execution | Unresolved obligation |
| --- | --- | --- | --- | --- | --- | --- |
| scope | Prepared sites and box | Conditional domain | Input parser open | RD3 to sites open | Astex | Cropped versus full receptor |
| receptor | Ordered unique contacts | [Finite ordered frames](cartesian-outer.md) | Raster, index, pocket | [One push on successful finite readings](grid-guard-math.md) and conditional fallback | Native ordered trace and translated query | Bind source positions, masks and all live receipts |
| internal | Rotor cuts and exclusions | Ordered membership and validity† | Strict per-key decisions | Prepared list through both centroid paths† and signed writes† | Native RD3 trace | Root metadata, host preparation correspondence and call receipts |
| cutoff | Strict squared 64 | [Band](../roundoff/src/Band.antt) and signed polynomial | contact_edges, carry26, negative_bins | [Signed sweep and conditional branch equivalence](carry-sign-bridge.md) | Historical surface probe, [new contact compiler replay](contact-carry-plan.md) | Bind the host expansion and caller to the ordered coefficients and branch receipt in the new binary |
| base | Gaussian, overlap, hydro, bond | Pair† | pair_contacts and [contact_flags](cartesian-contact-flags.md) | [Internal](cartesian-typed-internal.md) and [external hit journals](cartesian-typed-external.md) | 295 native contacts in three rows†, no active hydrophobic pair | Universal site assignments, exponentials, direction and live caller binding |
| direction | Max donor response | [Finite bounds](direction-bound.md), real explicit derivative†, first maximum and cone geometry | Gate, paired rays and guarded sample†, three gradient rows†, both roles and strict comparison | Source rays to real cosine and guarded weight†, nine bounded partials of the real weight on the guarded ramp†, [selection and writes](direction-roles.md), single scaled component†, ordered ligand donor and attached hydrogen writes at represented radial inputs†, first hit from one native result†, ordered native samples to forward and reverse hits† | First Cartesian ramp†, [tie witnesses](direction-witness.md), four full donor scans† (`evidence/native-2dc2ae1/replay.json`), two receptor replacements† (`evidence/native-2dc2ae1/reverse.json`) and three direction and score rows† | Universal ray domain, switch bands and ties, roster provenance, full dispatch and cumulative writes, true radial transfer, cone pullback and host receipts |
| charge | Switched Coulomb | Charge† | charge_product | Bounded charges | Native pair probe | Full prepared input domain |
| inter-cap | Cap after sum | Radial† | search_gradient and cartesian_step | Score and three local updates† with signed differences† | Native gradient probe, rotated ties and scored rows† | General live endpoints, exact geometry and branches |
| intra-cap | Scale then cap | Internal† | internal_step wraps internal_gradient, adds energy and writes both endpoints | One native receipt† to energy and both three-axis fields | Native 3-axis clash and three Astex replays | Pair preparation and caller correspondence |
| wall | Box and centroid distances | [Box subgradient](cartesian-wall.md) | wall_axis, box_wall and centroid_step | [Per-row wall](cartesian-wall-flow.md), ordered centroid and shares†, exact mean support under a margin† | Three native first calls and 486 field words† | Count conversion, upstream rounding and cross-face slope agreement |
| anchor | Gaussian or alignment | [Gaussian real partials](gaussian-anchor-math.md) and alignment partial | narrow_gaussian, anchor_product, anchor_scale, alignment_at | Real Gaussian per axis | [Native probe and restrained replay](gaussian-anchor.md) | Dispatch, underflow bounds, alignment slope and repeated writes |
| ring | Centroid and polygon tilt | [Area](ring-area.md), [normalization](ring-normal.md) and [active real derivative](ring-pullback.md) | ring_write | Stored operand error† and [conditional area gate](ring-gate.md) | [1G9V](ring-dock.md), [native prefixes](ring-overlap.md), large translation failure† and [rounded activation](ring-threshold.md) | Bounds on area formation and motion, radial branch, host indexing and error across rings |
| strain | Weighted periodic potential | Signed derivative†, [local tolerance](cut-cos-law.md), [real frame](cut-frame.md), [scaled tail](cut-tail.md), [half subtotal](half-subtotal.md) and [overflow](strain-ramp.md) | dihedral_frame, [dihedral_jacobian](dihedral-jacobian.md), strain_ramp, strain_write, strain_finish and the isolated [cut_ramp](cut-rate.md) | [Frame margins](dihedral-margin.md), normal squares†, axial ratios†, outer† and middle† Jacobian bounds, stored gains†, four writes†, ordered occurrences†, whole-field projection for frozen rates†, score and derivative for three stable real laws†, [ramp](../roundoff/src/StrainRamp.antt), rate selection†, [four-site commit](peak-commit.md) and [joint histories](strain-ramp.md#joint-energy-and-force-histories) | [Native guard](dihedral-frame.md), three sweeps†, axial words†, 32 prefixes†, 384 coordinate directions at stored rates†, three score changes and 486 field components against real laws†, lost slopes at the peak†, bounded correction and unresolved signs†, [strict mismatches in three experimental images](height-native.md) | Guard and Jacobian domains on actual inputs, atan2 and periodic selection, local value and rate errors, branch stability and faithful host receipts |
| energy | Ordered scalar sum | [Reduction](../roundoff/src/Reduction.antt) | accumulate | Fused external sweep† and both contact paths through bias, rings and strain† | Native arithmetic | Local estimates, headroom, trace completeness and geometry transfer |
| writeback | All gradient rows | Update† and [site projection](cartesian-writeback.md) | gradient_update | External field bounds†, finite attachments†, centroid shares†, signed internal histories† and suffix checkpoints† | Three native rows with closed binary64 checks† | Host sites, role operands, actual stores, tangent transfer and numerical domain |
| cartesian | Energy and derivative above | Partial, conditional detection of endpoint substitution† | Local contracts | Joint external bounds†, optional inner box†, shared suffix† and conditional final score and field† | Native trace, three directional requests† and production calls | Host records, corrected and fallback strain, local geometry and derivative transfer |
| projection | Pose and torsion pullback at the same trial parameters | [Torque and real adjoint](../analysis/src/Motion.antt) | Open | Work identity for a given mobile set and real full-turn projection† | Bridge audit†, native search and reset projections† | Actual motion and sets, ordered reductions, mixed-axis transport, finite-precision bounds and full objective |
| bfgs | Descent and stopping in active coordinates | [Real inverse update and a binary64 zero](bfgs-form.md), [ordered trials](../roundoff/src/LineTrial.antt), [ledger](../roundoff/src/LineLedger.antt) and singular chart† | armijo and bfgs_entry | [First eligible unbounded step or unchanged incumbent](line-trial.md) given direction and evaluator replies | [Scripted native solver](line-trial-native.md), [73 recorded evaluations](line-ledger.md), [five native quadratic scripts](bfgs-step.md), field replay†, trial history† and whole-turn witness† | Host state, projected steps, finite updates, termination and nonsmooth changes. Positive curvature alone cannot guarantee a positive binary64 update. A small parameter gradient need not imply pose stationarity |
| search | Stochastic state and retention | [Sample use and minimum over trials](../roundoff/src/McFlow.antt), 53-bit acceptance prefix† | mc_step | Ordered decisions and final energies given the loop, initial state, samples, threshold and return bits. Grid fraction differs from the stored threshold by less than 2⁻⁵³ | Observed and plain native chains†, stage hits† and [short-search discrepancy](short-search.md) | Host extraction, proposal geometry, stream implementation, exponential accuracy, work limits and reproducibility |
| cluster | Strict pose separation and selection within the rounded energy window | [Finite score priority](score-order.md), [unique ranked mask](retention-selection.md), [first blocking representative](rank-tie.md) and [post-cluster selection](../roundoff/src/ShortlistTail.antt) | RMSD bounds | First sort, greedy representatives and second sort given valid pairs, chain IDs and finite scores before and after refinement. Without refinement the proof continues through box fallback and both limits given box flags | [Native shortlist and independent subset oracle](shortlist-tail.md), [202 priority cases](score-order.md), retention replay | Pair and box provenance, actual sort and loop, refinement, all masks and ancestry |
| rescore | Final score and labels | PoseScore partial, [stable ordering](../roundoff/src/FinalOrder.antt) | Component kernels | Given stored terms and valid pair data, internal ranking, filtering, quota and external prefix | [182 tagged native cases](final-order.md) | Provenance of scores, host sorting and payloads, real score errors, labels and chain ancestry |
| output | Ordered poses and files | Printed bounds | Open | Open | [Synthetic package replay](preview-portable.md), [TYK2 reader](community-input.md), [failed extreme score sums](short-search.md) | Upstream equivalence, score precision, ordering and errors |

† Private record, not included in this release. The claim in that cell
rests on a record that this development release does not publish.
