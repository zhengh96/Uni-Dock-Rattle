//! Pose and affinity passes. Search uses a separate capped objective.
use crate::geometry::{cone, explicit, separation, Direction, Point};
use crate::grid::Grid;
use crate::topology::Site;
use crate::torsion::{strain, Penalty};
use crate::vina::{active, Weights, STANDARD};

#[derive(Clone, Copy)]
pub struct Pocket {
    pub low: Point,
    pub high: Point,
}

impl Pocket {
    pub fn contains_receptor(&self, x: Point) -> bool {
        (0..3).all(|j| crate::pocket_axis(self.low[j], self.high[j], x[j]))
    }

    pub fn wall(&self, p: Point, slope: f64) -> (f64, Point) {
        let [x, y, z] = p;
        let [lx, ly, lz] = self.low;
        let [hx, hy, hz] = self.high;
        let (e, a, b, c) = crate::box_wall(x, y, z, lx, ly, lz, hx, hy, hz, slope);
        (e, [a, b, c])
    }
}

pub struct Receptor {
    pub sites: Vec<Site>,
    pub xyz: Vec<Point>,
    pub heavy: Vec<usize>,
    pub pocket: Pocket,
    pub grid: Option<Grid>,
}

impl Receptor {
    #[inline]
    pub fn candidates(&self, p: Point) -> &[usize] {
        self.candidate_row(p).0
    }

    #[inline]
    pub(crate) fn candidate_row(&self, p: Point) -> (&[usize], bool) {
        match self.grid.as_ref().and_then(|grid| grid.lookup(p)) {
            Some(indices) => (indices, true),
            None => (&self.heavy, false),
        }
    }
}

pub struct Ligand {
    pub sites: Vec<Site>,
    pub pairs: Vec<(usize, usize)>,
    pub penalties: Vec<Penalty>,
    pub torsion_count: usize,
}

#[derive(Clone, Copy)]
pub struct ContactAngle {
    pub weight: f64,
    pub ligand_gradient: Point,
    pub attached: Option<(usize, Point)>,
}

pub(crate) fn donor_direction(site: &Site, donor: Point, xyz: &[Point], acceptor: Point) -> (Direction, Option<usize>) {
    if site.rotatable {
        if let Some(k) = site.antecedent {
            return (cone(donor, xyz[k], acceptor), Some(k));
        }
        return (Direction::constant(1.0), None);
    }
    if site.hydrogens.is_empty() { return (Direction::constant(1.0), None); }
    let mut best = (Direction::constant(0.0), None);
    for &k in &site.hydrogens {
        let d = explicit(donor, xyz[k], acceptor);
        if crate::prefer_direction(best.0.value, d.value) {
            best = (d, Some(k));
        }
    }
    best
}

/// Evaluate both chemically admissible roles. Deterministic ties keep the first
/// maximizer. A receptor donor moves only the ligand acceptor.
#[inline]
pub fn angle(lig: &Site, p: Point, x: &[Point], rec: &Site, q: Point, y: &[Point]) -> ContactAngle {
    let mut best = ContactAngle { weight: 0.0, ligand_gradient: [0.0; 3], attached: None };
    if crate::forward_donor(lig.donor, rec.acceptor) {
        let (d, index) = donor_direction(lig, p, x, q);
        best = ContactAngle {
            weight: d.value, ligand_gradient: d.gradient[0], attached: index.map(|k| (k, d.gradient[1])),
        };
    }
    if crate::reverse_donor(rec.donor, lig.acceptor, best.weight) {
        let (d, _) = donor_direction(rec, q, y, p);
        if crate::prefer_direction(best.weight, d.value) {
            best = ContactAngle { weight: d.value, ligand_gradient: d.gradient[2], attached: None };
        }
    }
    best
}

/// The three ordered terms retained for each pre-relaxation pose.
#[derive(Clone, Copy)]
pub struct PoseEnergy {
    pub intra: f64,
    pub inter: f64,
    pub penalty: f64,
}

impl PoseEnergy {
    #[inline]
    pub fn score(&self) -> f64 { self.intra + self.inter + self.penalty }
}

pub struct Totals {
    pub intra: f64,
    pub inter: f64,
    pub penalty: f64,
    pub torsion: f64,
    pub polar: f64,
    pub aromatic: f64,
    pub atoms: Vec<[f64; 9]>,
    pub receptor_atoms: Vec<[f64; 9]>,
    pub heavy: Vec<[f64; 5]>,
    pub electrostatic: [f64; 2],
    pub class_count: usize,
    pub burial: f64,
    pub saturation: f64,
}

impl Totals {
    fn energy(&self) -> PoseEnergy {
        PoseEnergy { intra: self.intra, inter: self.inter, penalty: self.penalty }
    }

    #[inline]
    pub fn score(&self) -> f64 { self.energy().score() }

    /// All poses of one molecule use the intramolecular reference of its first
    /// written pose. The rotatable-bond count includes force-field-only rotations.
    pub fn affinity(&self, reference_intra: f64, n: usize) -> f64 {
        (self.score() - reference_intra) / (1.0 + 0.05846 * n as f64)
    }
}

#[derive(Clone, Copy, PartialEq)]
enum Detail { Ranking, Labels, Decomposition }

pub fn rescore(rec: &Receptor, lig: &Ligand, x: &[Point], w: Weights, angular: bool) -> Totals {
    compute(rec, lig, x, w, angular, Detail::Decomposition)
}

pub fn summary(rec: &Receptor, lig: &Ligand, x: &[Point], w: Weights, angular: bool) -> Totals {
    compute(rec, lig, x, w, angular, Detail::Labels)
}

/// Only intra, inter and penalty are required for ranking and pose output.
pub fn ranking(rec: &Receptor, lig: &Ligand, x: &[Point], w: Weights, angular: bool) -> PoseEnergy {
    compute(rec, lig, x, w, angular, Detail::Ranking).energy()
}

fn compute(rec: &Receptor, lig: &Ligand, x: &[Point], w: Weights, angular: bool,
           mode: Detail) -> Totals {
    let decompose = mode == Detail::Decomposition;
    let torsion = strain(&lig.penalties, x, None, 1.0);
    let mut out = Totals {
        intra: 0.0, inter: 0.0, penalty: 0.0, torsion, polar: 0.0, aromatic: 0.0,
        atoms: if decompose { vec![[0.0; 9]; x.len()] } else { Vec::new() },
        receptor_atoms: if decompose { vec![[0.0; 9]; rec.xyz.len()] } else { Vec::new() },
        heavy: Vec::new(), electrostatic: [0.0; 2], class_count: 0, burial: 0.0, saturation: 0.0,
    };
    for &(i,j) in &lig.pairs {
        let (_, d2) = separation(x[i], x[j]);
        if crate::cutoff::inside(x[i], x[j], d2) {
            let pair = lig.sites[i].interaction(&lig.sites[j], 1.0);
            out.intra += w.intra * active(pair, STANDARD, crate::radius(d2), 1.0).energy;
        }
    }
    out.intra += w.torsion_strain * torsion;
    let mut contributions = Vec::new();
    for (i, a) in lig.sites.iter().enumerate() {
        if a.kind == 0 { continue; }
        out.penalty += rec.pocket.wall(x[i], 1.0e6).0;
        let mut atom_energy = 0.0;
        let mut burial = 0.0;
        let mut detail = [a.kind as f64, if a.polar { 1.0 } else { 0.0 }, 0.0, 0.0, 0.0];
        contributions.clear();
        for &j in rec.candidates(x[i]) {
            let b = &rec.sites[j];
            let (_, d2) = separation(x[i], rec.xyz[j]);
            if !crate::cutoff::inside(x[i], rec.xyz[j], d2) { continue; }
            let r = crate::radius(d2);
            let pair = a.interaction(b, w.elec_charged_scale);
            let direction = if crate::angle_gate(angular, pair.hbond, r, pair.radii) {
                angle(a, x[i], x, b, rec.xyz[j], &rec.xyz).weight
            } else { 1.0 };
            let t = active(pair, w, r, direction);
            atom_energy += t.energy;
            if decompose {
                out.receptor_atoms[j][0] += t.energy;
                for k in 0..7 {
                    out.atoms[i][k+1] += t.components[k];
                    out.receptor_atoms[j][k+1] += t.components[k];
                }
            }
            let polar_neighbor = a.polar && b.kind == 2;
            if mode == Detail::Ranking && !polar_neighbor { continue; }
            let count = 1.0 / (1.0 + ((r - 5.0) * 2.0).exp());
            if polar_neighbor {
                burial += count;
                if decompose { contributions.push((j, count)); }
            }
            if mode == Detail::Ranking { continue; }
            let rc = r.max(1.0);
            let sw = ((8.0-r)*0.5).max(0.0).min(1.0);
            out.electrostatic[a.charged as usize] += 83.0 * a.charge * b.charge * sw / (rc*rc);
            if b.kind == 2 { detail[2] += count; }
            if b.donor || b.acceptor { detail[3] += count; }
            detail[4] += t.components[4].abs();
            if pair.aromatic && pair.hydrophobic {
                out.aromatic += (1.5 - crate::surface_gap(r, pair.radii)).max(0.0).min(1.0);
            }
        }
        let credit = 1.0 - (-burial / 6.0).exp();
        out.polar += credit;
        if a.polar {
            out.class_count += 1;
            out.burial += burial;
            out.saturation += detail[4];
        }
        if mode != Detail::Ranking { out.heavy.push(detail); }
        atom_energy += w.polar_env * credit;
        if decompose {
            out.atoms[i][8] = w.polar_env * credit;
            out.atoms[i][0] = atom_energy;
            for &(j, count) in &contributions {
                let share = w.polar_env * credit * (count / burial);
                out.receptor_atoms[j][0] += share;
                out.receptor_atoms[j][8] += share;
            }
        }
        out.inter += atom_energy;
    }
    out
}
