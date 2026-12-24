# Deriving the trans comparison from four ordered points

Verified Rattle CPU time share is **unmeasured**. This result addresses
[UDR-R1 R2](research-protocol.md) for real arithmetic. All controls use
synthetic coordinates. The trans comparison problem and its earlier
[branch cut examples](dihedral-cut.md) were already known.

## Geometry and units

Use the order of [the signed dihedral](../physics/src/torsion.rs).
For coordinates in Å let

$$
u=B-A,\quad v=C-B,\quad w=D-C,\quad a=u\times v,\quad b=v\times w,
\qquad q=v\cdot v,\quad T=(u\times v)\cdot w.
$$

[OrientationLaw](../roundoff/src/OrientationLaw.antt) gives the identity

$$
x=a\cdot b,\qquad y=\frac{(a\times b)\cdot v}{\sqrt q}=T\sqrt q
\quad (q>0).
$$

Here $T$ is a signed triple product in Å³. Both arguments $x,y$ have
units Å⁴. [CutFrame.ordinate](../roundoff/src/CutFrame.antt) derives
$W=y^2=qT^2$ from this identity. The other argument is $V=x^2$, so
$W+V$ has units Å⁸. By `OrientationLaw.radius2` the sum is also
$(a\cdot a)(b\cdot b)$. No unit central bond or unit normals are required.

## Angular domain

On $x\leq 0$ set $r=\sqrt{x^2+y^2}$. The real library defines
$\varphi=\operatorname{atan2}(y,x)$ using the denominator $x+r>0$.
This implies $r>0$ in the stated half-plane. From its polar identities
and $-\pi<\varphi<\pi$, `polar` proves that
$\delta=\pi-|\varphi|$ lies in $[0,\pi/2]$ radians. Indeed, if
$|\varphi|<\pi/2$, then $\cos\varphi\geq\sin(\pi/2-|\varphi|)>0$
would imply $x>0$. Squaring the sine identity gives

$$
W=(W+V)\sin^2\delta,\qquad r\sin\delta=|y|.
$$

The second identity uses nonnegativity on the derived interval and
is checked separately by `magnitude`. The sign of $T$ is still needed
for a signed derivative. The frame alone loses it.

* `frame` constructs [CutCosLaw.Frame](cut-cos-law.md) from $q>0$,
  $x+r>0$ and $x\leq0$. The angular range, positive squared radius and
  sine equation are conclusions. The point $x=0$, $y\ne0$ is included.
* `away_frame` uses a strictly positive or strictly negative $T$ to
  obtain the denominator proof via `OrientationLaw.away`. It also
  proves $0<\delta$ by applying `CutCosLaw.strict` at tolerance zero
  to the constructed frame, since the test is then $2qT^2>0$.
* `path` uses the identical [angle](../roundoff/src/DihedralDifferentialPath.antt)
  at a point of a regular admissible path, with $x\leq0$ at that
  point. This is a value identity. It imposes no new derivative claim.
* When $x<0$ and $T=0$, the library half-angle formula is undefined.
  `on_cut` constructs the frame at zero directly from $qT^2=0$ and
  $x^2>0$. `endpoints` checks both conventions $\varphi=\pm\pi$.
  This does not assign a derivative at a cusp.

The resulting frames can enter `CutCosLaw.strict`, `decide` and
`positive_tolerance` under their own tolerance conditions. These are
local offsets from trans. A threefold torsion still needs period
selection. For example $\varphi=\pi/2$ gives $\delta=\pi/2$ but lies
only $\pi/6$ from the equivalent minimum at $\pi/3$. Coordinate
rounding, stored π, host `atan2`, dyadic arithmetic and the connection
to a live call remain outside these proofs.

## Falsification and replay

Use $A=(0,1,0)$, $B=(0,0,0)$, $C=(2,0,0)$ and vary $D$.
The [tests](../tests/test_cut_frame.py) also include an oblique axis,
translation, reflection and collapsed planes. The following mutations
change the mathematical statements.

| Declaration | Changed statement | Witness |
|---|---|---|
| `ordinate` | Omit $q$ in $W$ | $D=(2,-1,1)$ gives $W=16$, $T^2=4$. |
| `polar` | Use $x\geq0$ | $D=(2,1,1)$ gives $\delta=3\pi/4$, with the same sine square as $\pi/4$. |
| `magnitude` | Replace $\lvert y\rvert$ by $y$ | $D=(2,-4,-3)$ gives $y=-12$ and $r\sin\delta=12$. |
| `frame` | Reuse $W$ for $V$ | $D=(2,-4,3)$ gives $W=144$, $V=256$ and $\sin^2\delta=9/25$. |
| `path` | Add the absolute angle to π | Constant paths with $D=(2,-1,1)$ yield $7\pi/4$ outside the chart. |
| `on_cut` | Admit $x=0$ on the flat ray | $D=(3,0,0)$ gives $W=V=0$. |
| `away_frame` | Force zero offset off the cut | $D=(2,-4,3)$ gives a strictly positive zero-tolerance test. |

With `pub mod CutFrame` in the module header of `roundoff/src/Lib.antt`,
use the pinned toolchain from the repository root.

```sh
python3 -m pytest -q tests/test_cut_frame.py
cd roundoff
../../toolchain/rattle/build/cargo/release/antt report --no-cache src/CutFrame.antt
```

The checker uses the project's native natural-number extension. For
each negative control require a direct rejection of the named declaration
without relying on a rejected dependency. These checks cover the real
geometry and supply no timing or docking-quality evidence.
