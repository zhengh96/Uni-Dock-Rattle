"""Exact BF01 controls and a development-only Workspace::projected witness."""
from fractions import Fraction as Q
from pathlib import Path
import subprocess

from scripts.dev_dialect import render


ROOT = Path(__file__).resolve().parents[1]


def dot(x, y):
    return sum(a*b for a, b in zip(x, y, strict=True))


def mv(h, x):
    return tuple(dot(row, x) for row in h)


def update(h, s, y, *, crossed=True, full=True):
    u = mv(h, y)
    rho = Q(1, dot(s, y))
    f = rho * (1 + (rho if full else 1) * dot(y, u))
    return tuple(tuple(hij + f*s[i]*s[j] - rho*(
        s[i]*u[j] + s[j]*u[i] if crossed else s[i]*u[i] + s[j]*u[j])
        for j, hij in enumerate(row)) for i, row in enumerate(h))


def factored(h, s, y, x):
    # Apply (I - s yᵀ/c) H (I - y sᵀ/c) + s sᵀ/c to the vector.
    a = Q(dot(s, x), dot(s, y))
    w = mv(h, tuple(v - a*t for v, t in zip(x, y, strict=True)))
    b = a - Q(dot(y, w), dot(s, y))
    return tuple(v + b*t for v, t in zip(w, s, strict=True))


def test_missing_reciprocal_breaks_secant_and_positivity():
    h, s, y = ((1,),), (Q(1, 2),), (1,)
    assert mv(update(h, s, y), y) == factored(h, s, y, y) == s
    assert update(h, s, y, full=False) == ((0,),)
    assert update(h, (-1,), y) == ((-1,),)


def test_cross_terms_and_direction_bound():
    h, s, y = ((2, 1), (1, 3)), (1, 2), (1, Q(-1, 4))
    a = update(h, s, y)
    assert mv(a, y) == s and a[0][1] == a[1][0]
    assert mv(update(h, s, y, crossed=False), y) != s
    for x in (s, y, (1, 0), (0, 1), (-2, 1)):
        assert mv(a, x) == factored(h, s, y, x)
        k = 2 * (1 + Q(dot(y, mv(h, y)), dot(s, y)))
        assert 0 < dot(x, mv(h, x)) <= k * dot(x, mv(a, x))


def test_real_statement_and_call_order():
    source = (ROOT / "roundoff/src/BfgsForm.antt").read_text()
    for theorem in ("secant", "quadratic", "bound", "positive", "preserves", "missing_rho",
                    "rounded_zero"):
        assert f"pub {theorem} :" in source
    host = (ROOT / "physics/src/minimize.rs").read_text()
    statements = [
        "self.y[i] = self.trial_g[i] - self.g[i];",
        "self.direction[i] = self.trial[i] - x[i];",
        "let s = &self.direction;",
        "let curvature = product(s, &self.y);",
        "multiply(&self.h, &self.y, &mut self.hy);",
        "let rho = 1.0 / curvature;",
        "let factor = rho * (1.0 + rho * product(&self.y, &self.hy));",
        "crate::bfgs_entry(self.h[i*n+j], factor, rho, s[i], s[j], self.hy[i], self.hy[j])",
        "self.h[i*n+j] = h;",
        "self.h[j*n+i] = h;",
    ]
    offset = 0
    for text in statements:
        offset = host.index(text, offset) + len(text)
    assert "h + factor*s*t - rho*(s*b + t*a)" in (ROOT / "physics/src/lib.rt").read_text()


def test_binary64_boundary_through_workspace(tmp_path):
    # Add a reader in module scope so we can see H before a later reset.
    driver = r"""
pub fn entry(step: f64, first: f64, second: f64) -> f64 {
    let mut w = Workspace::new(1);
    let mut x = [-1.0];
    let r = w.projected(&mut x, 3, 0.0, f64::INFINITY,
        |x, g| {
            if x[0] == -1.0 {
                g[0] = -second - first;
                Some(2.0 * second)
            } else if x[0] == 0.0 {
                g[0] = -second;
                Some(second)
            } else {
                assert_eq!(x[0], step);
                g[0] = 0.0;
                Some(0.0)
            }
        },
        |x, _, z| { z[0] = if x[0] < 0.0 { 0.0 } else { step }; true }
    ).unwrap();
    assert_eq!((r.steps, r.evaluations, r.stop), (2, 3, Stop::Gradient));
    assert_eq!(w.y, [second]);
    assert_eq!(w.hy, [second / first]);
    assert_eq!(w.direction, [step]);
    w.h[0]
}
}
fn main() {
    for step in [0.5, 2.0f64.powi(-60)] {
        println!("{}", optimizer::entry(step, 1.0, 1.0).to_bits());
    }
    println!("{}", optimizer::entry(2.0f64.powi(-45), 2.0f64.powi(80), 2.0f64.powi(90)).to_bits());
}
"""
    code = tmp_path / "workspace.rs"
    binary = tmp_path / "workspace"
    host = (ROOT / "physics/src/minimize.rs").read_text()
    code.write_text(render(ROOT) + "\nmod optimizer {\n" + host + driver)
    subprocess.run(["rustc", "--edition=2024", "-C", "overflow-checks=yes",
                    "-O", code, "-o", binary], timeout=90, check=True)
    values = subprocess.check_output([binary], timeout=10, text=True).splitlines()
    assert list(map(int, values)) == [0x3FE0000000000000, 0, 0]
    tiny = Q(1, 2**60)
    assert factored(((1,),), (tiny,), (1,), (1,)) == (tiny,)


def test_zero_is_possible_inside_the_seven_entry_bounds():
    # All operations leading up to the factor are exact powers of two.
    h, s, y = Q(1, 2**80), Q(1, 2**45), 2**90
    rho, hy = 1 / (s*y), h*y
    f = float(rho) * (1. + float(rho * y * hy))
    assert (rho, hy, f) == (Q(1, 2**45), 1024, 1024.)
    assert max(h, rho, hy, f) <= 4096 and abs(s) <= 16
    correct = factored(((h,),), (s,), (y,), (1,))[0]
    assert correct == Q(1, 2**135)
    # The ideal entry evaluated on the rounded arguments is already zero.
    rounded_input_target = h + Q(f)*s*s - rho*(s*hy + s*hy)
    assert rounded_input_target == 0


def test_combined_bfgs_audit():
    from scripts.proof_audit import MUTATIONS

    assert "pub mod BfgsForm" in (ROOT / "roundoff/src/Lib.antt").read_text().splitlines()
    prefix = "DockRoundoff.BfgsForm."
    cases = [(name.removeprefix(prefix), old, new) for mod, name, old, new in MUTATIONS
             if mod == "roundoff" and name.startswith(prefix)]
    assert sorted(name for name, _, _ in cases) == [
        "bound", "cancel", "positive", "quadratic", "rounded_zero", "row_model"]
    source = (ROOT / "roundoff/src/BfgsForm.antt").read_text()
    assert all(source.count(old) == 1 and new != old for _, old, new in cases)
