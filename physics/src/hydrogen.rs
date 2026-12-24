//! Orient terminal donor hydrogens on shortlisted poses with frozen heavy atoms.
use crate::geometry::{add, cross, dot, explicit, length, scale, sub, Point};
use crate::input::Prepared;
use crate::pose::Rotation;
use crate::score::{donor_direction, Receptor};
use crate::topology::nonplanar;
use crate::descending;
use std::f64::consts::PI;

fn merit(d: Point, hs: &[Point], targets: &[(Point, f64)]) -> f64 {
    let mut value = 0.0;
    for &(a, ramp) in targets {
        let mut best: f64 = 0.0;
        for &h in hs { best = best.max(explicit(d, h, a).value); }
        value += ramp * best;
    }
    value
}

fn normal_component(v: Point, axis: Point) -> Point {
    sub(v, scale(dot(v, axis), axis))
}

fn proposals(d: Point, axis: Point, hs: &[Point], targets: &[(Point, f64)]) -> Vec<f64> {
    let mut angles = Vec::new();
    // Only the acceptor's azimuth is needed. A rigid turn keeps the actual
    // prepared polar angle and all intragroup distances.
    for &(a, _) in targets {
        let to = normal_component(sub(a, d), axis);
        if length(to) < 1e-6 { continue; }
        for &h in hs {
            let from = normal_component(sub(h, d), axis);
            if length(from) < 1e-6 { continue; }
            angles.push(dot(axis, cross(from, to)).atan2(dot(from, to)));
        }
    }
    if targets.len() > 1 {
        for k in 1..360 { angles.push(k as f64 * PI / 180.0); }
    }
    angles
}

pub fn place(item: &Prepared, rec: &Receptor, xyz: &mut [Point]) -> usize {
    let sites = &item.ligand.sites;
    let nb = &item.neighbors;
    let mut moved = 0;
    for (i, site) in sites.iter().enumerate() {
        if !site.rotatable || !site.donor || site.hydrogens.is_empty() { continue; }
        let Some(x) = site.antecedent else { continue; };
        if nb[i].len() != site.hydrogens.len() + 1 ||
           site.hydrogens.iter().any(|&h| nb[h].len() != 1) { continue; }

        let planar = matches!(site.kind, 9 | 11) && match nb[x].as_slice() {
            [_, _] => true,
            &[a,b,c] => !nonplanar(item.xyz[x], [a,b,c], &item.xyz),
            _ => false,
        };
        if planar && !sites[x].aromatic { continue; }
        let d = xyz[i];
        let v = sub(d, xyz[x]);
        let norm = length(v);
        if norm < 1e-6 { continue; }
        let axis = scale(1.0 / norm, v);
        let mut targets = Vec::new();
        for &j in rec.candidates(d) {
            let acc = &rec.sites[j];
            if !acc.acceptor { continue; }
            let a = rec.xyz[j];
            let gap = length(sub(a, d)) - (site.radius + acc.radius);
            let ramp = descending(gap, -0.7, 0.0).0;
            if ramp <= 0.0 { continue; }
            if site.acceptor && acc.donor && donor_direction(acc, a, &rec.xyz, d).0.value >= 1.0 {
                continue;
            }
            targets.push((a, ramp));
        }
        if targets.is_empty() { continue; }
        let hs: Vec<Point> = site.hydrogens.iter().map(|&h| xyz[h]).collect();
        let angles = if planar { vec![PI] } else { proposals(d, axis, &hs, &targets) };
        let mut best = merit(d, &hs, &targets);
        let mut trial = hs.clone();
        let mut accepted = None;
        for angle in angles {
            let turn = Rotation::new(scale(angle, axis));
            for (p, &h) in trial.iter_mut().zip(&hs) { *p = add(d, turn.apply(sub(h, d))); }
            let score = merit(d, &trial, &targets);
            if score <= best + 1e-6 { continue; }
            let clash = sites.iter().enumerate().any(|(k, atom)| {
                atom.kind == 0 && !site.hydrogens.contains(&k) && trial.iter().any(|&h| {
                    let delta = sub(h, xyz[k]);
                    dot(delta, delta) < 4.0
                })
            });
            if !clash {
                accepted = Some(trial.clone());
                best = score;
            }
        }
        if let Some(points) = accepted {
            for (&h, p) in site.hydrogens.iter().zip(points) { xyz[h] = p; }
            moved += hs.len();
        }
    }
    moved
}
