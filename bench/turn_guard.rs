//! Read only the last successful evaluation at a Gradient return on the
//! unbounded Workspace path. A failed search can leave a rejected trial.
use super::geometry::{add, cross, dot, sub, Point};
use super::minimize::Stop;

#[derive(Debug)]
pub enum Reading {
    NotGradient,
    Fixed,
    Invalid,
    Free { reset: [f64; 6], torque_above: bool, rigid_above: bool },
}

pub fn inspect(stop: Stop, fixed: bool, center: Point, xyz: &[Point], g: &[Point]) -> Reading {
    if stop != Stop::Gradient { return Reading::NotGradient; }
    if fixed { return Reading::Fixed; }
    if xyz.is_empty() || xyz.len() != g.len() { return Reading::Invalid; }
    let (mut shift, mut torque) = ([0.; 3], [0.; 3]);
    for (&point, &gradient) in xyz.iter().zip(g) {
        shift = add(shift, gradient);
        torque = add(torque, cross(sub(point, center), gradient));
    }
    let angle2 = dot(torque, torque);
    let rigid2 = dot(shift, shift) + angle2;
    if !rigid2.is_finite() { return Reading::Invalid; }
    let limit = 1e-5 * 1e-5;
    Reading::Free {
        reset: [shift[0], shift[1], shift[2], torque[0], torque[1], torque[2]],
        torque_above: angle2 > limit,
        rigid_above: rigid2 > limit,
    }
}
