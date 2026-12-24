//! The three rows of an angular gradient refer to D, H (or X), and A in that order.
pub type Point = [f64; 3];

#[inline]
pub fn separation(a: Point, b: Point) -> (Point, f64) {
    let (x, y, z, d2) = crate::displacement2(a[0], a[1], a[2], b[0], b[1], b[2]);
    ([x, y, z], d2)
}

#[inline]
pub fn add(a: Point, b: Point) -> Point {
    [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
}

#[inline]
pub fn sub(a: Point, b: Point) -> Point {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}

#[inline]
pub fn scale(k: f64, a: Point) -> Point {
    [k * a[0], k * a[1], k * a[2]]
}

#[inline]
pub fn dot(a: Point, b: Point) -> f64 {
    crate::dot3(a[0], a[1], a[2], b[0], b[1], b[2])
}

#[inline]
pub fn cross(a: Point, b: Point) -> Point {
    [a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0]]
}

#[inline]
pub fn length(a: Point) -> f64 {
    dot(a, a).sqrt()
}

#[derive(Clone, Copy)]
pub struct Direction {
    pub value: f64,
    pub gradient: [Point; 3],
}

impl Direction {
    pub fn constant(value: f64) -> Self {
        Direction { value, gradient: [[0.0; 3]; 3] }
    }
}

const COS_SPAN: f64 = 0.76604444;
const MIN_LENGTH: f64 = 1.0e-6;

#[inline]
fn ray(end: Point, origin: Point) -> (f64, Point) {
    let (_, r, (_, x, y, z)) = crate::direction_ray(
        end[0], end[1], end[2], origin[0], origin[1], origin[2]);
    (r, [x, y, z])
}

/// Explicit hydrogen. The gradient is the tangent projection on each unit sphere.
pub fn explicit(donor: Point, hydrogen: Point, acceptor: Point) -> Direction {
    let (_, _, angle, (_, _, d, h, a)) = crate::explicit_sample(
        donor[0], donor[1], donor[2], hydrogen[0], hydrogen[1], hydrogen[2], acceptor[0], acceptor[1], acceptor[2]);
    Direction { value: angle.1, gradient: [[d.0, d.1, d.2], [h.0, h.1, h.2], [a.0, a.1, a.2]] }
}

/// Free donor with a 1 Å D-H bond. X is the donor's heavy antecedent. Evaluate
/// the optimal azimuth on the cone without forming a poorly conditioned virtual H.
pub fn cone(donor: Point, antecedent: Point, acceptor: Point) -> Direction {
    let (l, u) = ray(antecedent, donor);
    let (r, v) = ray(acceptor, donor);
    if l < MIN_LENGTH || r < MIN_LENGTH {
        return Direction::constant(0.0);
    }
    let n = cross(u, v);
    let sin_phi = length(n);
    let cos_phi = dot(u, v);
    let cos_beta = -0.33380686_f64;
    let sin_beta = (1.0 - cos_beta * cos_beta).sqrt();
    let c = cos_beta * cos_phi + sin_beta * sin_phi;
    let s = cos_beta * sin_phi - sin_beta * cos_phi;
    let axial = 1.0 - r * c;
    let transverse = r * s;
    let h2 = axial * axial + transverse * transverse;
    if axial >= 0.0 || h2 < MIN_LENGTH * MIN_LENGTH {
        return Direction::constant(0.0);
    }
    let h = h2.sqrt();
    let w = -axial / (COS_SPAN * h);
    if w >= 1.0 { return Direction::constant(1.0); }

    // d(cos DHA)/dr = -r sin²(phi-beta)/h³. At collinearity use the
    // rotationally symmetric zero choice for the undefined azimuthal derivative.
    let common = 1.0 / (h2 * h * COS_SPAN);
    let radial = common * r * s * s;
    let turn = common * r * r * (c - r) * s;
    let axis = if sin_phi > 0.0 { scale(1.0 / sin_phi, n) } else { [0.0; 3] };
    let gx = scale(turn / l, cross(u, axis));
    let ga = add(scale(radial, v), scale(turn / r, cross(axis, v)));
    Direction { value: w, gradient: [scale(-1.0, add(gx, ga)), gx, ga] }
}
