//! The search objective is differentiated in Cartesian coordinates before
//! projection to a rigid displacement and individual bond rotations.
use crate::accumulate;
use crate::geometry::{add, cross, dot, length, scale, separation, sub, Point};
use crate::score::{angle, ContactAngle, Ligand, Pocket, Receptor};
use crate::torsion::strain;
use crate::vina::Weights;

#[derive(Clone, Copy)]
pub struct Anchor {
    pub atom: usize,
    pub target: Point,
    pub strength: f64,
    pub width_squared: f64,
}

pub struct Ring {
    pub indices: Vec<usize>,
    pub target: Point,
    pub normal: Point,
    pub strength: f64,
}

#[derive(Clone, Copy)]
pub struct RingWeights {
    pub k: f64,
    pub slope: f64,
    pub midpoint: f64,
}

pub const RING: RingWeights = RingWeights { k: 30.0, slope: 3.0, midpoint: 1.0 };

impl Ring {
    /// In real arithmetic reversing the cycle preserves the squared alignment
    /// and its gradient. The two traversal orders can round differently.
    pub fn add_gradient(&self, x: &[Point], g: &mut [Point], w: RingWeights, k: f64) -> f64 {
        let ids = &self.indices;
        let m = ids.len();
        let inv = 1.0 / m as f64;
        let mut center = [0.0; 3];
        for &i in ids { center = add(center, x[i]); }
        center = scale(inv, center);
        let mut area = [0.0; 3];
        for j in 0..m {
            let a = sub(x[ids[j]], center);
            let b = sub(x[ids[(j+1) % m]], center);
            area = add(area, cross(a, b));
        }
        let norm = length(area);
        if norm < 1e-6 { return 0.0; }
        let n = scale(1.0 / norm, area);
        let cosine = dot(n, self.normal);
        let offset = sub(center, self.target);
        let d = length(offset);
        let z = w.slope * (d - w.midpoint);
        let t = (-z.abs()).exp();
        let f = if z >= 0.0 { t / (1.0 + t) } else { 1.0 / (1.0 + t) };
        let a = -self.strength * k * w.k;
        let e = a * f * cosine * cosine;
        let force = -a * w.slope * cosine * cosine * t / ((1.0 + t) * (1.0 + t));
        let shared = radial_gradient(d, force * inv, offset);
        let tangent = scale(2.0 * a * f * cosine / norm, sub(self.normal, scale(cosine, n)));
        for j in 0..m {
            let i = ids[j];
            let chord = sub(x[ids[(j+m-1) % m]], x[ids[(j+1) % m]]);
            g[i] = [
                crate::ring_write(g[i][0], shared[0], tangent[1], tangent[2], chord[1], chord[2]).2,
                crate::ring_write(g[i][1], shared[1], tangent[2], tangent[0], chord[2], chord[0]).2,
                crate::ring_write(g[i][2], shared[2], tangent[0], tangent[1], chord[0], chord[1]).2,
            ];
        }
        e
    }
}

#[derive(Clone, Copy)]
pub enum Bias {
    Off,
    Gaussian(f64),
    Alignment(f64),
}

impl Bias {
    pub fn accumulate(self, rows: &[Anchor], lig: &Ligand, x: &[Point], g: &mut [Point]) -> f64 {
        if let Self::Off = self { return 0.0; }
        let mut energy = 0.0;
        for row in rows {
            let i = row.atom;
            let (delta, rr) = separation(x[i], row.target);
            let (e, gradient) = match self {
                Self::Off => (0.0, [0.0; 3]),
                Self::Gaussian(k) => {
                    let amplitude = k * row.strength;
                    let factor = (-rr / row.width_squared).exp();
                    let e = amplitude * factor;
                    let slope = if e.abs() > f64::MAX / 2.0 && row.width_squared >= 1.0 {
                        -2.0 * (e / row.width_squared)
                    } else {
                        -2.0 * e / row.width_squared
                    };
                    // Normalize before squaring for subnormal widths. The scalar
                    // slope may overflow while every Cartesian component fits.
                    if row.width_squared < f64::MIN_POSITIVE || !slope.is_finite()
                        || (amplitude != 0.0 && (factor < f64::MIN_POSITIVE
                            || e.abs() < f64::MIN_POSITIVE || slope.abs() < f64::MIN_POSITIVE)) {
                        let a = crate::narrow_gaussian(delta[0], delta[1], delta[2],
                                                       row.width_squared, amplitude);
                        (a.8, [a.9, a.10, a.11])
                    } else {
                        (e, scale(slope, delta))
                    }
                }
                Self::Alignment(k) => {
                    let weight = if lig.sites[i].kind == 0 { 0.1 } else { 30.0 };
                    let (r, _, t, e) = crate::alignment_at(rr, k * row.strength * weight);
                    let slope = if r > 0.0 { 3.0 * e * t / ((1.0 + t) * r) } else { 0.0 };
                    (e, scale(slope, delta))
                }
            };
            energy = accumulate(energy, e);
            g[i] = add(g[i], gradient);
        }
        energy
    }
}

#[inline]
fn add_components(a: Point, b: Point) -> Point {
    [accumulate(a[0], b[0]), accumulate(a[1], b[1]), accumulate(a[2], b[2])]
}

pub struct Search<'a> {
    pub rec: &'a Receptor,
    pub lig: &'a Ligand,
    pub weights: Weights,
    pub angular: bool,
    pub inner: Option<Pocket>,
    pub anchors: &'a [Anchor],
    pub rings: &'a [Ring],
    pub ring_weights: RingWeights,
    pub bias: Bias,
}

#[inline]
fn update_attachment(old: Point, angular: f64, derivative: Point) -> Point {
    [
        crate::gradient_update(old[0], 0.0, angular, derivative[0], false).2,
        crate::gradient_update(old[1], 0.0, angular, derivative[1], false).2,
        crate::gradient_update(old[2], 0.0, angular, derivative[2], false).2,
    ]
}

#[inline]
fn radial_gradient(r: f64, derivative: f64, delta: Point) -> Point {
    let (_, x, y, z) = crate::radial_projection(r, derivative, delta[0], delta[1], delta[2]);
    [x, y, z]
}

impl Search<'_> {
    pub fn cartesian(&self, x: &[Point], g: &mut [Point]) -> f64 {
        self.cartesian_observed(x, g, |_, _, _| {}, |_, _, _, _| {})
    }

    /// One event per energy addition from a pair. The first field is true
    /// for an internal contact. Before each query's contacts, report the
    /// original ligand index, grid choice, wall energy and initial gradient.
    pub fn cartesian_observed<F, R>(&self, x: &[Point], g: &mut [Point],
                                     mut observe: F, mut route: R) -> f64
    where F: FnMut(bool, usize, usize), R: FnMut(usize, bool, f64, Point) {
        let rec = self.rec;
        let lig = self.lig;
        // The upstream CPU uses aromatic and polar environment terms only for reranking.
        let w = Weights { arom_contact: 0.0, polar_env: 0.0, ..self.weights };
        let mut energy = 0.0;
        let mut sum = [0.0; 3];
        let mut n = 0usize;
        g.fill([0.0; 3]);
        for (i, a) in lig.sites.iter().enumerate() {
            if a.kind == 0 { continue; }
            sum = add_components(sum, x[i]);
            n += 1;
            let (wall, mut local) = rec.pocket.wall(x[i], 10.0);
            energy = accumulate(energy, wall);
            let (row, indexed) = rec.candidate_row(x[i]);
            route(i, indexed, wall, local);
            for &j in row {
                let q = rec.xyz[j];
                let (_, d2) = separation(x[i], q);
                if !crate::cutoff::inside(x[i], q, d2) { continue; }
                let b = &rec.sites[j];
                let (r, radii, gap) = crate::contact_surface(d2, a.radius, b.radius);
                let (hydro, aromatic, bond) = a.contact_flags(b);
                let d = if crate::angle_gate(self.angular, bond, r, radii) {
                    angle(a, x[i], x, b, q, &rec.xyz)
                } else {
                    ContactAngle { weight: 1.0, ligand_gradient: [0.0; 3], attached: None }
                };
                let (((_, _, (e, _, angular)), _), sx, sy, sz) = crate::cartesian_step(
                    gap, w.gauss1, w.gauss2, w.repulsion, w.hydrophobic,
                    w.arom_contact, w.hbond, d.weight, hydro, aromatic, bond, r, w.elec,
                    a.charge, b.charge, w.elec_charged_scale, a.charged,
                    x[i][0], x[i][1], x[i][2], q[0], q[1], q[2],
                    local[0], local[1], local[2], d.ligand_gradient[0], d.ligand_gradient[1], d.ligand_gradient[2]);
                energy = accumulate(energy, e);
                observe(false, i, j);
                local = [sx.2, sy.2, sz.2];
                if angular != 0.0 {
                    if let Some((k, derivative)) = d.attached {
                        g[k] = update_attachment(g[k], angular, derivative);
                    }
                }
            }
            // An earlier donor can already have added a cone gradient to this site.
            g[i] = add(g[i], local);
        }
        if let Some(inner) = self.inner {
            if n > 0 {
                let (_, _, _, score, share) = crate::centroid_step(
                    n as f64, sum[0], sum[1], sum[2],
                    inner.low[0], inner.low[1], inner.low[2],
                    inner.high[0], inner.high[1], inner.high[2], 10.0, energy);
                energy = score;
                for (i, a) in lig.sites.iter().enumerate() {
                    if a.kind != 0 { g[i] = add_components(g[i], [share.0, share.1, share.2]); }
                }
            }
        }
        // Internal contacts use the search radial terms without intermolecular
        // charge, aromatic contact or directional corrections.
        for &(i,j) in &lig.pairs {
            let (_, d2) = separation(x[i], x[j]);
            if !crate::cutoff::inside(x[i], x[j], d2) { continue; }
            let a = &lig.sites[i];
            let b = &lig.sites[j];
            let (r, _, gap) = crate::contact_surface(d2, a.radius, b.radius);
            let (hydro, aromatic, bond) = a.contact_flags(b);
            let (_, score, left, right) = crate::internal_step(
                gap, w.gauss1, w.gauss2, w.repulsion, w.hydrophobic,
                w.hbond, hydro, aromatic, bond, w.intra, r,
                x[i][0], x[i][1], x[i][2], x[j][0], x[j][1], x[j][2],
                energy, g[i][0], g[i][1], g[i][2], g[j][0], g[j][1], g[j][2], i == j);
            energy = score;
            observe(true, i, j);
            g[i] = [left.0, left.1, left.2];
            g[j] = [right.0, right.1, right.2];
        }
        energy = accumulate(energy, self.bias.accumulate(self.anchors, lig, x, g));
        if let Bias::Alignment(k) = self.bias {
            for ring in self.rings {
                energy = accumulate(energy, ring.add_gradient(x, g, self.ring_weights, k));
            }
        }
        if w.torsion_strain != 0.0 {
            let subtotal = strain(&lig.penalties, x, Some(g), w.torsion_strain);
            energy = crate::strain_finish(energy, w.torsion_strain, subtotal).1;
        }
        energy
    }
}
