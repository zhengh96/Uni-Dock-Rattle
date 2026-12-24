//! Heavy-atom Vina interactions. Energy and coordinate derivatives share all
//! intermediates, including the two Gaussian factors and electrostatic switch.

#[derive(Clone, Copy)]
pub struct Weights {
    pub gauss1: f64,
    pub gauss2: f64,
    pub repulsion: f64,
    pub hydrophobic: f64,
    pub hbond: f64,
    pub elec: f64,
    pub arom_contact: f64,
    pub intra: f64,
    pub elec_charged_scale: f64,
    pub polar_env: f64,
    pub torsion_strain: f64,
}

pub const STANDARD: Weights = Weights {
    gauss1: -0.035579, gauss2: -0.005156, repulsion: 0.840245,
    hydrophobic: -0.035069, hbond: -0.587439, elec: 0.0, arom_contact: 0.0,
    intra: 1.0, elec_charged_scale: 1.0, polar_env: 0.0, torsion_strain: 0.0,
};

pub const SEARCH: Weights = Weights {
    gauss1: -0.0534, gauss2: -0.0034, hydrophobic: -0.0265, hbond: -0.767,
    intra: 0.5, torsion_strain: 0.5, ..STANDARD
};

pub const RESCORE: Weights = Weights {
    gauss1: -0.041677, gauss2: -0.002722, hydrophobic: -0.042773, hbond: -0.791096,
    intra: 0.60294, polar_env: -0.398679, arom_contact: 0.03834, torsion_strain: 0.216366,
    ..STANDARD
};

#[derive(Clone, Copy)]
pub struct Pair {
    pub radii: f64,
    pub hydrophobic: bool,
    pub aromatic: bool,
    pub hbond: bool,
    pub charges: f64,
}

#[derive(Clone, Copy)]
pub struct Interaction {
    pub energy: f64,
    pub radial: f64,
    pub angular: f64,
    // The optimizer uses only the first three scalars. The final pass also
    // keeps the individual components for both decompositions.
    pub components: [f64; 7],
}

#[inline]
pub fn evaluate(pair: Pair, weights: Weights, r: f64, direction: f64) -> Interaction {
    if r >= 8.0 {
        return Interaction { energy: 0.0, radial: 0.0, angular: 0.0, components: [0.0; 7] };
    }
    active(pair, weights, r, direction)
}

/// Evaluate a pair already admitted by the exact Cartesian contact predicate.
/// Its rounded radius can be exactly 8 Å even for an interior point.
#[inline]
pub fn active(pair: Pair, weights: Weights, r: f64, direction: f64) -> Interaction {
    let d = crate::surface_gap(r, pair.radii);
    let ((((_, _, _, _, g1, g2, _, _), (rep, _, _)),
          (_, _, hydro, aromatic, _, _), (_, _, angular, hbond, _, _)),
         (_, _, _, _, _, electrostatic, energy, radial)) =
        crate::pair_interaction(
            d, weights.gauss1, weights.gauss2, weights.repulsion, weights.hydrophobic,
            weights.arom_contact, weights.hbond, direction, pair.hydrophobic, pair.aromatic, pair.hbond,
            r, weights.elec, pair.charges);
    let components = [g1, g2, rep, hydro, hbond, electrostatic, aromatic];
    Interaction { energy, radial, angular, components }
}
