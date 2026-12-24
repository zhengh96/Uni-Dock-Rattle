//! Torsional penalties on a signed dihedral. All angles in this module use radians.
use crate::geometry::{cross, dot, Point};
use std::f64::consts::PI;

#[derive(Clone, Copy)]
pub struct Penalty {
    pub atoms: [usize; 4],
    pub kind: u8,
    pub tolerance: f64,
    pub share: f64,
}

/// Return phi in [-pi, pi] and its Cartesian derivatives. The middle gradients
/// follow from projecting the endpoint displacements onto the central axis.
pub fn dihedral(q: [Point; 4]) -> Option<(f64, [Point; 4])> {
    let [ax, ay, az] = q[0];
    let [bx, by, bz] = q[1];
    let [cx, cy, cz] = q[2];
    let [dx, dy, dz] = q[3];
    let (u, v, w, a, b, (v2, a2, b2), skip) = crate::dihedral_frame(
        ax, ay, az, bx, by, bz, cx, cy, cz, dx, dy, dz);
    if skip { return None; }
    let u = [u.0, u.1, u.2];
    let v = [v.0, v.1, v.2];
    let w = [w.0, w.1, w.2];
    let a = [a.0, a.1, a.2];
    let b = [b.0, b.1, b.2];
    let (l, _, _, _, _, first, last, _, mid_b, mid_c) = crate::dihedral_jacobian(
        v2, a2, b2, dot(u, v), dot(w, v), a[0], a[1], a[2], b[0], b[1], b[2]);
    let phi = (dot(cross(a, b), v) / l).atan2(dot(a, b));
    Some((phi, [[first.0, first.1, first.2], [mid_b.0, mid_b.1, mid_b.2],
                [mid_c.0, mid_c.1, mid_c.2], [last.0, last.1, last.2]]))
}

// Exact tests only on provisional restorations. Balanced base-2^32
// arithmetic is confined to this cold path. See docs/peak-cone-check.md.
mod central {
    use super::Point;

    struct Dyad {
        base: i32,
        limbs: Vec<i128>,
    }

    impl Dyad {
        fn new(base: i32, mut limbs: Vec<i128>) -> Self {
            let mut carry = 0_i128;
            for digit in &mut limbs {
                let n = *digit + carry;
                carry = (n + (1_i128 << 31)) >> 32;
                *digit = n - (carry << 32);
            }
            while carry != 0 {
                let next = (carry + (1_i128 << 31)) >> 32;
                limbs.push(carry - (next << 32));
                carry = next;
            }
            while limbs.last() == Some(&0) { limbs.pop(); }
            Self { base, limbs }
        }

        fn word(x: f64) -> Self {
            let bits = x.to_bits();
            let exp = ((bits >> 52) & 2047) as i32;
            let m = (bits & ((1_u64 << 52) - 1)) | if exp > 0 { 1_u64 << 52 } else { 0 };
            let e = exp.max(1) - 1075;
            let signed = if bits >> 63 == 0 { m as i128 } else { -(m as i128) };
            Self::new(e >> 5, vec![signed << (e & 31)])
        }

        fn top(&self) -> i128 { self.limbs.last().copied().unwrap_or(0) }

        fn combine(&self, b: &Self, sign: i128) -> Self {
            let base = self.base.min(b.base);
            let i = (self.base - base) as usize;
            let j = (b.base - base) as usize;
            let mut digits = vec![0_i128; (i + self.limbs.len()).max(j + b.limbs.len())];
            for k in 0..self.limbs.len() { digits[i+k] = self.limbs[k]; }
            for k in 0..b.limbs.len() { digits[j+k] += sign * b.limbs[k]; }
            Self::new(base, digits)
        }

        fn mul(&self, b: &Self) -> Self {
            let mut digits = vec![0_i128; self.limbs.len() + b.limbs.len()];
            for (i, &x) in self.limbs.iter().enumerate() {
                if x != 0 {
                    for (j, &y) in b.limbs.iter().enumerate() { digits[i+j] += x*y; }
                }
            }
            Self::new(self.base + b.base, digits)
        }
    }

    type Vector = [Dyad; 3];

    fn minus(a: Point, b: Point) -> Vector {
        let component = |i: usize| Dyad::word(a[i]).combine(&Dyad::word(b[i]), -1);
        [component(0), component(1), component(2)]
    }

    fn cross(a: &Vector, b: &Vector) -> Vector {
        let minor = |i: usize, j: usize| a[i].mul(&b[j]).combine(&a[j].mul(&b[i]), -1);
        [minor(1,2), minor(2,0), minor(0,1)]
    }

    fn dot(a: &Vector, b: &Vector) -> Dyad {
        a[0].mul(&b[0]).combine(&a[1].mul(&b[1]), 1).combine(&a[2].mul(&b[2]), 1)
    }

    pub(super) struct Frame {
        pub(super) sign: i8,
        a: Vector,
        b: Vector,
        axis: Dyad,
        aa: Dyad,
        bb: Dyad,
        uv: Dyad,
        wv: Dyad,
    }

    /// Require a valid frame with positive cosine and |tan(phi)| strictly
    /// inside the remaining half-width. This is sufficient, not necessary.
    #[cold]
    pub(super) fn side(points: [Point; 4], tolerance: f64) -> Option<Frame> {
        let half = std::f64::consts::PI / 3.0;
        if !(0.0 <= tolerance && tolerance < half)
            || points.iter().flatten().any(|x| !x.is_finite()) {
            return None;
        }
        let [p, q, r, s] = points;
        let u = minus(q, p);
        let v = minus(r, q);
        let w = minus(s, r);
        let a = cross(&u, &v);
        let b = cross(&v, &w);
        let x = dot(&a, &b);
        let t = dot(&a, &w);
        if x.top() <= 0 || t.top() == 0 { return None; }
        let axis = dot(&v, &v);
        let aa = dot(&a, &a);
        let bb = dot(&b, &b);
        let limit = Dyad::word(1.0e-16);
        if axis.combine(&limit, -1).top() <= 0
            || aa.combine(&limit, -1).top() <= 0
            || bb.combine(&limit, -1).top() <= 0 {
            return None;
        }
        let h = Dyad::word(half).combine(&Dyad::word(tolerance), -1);
        let bound = h.mul(&x);
        let y2 = t.mul(&t).mul(&axis);
        if bound.mul(&bound).combine(&y2, -1).top() <= 0 { return None; }
        Some(Frame {
            sign: if t.top() < 0 { -1 } else { 1 },
            a, b, axis, aa, bb, uv: dot(&u, &v), wv: dot(&w, &v),
        })
    }

    // Multiply all four derivative rows by |v| |a|² |b|². The
    // resulting numerators and the squared denominator are dyadic.
    fn numerators(f: &Frame, i: usize) -> [Dyad; 4] {
        let a = f.a[i].mul(&f.bb);
        let b = f.b[i].mul(&f.aa);
        let head = f.axis.mul(&a);
        let tail = f.axis.mul(&b);
        let shift = f.uv.mul(&a).combine(&f.wv.mul(&b), 1);
        let second = head.combine(&shift, 1);
        let third = shift.combine(&tail, 1);
        let zero = Dyad::word(0.0);
        [zero.combine(&head, -1), second, zero.combine(&third, -1), tail]
    }

    #[cold]
    pub(super) fn checked_side(points: [Point; 4], tolerance: f64, jac: [Point; 4]) -> Option<i8> {
        let f = side(points, tolerance)?;
        if jac.iter().flatten().any(|x| !x.is_finite()) { return None; }
        let area = f.aa.mul(&f.bb);
        let d = f.axis.mul(&area.mul(&area));
        let mut actual = Dyad::word(0.0);
        let mut exact = Dyad::word(0.0);
        let mut alignment = Dyad::word(0.0);
        for i in 0..3 {
            let n = numerators(&f, i);
            for j in 0..4 {
                let y = Dyad::word(jac[j][i]);
                actual = actual.combine(&y.mul(&y), 1);
                exact = exact.combine(&n[j].mul(&n[j]), 1);
                alignment = alignment.combine(&y.mul(&n[j]), 1);
            }
        }
        if alignment.top() <= 0 { return None; }
        // Clear the positive square root only after checking the sign.
        // The squared relative error must be at most 2^-64.
        let allowance = Dyad::new(-2, vec![1]).mul(&exact);
        let rhs = d.mul(&actual).combine(&exact, 1).combine(&allowance, -1);
        let twice = alignment.combine(&alignment, 1);
        let lhs = d.mul(&twice.mul(&twice));
        if lhs.combine(&rhs.mul(&rhs), -1).top() < 0 { return None; }
        Some(f.sign)
    }
}

/// Input validation guarantees kind ∈ {0,1,2}, a nonnegative share and tolerance
/// below half the period for the piecewise potentials.
pub fn potential(p: Penalty, phi: f64) -> (f64, f64) {
    let (energy, rate, _) = evaluate(p, phi);
    (energy, rate)
}

// A recovered slope is provisional until every Cartesian write is finite.
fn evaluate(p: Penalty, phi: f64) -> (f64, f64, bool) {
    if p.kind == 2 {
        return (p.share * 0.5 * (1.0 - phi.cos()), p.share * 0.5 * phi.sin(), false);
    }
    let period = if p.kind == 0 { PI } else { 2.0 * PI / 3.0 };
    let x = phi - period * (phi / period).round();
    let (width, height, energy, rate, _) = crate::strain_ramp(
        x.abs(), x < 0.0, 0.5 * period, p.tolerance, p.share, p.kind == 0);
    if p.kind == 1 && height == width {
        let corrected = crate::recover_peak(x.abs(), !(x < 0.0), width, height, p.share, rate);
        return (energy, corrected, corrected != rate);
    }
    (energy, rate, false)
}

// Parsed dihedrals have four distinct destinations. Stage a correction
// before committing it so a failed late addition cannot leave a partial row.
fn try_correction(g: &mut [Point], a: [usize; 4], jac: [Point; 4], weight: f64, rate: f64,
                  before_commit: impl FnOnce(&[Point])) -> bool {
    let mut next = [[0.; 3]; 4];
    for j in 0..4 {
        let [gx, gy, gz] = g[a[j]];
        let [jx, jy, jz] = jac[j];
        let (_, _, _, _, x, y, z) = crate::strain_write(weight, rate, jx, jy, jz, gx, gy, gz);
        if !x.is_finite() || !y.is_finite() || !z.is_finite() { return false; }
        next[j] = [x, y, z];
    }
    before_commit(g);
    for j in 0..4 { g[a[j]] = next[j]; }
    true
}

/// Apply one validated penalty with four distinct sites. With a gradient,
/// report the rate actually used for all four writes. Without one, the
/// rate is provisional. A skipped frame leaves both accumulators untouched.
#[inline]
pub fn strain_row(p: Penalty, xyz: &[Point], gradient: Option<&mut [Point]>, weight: f64,
                  total: &mut f64) -> Option<(f64, f64, [Point; 4])> {
    apply_row(p, xyz, gradient, weight, total, true, |_| {})
}

/// Replay a row under the original saturated-rate rule.
pub fn original_row(p: Penalty, xyz: &[Point], gradient: &mut [Point], weight: f64,
                    total: &mut f64) -> Option<(f64, f64, [Point; 4])> {
    apply_row(p, xyz, Some(gradient), weight, total, false, |_| {})
}

#[inline]
fn apply_row(p: Penalty, xyz: &[Point], gradient: Option<&mut [Point]>, weight: f64,
             total: &mut f64, recover: bool, before_commit: impl FnOnce(&[Point]))
             -> Option<(f64, f64, [Point; 4])> {
    let a = p.atoms;
    let q = [xyz[a[0]], xyz[a[1]], xyz[a[2]], xyz[a[3]]];
    let (phi, jac) = dihedral(q)?;
    let (energy, mut derivative, restored) = evaluate(p, phi);
    *total = crate::accumulate(*total, energy);
    if let Some(g) = gradient {
        if restored && recover {
            if phi.abs() < PI / 3.0 {
                if let Some(s) = central::checked_side(q, p.tolerance, jac) {
                    if (s < 0) != (phi < 0.0) {
                        derivative = evaluate(p, -phi).1;
                    }
                    if try_correction(g, a, jac, weight, derivative, before_commit) {
                        return Some((energy, derivative, jac));
                    }
                }
            }
        }
        // A saturated row originally returned positive zero.
        if restored { derivative = 0.0; }
        for j in 0..4 {
            let [gx, gy, gz] = g[a[j]];
            let [jx, jy, jz] = jac[j];
            let (_, _, _, _, x, y, z) = crate::strain_write(weight, derivative, jx, jy, jz, gx, gy, gz);
            g[a[j]] = [x, y, z];
        }
    }
    Some((energy, derivative, jac))
}

pub fn strain(penalties: &[Penalty], xyz: &[Point], mut gradient: Option<&mut [Point]>, weight: f64) -> f64 {
    let mut total = 0.0;
    let mut checkpoint = None;
    for (index, &p) in penalties.iter().enumerate() {
        let _ = apply_row(p, xyz, gradient.as_deref_mut(), weight, &mut total, true, |field| {
            if checkpoint.is_none() {
                checkpoint = Some((index, field.to_vec()));
            }
        });
    }
    // A later ordinary write can overflow only in the corrected history.
    // Recompute that suffix in the original order, preserving the subtotal.
    if let (Some((start, saved)), Some(g)) = (checkpoint, gradient) {
        if g.iter().flatten().any(|v| !v.is_finite()) {
            g.copy_from_slice(&saved);
            let mut ignored = 0.;
            for &p in &penalties[start..] {
                let _ = original_row(p, xyz, g, weight, &mut ignored);
            }
        }
    }
    total
}
