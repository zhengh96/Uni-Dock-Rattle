//! Static molecular annotations shared across poses. All indices are local to a molecule.
use crate::geometry::{dot, length, scale, sub, Point};
use crate::vina::Pair;

pub const RADII: [f64; 21] = [
    1.1, 1.92, 1.9, 1.9, 1.8, 1.8, 1.8, 1.8, 1.7, 1.7, 1.7,
    1.7, 1.5, 2.2, 2.1, 2.0, 1.8, 2.0, 2.2, 2.3, 1.2,
];

#[derive(Clone, Copy)]
pub struct Atom {
    pub element: u8,
    pub kind: usize,
    pub partial: f64,
    pub formal: i32,
    pub aromatic: bool,
}

#[derive(Clone)]
pub struct Site {
    pub kind: usize,
    pub radius: f64,
    pub charge: f64,
    pub charged: bool,
    pub polar: bool,
    pub aromatic: bool,
    pub hydrophobic: bool,
    pub donor: bool,
    pub acceptor: bool,
    pub rotatable: bool,
    pub antecedent: Option<usize>,
    pub hydrogens: Vec<usize>,
}

impl Site {
    #[inline]
    pub fn contact(&self, other: &Self) -> (f64, bool, bool, bool) {
        let (hydrophobic, aromatic, hbond) = self.contact_flags(other);
        (crate::accumulate(self.radius, other.radius), hydrophobic, aromatic, hbond)
    }

    #[inline]
    pub(crate) fn contact_flags(&self, other: &Self) -> (bool, bool, bool) {
        crate::contact_flags(self.hydrophobic, self.aromatic, self.donor, self.acceptor,
                             other.hydrophobic, other.aromatic, other.donor, other.acceptor)
    }

    #[inline]
    pub fn interaction(&self, other: &Self, charge_scale: f64) -> Pair {
        let (radii, hydrophobic, aromatic, hbond) = self.contact(other);
        Pair {
            radii, hydrophobic, aromatic, hbond,
            charges: crate::charge_product(self.charge, other.charge, charge_scale, self.charged).1,
        }
    }
}

#[derive(Clone)]
pub struct Torsion {
    pub atoms: [usize; 4],
    pub start: f64,
    pub ranges: Vec<(f64, f64)>,
    pub mobile: Vec<usize>,
}

impl Torsion {
    pub fn in_search(&self, sites: &[Site]) -> bool {
        let j = self.atoms[1];
        let k = self.atoms[2];
        let mut hydrogens = 0;
        for &i in &self.mobile {
            if i != j && i != k {
                if sites[i].kind != 0 { return true; }
                hydrogens += 1;
            }
        }
        let left = self.mobile.contains(&j);
        let right = self.mobile.contains(&k);
        if hydrogens == 0 || left == right { return true; }
        let d = &sites[if left { j } else { k }];
        hydrogens == 1 && d.donor && d.kind != 9 && d.kind != 11
    }
}

fn free_rotor(kind: usize, d: Point, antecedent: Option<usize>, hs: &[usize], xyz: &[Point]) -> bool {
    if kind == 9 || kind == 11 { return true; }
    if (kind != 5 && kind != 7) || hs.len() < 2 { return false; }
    let Some(x) = antecedent else { return true; };
    if hs.len() != 2 { return true; }
    nonplanar(d, [x, hs[0], hs[1]], xyz)
}

pub(crate) fn nonplanar(d: Point, neighbors: [usize; 3], xyz: &[Point]) -> bool {
    let mut dirs = neighbors.map(|i| sub(xyz[i], d));
    for v in &mut dirs {
        let l = length(*v);
        if l < 1.0e-6 { return true; }
        *v = scale(1.0 / l, *v);
    }
    let mut angle = 0.0;
    for i in 0..3 {
        angle += dot(dirs[i], dirs[(i+1) % 3]).max(-1.0).min(1.0).acos();
    }
    angle < 345.0 * (std::f64::consts::PI / 180.0)
}

pub fn neighbors(count: usize, bonds: &[(usize, usize)]) -> Result<Vec<Vec<usize>>, &'static str> {
    let mut nb = vec![Vec::new(); count];
    for &(a, b) in bonds {
        if a >= count || b >= count || a == b || nb[a].contains(&b) {
            return Err("invalid or repeated bond");
        }
        nb[a].push(b);
        nb[b].push(a);
    }
    Ok(nb)
}

pub enum Environment<'a> {
    Ligand,
    Receptor(&'a [bool]),
}

pub fn sites(atoms: &[Atom], xyz: &[Point], nb: &[Vec<usize>], environment: Environment<'_>)
    -> Result<Vec<Site>, &'static str>
{
    let n = atoms.len();
    if n == 0 || xyz.len() != n || nb.len() != n {
        return Err("inconsistent atom arrays");
    }
    if let Environment::Receptor(inside) = environment {
        if inside.len() != n { return Err("receptor inclusion count mismatch"); }
    }
    let mut heavy = vec![Vec::new(); n];
    for i in 0..n {
        let a = atoms[i];
        if a.kind >= RADII.len() || a.element == 0 || a.element > 118 ||
            !a.partial.is_finite() || !xyz[i].iter().all(|v| v.is_finite()) {
            return Err("invalid chemical or coordinate data");
        }
        for &j in &nb[i] {
            if j >= n { return Err("neighbor outside atom array"); }
            if atoms[j].kind != 0 { heavy[i].push(j); }
        }
    }
    let mut formal_group = vec![false; n];
    let mut charged = vec![false; n];
    for i in 0..n {
        let a = atoms[i];
        if a.formal == 0 || a.kind == 0 { continue; }
        let unpaired = !nb[i].iter().any(|&j| atoms[j].formal.signum() == -a.formal.signum());
        formal_group[i] = true;
        charged[i] |= unpaired;
        for &j in &heavy[i] {
            for &k in &heavy[j] {
                if atoms[k].element == a.element && (heavy[k].len() == 1 || a.element == 7) {
                    formal_group[k] = true;
                    charged[k] |= unpaired;
                }
            }
        }
    }
    let mut result = Vec::with_capacity(n);
    for i in 0..n {
        let a = atoms[i];
        let kind = a.kind;
        // The legacy ligand cone uses the shortest heavy contact. Restrict
        // candidates to bonded neighbors and use atom index to break exact ties.
        let antecedent = match environment {
            Environment::Receptor(inside) => heavy[i].iter().copied().find(|&j| inside[j]),
            Environment::Ligand => {
                let mut choice = None;
                let mut best = f64::INFINITY;
                for &j in &heavy[i] {
                    let v = sub(xyz[i], xyz[j]);
                    let r2 = dot(v, v);
                    if r2 < best || (r2 == best && j < choice.unwrap_or(n)) {
                        choice = Some(j);
                        best = r2;
                    }
                }
                choice
            }
        };
        let mut hs = Vec::new();
        let mut charge = a.partial;
        for &j in &nb[i] {
            if atoms[j].kind == 0 {
                hs.push(j);
                charge += atoms[j].partial;
            }
        }
        if let Environment::Ligand = environment { hs.sort_unstable(); }
        let polar = match kind {
            3 | 12 | 15 => true,
            4 | 6 => !formal_group[i],
            8 | 10 => !formal_group[i] && (heavy[i].len() == 2 ||
                (heavy[i].len() == 1 && matches!(atoms[heavy[i][0]].element, 7 | 16))),
            _ => false,
        };
        result.push(Site {
            kind, radius: RADII[kind], charge: if kind == 0 { 0.0 } else { charge },
            charged: charged[i], polar, aromatic: a.aromatic,
            hydrophobic: matches!(kind, 2 | 12 | 16 | 17 | 18),
            donor: matches!(kind, 5 | 7 | 9 | 11 | 20),
            acceptor: matches!(kind, 6 | 7 | 10 | 11),
            rotatable: free_rotor(kind, xyz[i], antecedent, &hs, xyz),
            antecedent, hydrogens: hs,
        });
    }
    Ok(result)
}

/// Pair separation changes only if a rotation separates the two atoms and neither
/// point is fixed on its axis. This also handles nested and disjoint mobile sets.
pub fn internal_pairs(sites: &[Site], torsions: &[Torsion], nb: &[Vec<usize>],
                      exclusions: &[(usize, usize)]) -> Result<Vec<(usize, usize)>, &'static str> {
    let n = sites.len();
    if nb.len() != n { return Err("neighbor count mismatch"); }
    let mut excluded = vec![Vec::new(); n];
    for &(i, j) in exclusions {
        if i >= n || j >= n { return Err("exclusion outside ligand"); }
        excluded[i].push(j);
        excluded[j].push(i);
    }
    let mut rotations = Vec::new();
    for t in torsions {
        let mut state = vec![0i8; n];
        for &i in &t.mobile {
            if i >= n || state[i] != 0 { return Err("invalid mobile atom"); }
            state[i] = 1;
        }
        if t.atoms.iter().any(|&i| i >= n) { return Err("invalid dihedral"); }
        state[t.atoms[1]] = -1;
        state[t.atoms[2]] = -1;
        rotations.push(state);
    }
    let mut pairs = Vec::new();
    let mut skipped = vec![false; n];
    for i in 0..n {
        if sites[i].kind == 0 { continue; }
        skipped.fill(false);
        if exclusions.is_empty() {
            for &j in &nb[i] {
                skipped[j] = true;
                for &k in &nb[j] {
                    skipped[k] = true;
                    for &l in &nb[k] { skipped[l] = true; }
                }
            }
        } else {
            for &j in &excluded[i] { skipped[j] = true; }
        }
        for j in (i+1)..n {
            if sites[j].kind != 0 && !skipped[j] && rotations.iter().any(|state| {
                let left = state[i];
                let right = state[j];
                crate::rotor_split(left >= 0, right >= 0, left == 1, right == 1)
            }) {
                pairs.push((i, j));
            }
        }
    }
    Ok(pairs)
}
