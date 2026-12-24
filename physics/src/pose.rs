//! Local coordinates for a flexible ligand. Each minimization uses a new
//! rotation chart centered on its starting pose.
use crate::geometry::{add, cross, dot, length, scale, sub, Point};
use crate::topology::Torsion;
use std::f64::consts::{PI, TAU};
use std::sync::Arc;

pub fn wrap(x: f64) -> f64 {
    let t = x % TAU;
    if t > PI { t - TAU } else if t < -PI { t + TAU } else { t }
}

/// Signed geodesic displacement from the nearest allowed point on the circle.
/// The first encountered endpoint wins a tie.
pub fn displacement(theta: f64, ranges: &[(f64, f64)]) -> f64 {
    if ranges.is_empty() { return 0.0; }
    let mut result = TAU;
    let x = wrap(theta);
    for &(lo, hi) in ranges {
        if lo <= x && x <= hi { return 0.0; }
        for endpoint in [lo, hi] {
            let d = wrap(x - endpoint);
            if d.abs() < result.abs() { result = d; }
        }
    }
    result
}

#[derive(Clone, Copy)]
pub(crate) struct Rotation {
    omega: Point,
    sinc: f64,
    cosc: f64,
    jac: f64,
}

impl Rotation {
    pub(crate) fn new(omega: Point) -> Self {
        let rr = dot(omega, omega);
        let (sinc, cosc, jac) = if rr < 1.0e-4 {
            (1.0 + rr * (-1.0/6.0 + rr * (1.0/120.0 - rr/5040.0)),
             0.5 + rr * (-1.0/24.0 + rr * (1.0/720.0 - rr/40320.0)),
             1.0/6.0 + rr * (-1.0/120.0 + rr * (1.0/5040.0 - rr/362880.0)))
        } else {
            let r = rr.sqrt();
            let (sin, cos) = r.sin_cos();
            (sin / r, (1.0 - cos) / rr, (1.0 - sin / r) / rr)
        };
        Self { omega, sinc, cosc, jac }
    }

    #[inline]
    fn change(self, v: Point) -> Point {
        let p = cross(self.omega, v);
        add(scale(self.sinc, p), scale(self.cosc, cross(self.omega, p)))
    }

    #[inline]
    pub(crate) fn apply(self, v: Point) -> Point {
        add(v, self.change(v))
    }

    /// Transpose of the SO(3) left Jacobian applied to world-frame torque.
    fn pullback(self, torque: Point) -> Point {
        let p = cross(self.omega, torque);
        add(torque, sub(scale(self.jac, cross(self.omega, p)), scale(self.cosc, p)))
    }
}

#[derive(Clone)]
pub struct Pose {
    pub xyz: Vec<Point>,
    pub center: Point,
    pub angles: Vec<f64>,
    plan: Arc<ProjectionPlan>,
    forward: Option<Box<Forward>>,
}

fn axis(t: &Torsion, x: &[Point]) -> Option<(Point, f64)> {
    let v = sub(x[t.atoms[2]], x[t.atoms[1]]);
    let norm = length(v);
    if !(norm > 1.0e-10 && norm.is_finite()) { return None; }
    let sign = if t.mobile.contains(&t.atoms[0]) && !t.mobile.contains(&t.atoms[3]) { -1.0 } else { 1.0 };
    let factor = sign / norm;
    Some((scale(factor, v), factor))
}

/// A sufficient condition for commuting two twists. Either their writes
/// affect neither the other axis nor its writes, or one twist transforms
/// the entire other frame rigidly while its own axis stays fixed.
#[derive(Clone, Copy, Default)]
struct Scope {
    axis: u64,
    writes: u64,
}

fn commute(a: &[Scope], b: &[Scope]) -> bool {
    let (mut separate, mut outer_a, mut outer_b) = (true, true, true);
    for (p, q) in a.iter().zip(b) {
        let x = p.axis | p.writes;
        let y = q.axis | q.writes;
        separate &= p.writes & y == 0 && q.writes & x == 0;
        outer_a &= y & !x == 0 && q.writes & p.axis == 0;
        outer_b &= x & !y == 0 && p.writes & q.axis == 0;
    }
    separate || outer_a || outer_b
}

pub(crate) fn direct_projection(torsions: &[Torsion], atoms: usize) -> bool {
    if torsions.len() < 2 { return true; }
    let width = atoms.div_ceil(64);
    let count = width * torsions.len();
    let mut local = [Scope::default(); 32];
    let mut heap;
    let masks = if count <= local.len() {
        &mut local[..count]
    } else {
        heap = vec![Scope::default(); count];
        heap.as_mut_slice()
    };
    for (j, t) in torsions.iter().enumerate() {
        let (prior, tail) = masks.split_at_mut(j * width);
        let row = &mut tail[..width];
        for &i in &t.mobile {
            row[i / 64].writes |= 1 << (i % 64);
        }
        for &i in &t.atoms[1..3] {
            row[i / 64].axis |= 1 << (i % 64);
            row[i / 64].writes &= !(1 << (i % 64));
        }
        if prior.chunks_exact(width).any(|p| !commute(p, row)) { return false; }
    }
    true
}

/// Share the immutable classification across clones of the same ligand.
struct ProjectionPlan {
    torsions: Vec<Torsion>,
    direct: bool,
}

impl ProjectionPlan {
    fn new(torsions: &[Torsion], atoms: usize) -> Self {
        Self { torsions: torsions.to_vec(), direct: direct_projection(torsions, atoms) }
    }

    fn matches(&self, torsions: &[Torsion]) -> bool {
        self.torsions.len() == torsions.len() && self.torsions.iter().zip(torsions).all(|(a, b)| {
            a.atoms == b.atoms && a.mobile == b.mobile &&
                (self.direct || (a.start.to_bits() == b.start.to_bits() &&
                    a.ranges.len() == b.ranges.len() && a.ranges.iter().zip(&b.ranges).all(|(x,y)| {
                        x.0.to_bits() == y.0.to_bits() && x.1.to_bits() == y.1.to_bits()
                    })))
        })
    }
}

fn same_words(a: &[f64], b: &[f64]) -> bool {
    a.len() == b.len() && a.iter().zip(b).all(|(x, y)| x.to_bits() == y.to_bits())
}

/// Only coupled twists need their intermediate frames. Public pose fields
/// remain writable, so check their final words before using these frames.
#[derive(Clone, Default)]
struct Forward {
    frames: Vec<(Option<(Point, f64)>, usize)>,
    arms: Vec<Point>,
    xyz: Vec<Point>,
    center: Point,
    angles: Vec<f64>,
    fixed: bool,
    step: Vec<f64>,
}

impl Forward {
    fn record(&mut self, t: &Torsion, xyz: &[Point]) {
        // Both axis endpoints are fixed by this turn, including a zero step.
        self.frames.push((axis(t, xyz), self.arms.len()));
        let pivot = xyz[t.atoms[2]];
        for &i in &t.mobile {
            if i != t.atoms[1] && i != t.atoms[2] {
                self.arms.push(sub(xyz[i], pivot));
            }
        }
    }

    fn matches(&self, pose: &Pose, fixed: bool, step: &[f64]) -> bool {
        self.fixed == fixed && same_words(&self.step, step) &&
            same_words(&self.center, &pose.center) && same_words(&self.angles, &pose.angles) &&
            self.xyz.len() == pose.xyz.len() && self.xyz.iter().zip(&pose.xyz).all(|(x,y)| same_words(x,y))
    }
}

/// Pull the gradient back through the final rigid turn, then through
/// the recorded frames. Never infer an axis length from inverse rotations.
fn reverse_twists(torsions: &[Torsion], forward: &Forward, gradients: &[Point],
                  out: &mut [f64]) -> Option<()> {
    let mut g = gradients.to_vec();
    let mut steps = forward.step.as_slice();
    if !forward.fixed {
        let inverse = Rotation::new([-steps[3], -steps[4], -steps[5]]);
        for v in &mut g { *v = inverse.apply(*v); }
        steps = &steps[6..];
    }
    for (j, t) in torsions.iter().enumerate().rev() {
        let (b, c) = (t.atoms[1], t.atoms[2]);
        let (frame, mut k) = forward.frames[j];
        let (u, factor) = frame?;
        let inverse = Rotation::new(scale(-wrap(steps[j]), u));
        let mut torque = [0.0; 3];
        let mut force = [0.0; 3];
        for &i in &t.mobile {
            if i == b || i == c { continue; }
            torque = add(torque, cross(forward.arms[k], g[i]));
            k += 1;
            force = add(force, g[i]);
            g[i] = inverse.apply(g[i]);
        }
        out[j] = dot(u, torque);
        // For a tilt w = u × du, dR = [w]R - R[w]. The resulting moment
        // is (I-Rᵀ) torque. The pivot also receives (I-Rᵀ) force.
        let tilt = scale(factor, cross(u, inverse.change(torque)));
        g[b] = sub(g[b], tilt);
        g[c] = add(g[c], sub(tilt, inverse.change(force)));
    }
    Some(())
}

impl Pose {
    pub fn initial(x: &[Point], torsions: &[Torsion]) -> Self {
        let mut sum = [0.0; 3];
        for &p in x { sum = add(sum, p); }
        Self {
            xyz: x.to_vec(), center: scale(1.0 / x.len() as f64, sum),
            angles: torsions.iter().map(|t| wrap(t.start)).collect(),
            plan: Arc::new(ProjectionPlan::new(torsions, x.len())),
            forward: None,
        }
    }

    pub fn twist(&mut self, j: usize, t: &Torsion, angle: f64) -> Option<()> {
        self.forward = None;
        let d = wrap(angle);
        if d == 0.0 { return Some(()); }
        let pivot = self.xyz[t.atoms[2]];
        let rot = Rotation::new(scale(d, axis(t, &self.xyz)?.0));
        for &i in &t.mobile {
            if i == t.atoms[1] || i == t.atoms[2] { continue; }
            self.xyz[i] = add(pivot, rot.apply(sub(self.xyz[i], pivot)));
        }
        self.angles[j] = wrap(self.angles[j] + d);
        Some(())
    }

    pub fn rigid(&mut self, center: Point, omega: Point) {
        self.forward = None;
        // Recentring and undoing the shift can move a coordinate by an ulp.
        // The initial line-search energy must belong to the stored pose.
        if omega == [0.0; 3] && center == self.center { return; }
        let rot = Rotation::new(omega);
        for p in &mut self.xyz {
            *p = add(center, rot.apply(sub(*p, self.center)));
        }
        self.center = center;
    }

    /// Parametrize a trial pose by a tangent displacement from the same base
    /// for every evaluation. Rejected steps never mutate the accepted state.
    pub fn trial(&mut self, base: &Self, torsions: &[Torsion], fixed: bool, u: &[f64]) -> Option<()> {
        let offset = if fixed { 0 } else { 6 };
        let previous = self.forward.take();
        if !self.plan.matches(torsions) {
            self.plan = Arc::new(ProjectionPlan::new(torsions, base.xyz.len()));
        }
        let mut forward = (!self.plan.direct).then(|| {
            let mut f = previous.unwrap_or_default();
            f.frames.clear();
            f.arms.clear();
            f
        });
        self.xyz.copy_from_slice(&base.xyz);
        self.angles.copy_from_slice(&base.angles);
        self.center = base.center;
        for (j, t) in torsions.iter().enumerate() {
            self.twist(j, t, u[offset+j])?;
            if let Some(f) = &mut forward { f.record(t, &self.xyz); }
        }
        if !fixed {
            self.rigid(add(base.center, [u[0], u[1], u[2]]), [u[3], u[4], u[5]]);
        }
        if let Some(f) = &mut forward {
            f.xyz.clone_from(&self.xyz);
            f.center = self.center;
            f.angles.clone_from(&self.angles);
            f.fixed = fixed;
            f.step.clear();
            f.step.extend_from_slice(u);
        }
        self.forward = forward;
        Some(())
    }

    /// A commuting twist can be applied last, so its final-frame torque
    /// suffices. Keep the penalty reduction in forward order on both paths.
    pub fn project(&self, torsions: &[Torsion], fixed: bool, u: &[f64], g: &[Point],
                   out: &mut [f64], penalty: f64) -> Option<f64> {
        if !self.plan.matches(torsions) { return None; }
        if !self.plan.direct && !self.forward.as_ref()?.matches(self, fixed, u) {
            return None;
        }
        let mut e = 0.0;
        let offset = if fixed { 0 } else { 6 };
        if !fixed {
            let mut shift = [0.0; 3];
            let mut torque = [0.0; 3];
            for (i, &v) in g.iter().enumerate() {
                shift = add(shift, v);
                torque = add(torque, cross(sub(self.xyz[i], self.center), v));
            }
            let r = Rotation::new([u[3], u[4], u[5]]);
            out[..3].copy_from_slice(&shift);
            out[3..6].copy_from_slice(&r.pullback(torque));
        }
        let direct = self.plan.direct;
        if !direct {
            reverse_twists(torsions, self.forward.as_ref()?, g, &mut out[offset..])?;
        }
        for (j, t) in torsions.iter().enumerate() {
            let derivative = if direct {
                let mut torque = [0.0; 3];
                let pivot = self.xyz[t.atoms[2]];
                for &i in &t.mobile {
                    if i == t.atoms[1] || i == t.atoms[2] { continue; }
                    torque = add(torque, cross(sub(self.xyz[i], pivot), g[i]));
                }
                dot(axis(t, &self.xyz)?.0, torque)
            } else {
                out[offset+j]
            };
            let d = displacement(self.angles[j], &t.ranges);
            out[offset+j] = derivative + 2.0 * penalty * d;
            e += penalty * d * d;
        }
        Some(e)
    }
}
