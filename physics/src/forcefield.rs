//! All-atom ligand strain and ligand-receptor interactions in Å and kcal/mol.
//! The optimization objective includes a soft wall. The physical breakdown
//! omits that external restraint.
use crate::geometry::{add, cross, dot, length, scale, sub, Point};
use crate::input::{Prepared, Reader};
use crate::minimize::{Minimum, Stop, Workspace};
use crate::pose::Pose;
use crate::score::Pocket;
use crate::torsion::dihedral;

const ELECTROSTATIC: f64 = 332.0637 / 4.0;
type Checked<T> = Result<T, &'static str>;

#[derive(Clone, Copy)]
pub struct Nonbonded {
    pub charge: f64,
    pub sigma: f64,
    pub epsilon: f64,
}

#[derive(Clone, Copy)]
pub struct Pair {
    pub a: f64,
    pub b: f64,
    pub q: f64,
}

impl Nonbonded {
    fn read(r: &mut Reader) -> Checked<Self> {
        let atom = Self { charge: r.real()?, sigma: r.real()?, epsilon: r.real()? };
        if atom.sigma < 0.0 || atom.epsilon < 0.0 { return Err("invalid Lennard-Jones parameters"); }
        Ok(atom)
    }

    #[inline]
    pub fn mix(self, other: Self) -> Pair {
        let s = 0.5 * (self.sigma + other.sigma);
        let s3 = s*s*s;
        let s6 = s3*s3;
        let b = 4.0 * (self.epsilon * other.epsilon).sqrt() * s6;
        Pair { a: b*s6, b, q: self.charge * other.charge }
    }
}

/// Returns the two energy components and (dE/dr)/r. Below the contact
/// floor the continuation is constant in both minimization modes.
#[inline]
pub fn pair_terms(pair: Pair, rr: f64, switched: bool) -> (f64, f64, f64) {
    if switched && rr >= 144.0 { return (0.0, 0.0, 0.0); }
    let u = 1.0 / rr.max(0.25);
    let v = u*u*u;
    let rep = pair.a*v*v;
    let attr = pair.b*v;
    let lj = rep - attr;
    let coulomb = ELECTROSTATIC * pair.q * u;
    let grad = if rr < 0.25 { 0.0 } else { u * (6.0*attr - 12.0*rep - 2.0*coulomb) };
    if switched && rr > 100.0 {
        let r = rr.sqrt();
        let t = (r - 10.0)*0.5;
        let s = 1.0-t;
        let f = s*s*s*(1.0+3.0*t+6.0*t*t);
        let slope = -15.0*t*t*s*s/r;
        (f*lj, f*coulomb, f*grad + slope*(lj+coulomb))
    } else {
        (lj, coulomb, grad)
    }
}

pub struct Harmonic {
    pub i: usize,
    pub j: usize,
    pub rest: f64,
    pub k: f64,
}

pub struct Bend {
    pub atoms: [usize; 3],
    pub rest: f64,
    pub k: f64,
}

pub struct Fourier {
    pub atoms: [usize; 4],
    pub phase: f64,
    pub coefficients: [f64; 7],
}

impl Fourier {
    // Desmond User's Guide eq. 5.6. The older interface adds sum(fc1..fc6).
    pub fn value(&self, phi: f64) -> (f64, f64, f64) {
        let mut energy = self.coefficients[0];
        let mut derivative = 0.0;
        let mut offset = 0.0;
        for i in 1..7 {
            let k = self.coefficients[i];
            if k != 0.0 {
                let (s,c) = ((i as f64)*phi - self.phase).sin_cos();
                energy += k*c;
                derivative -= (i as f64)*k*s;
                offset += k;
            }
        }
        (energy, derivative, offset)
    }
}

pub struct LigandField {
    pub atoms: Vec<Nonbonded>,
    pub frozen: Vec<bool>,
    pub pairs: Vec<(usize, usize, Pair)>,
    pub stretches: Vec<Harmonic>,
    pub bends: Vec<Bend>,
    pub torsions: Vec<Fourier>,
}

pub struct Fields {
    pub steps: usize,
    pub cartesian: bool,
    pub receptor: Vec<(Nonbonded, Point)>,
    pub ligands: Vec<Option<LigandField>>,
}

fn read_ligand(r: &mut Reader, n: usize) -> Checked<LigandField> {
    let mut atoms = Vec::new();
    for _ in 0..n { atoms.push(Nonbonded::read(r)?); }
    let mut frozen = vec![false; n];
    for _ in 0..r.uint()? { frozen[r.id(n)?] = true; }
    let mut skip = vec![Vec::new(); n];
    for _ in 0..r.uint()? {
        let i = r.id(n)?;
        let j = r.id(n)?;
        if i >= j { return Err("invalid exclusion order"); }
        skip[i].push(j);
    }
    let mut pairs = Vec::new();
    for _ in 0..r.uint()? {
        let i = r.id(n)?;
        let j = r.id(n)?;
        if i == j { return Err("self interaction"); }
        skip[i.min(j)].push(i.max(j));
        pairs.push((i,j,Pair { a: r.real()?, b: r.real()?, q: r.real()? }));
    }
    for i in 0..n {
        for j in i+1..n {
            if !skip[i].contains(&j) { pairs.push((i,j,atoms[i].mix(atoms[j]))); }
        }
    }
    let mut stretches = Vec::new();
    for _ in 0..r.uint()? {
        let term = Harmonic { i: r.id(n)?, j: r.id(n)?, rest: r.real()?, k: r.real()? };
        if term.i == term.j || term.rest <= 0.0 || term.k <= 0.0 { return Err("invalid bond term"); }
        stretches.push(term);
    }
    let mut bends = Vec::new();
    for _ in 0..r.uint()? {
        let ids = [r.id(n)?, r.id(n)?, r.id(n)?];
        let term = Bend { atoms: ids, rest: r.real()?, k: r.real()? };
        if ids[0] == ids[1] || ids[1] == ids[2] || ids[0] == ids[2] ||
           term.rest <= 0.0 || term.rest > std::f64::consts::PI + 1e-5 || term.k < 0.0 {
            return Err("invalid angle term");
        }
        bends.push(term);
    }
    let mut torsions = Vec::new();
    for _ in 0..r.uint()? {
        let ids = r.quad(n)?;
        let phase = r.real()?;
        let mut coefficients = [0.0; 7];
        for v in &mut coefficients { *v = r.real()?; }
        torsions.push(Fourier { atoms: ids, phase, coefficients });
    }
    Ok(LigandField { atoms, frozen, pairs, stretches, bends, torsions })
}

pub fn parse(data: &str, inputs: &[Prepared]) -> Checked<Fields> {
    let mut r = Reader { fields: data.split_ascii_whitespace() };
    let steps = r.uint()?;
    let cartesian = r.flag()?;
    let mut receptor = Vec::new();
    for _ in 0..r.uint()? { receptor.push((Nonbonded::read(&mut r)?, r.point()?)); }
    let mut ligands = Vec::new();
    for f in inputs {
        if r.flag()? {
            let field = read_ligand(&mut r, f.xyz.len())?;
            if cartesian && (field.bends.is_empty() || field.stretches.is_empty()) {
                return Err("missing Cartesian harmonic terms");
            }
            ligands.push(Some(field));
        } else {
            if steps != 0 { return Err("missing ligand parameters"); }
            ligands.push(None);
        }
    }
    if receptor.is_empty() || r.fields.next().is_some() { return Err("invalid force field stream"); }
    Ok(Fields { steps, cartesian, receptor, ligands })
}

pub struct Field<'a> {
    pub ligand: &'a LigandField,
    pub receptor: &'a [(Nonbonded, Point)],
    pub pocket: Pocket,
    pub cartesian: bool,
}

pub struct Energy {
    pub inter: f64,
    pub intra: f64,
    pub offset: f64,
    pub wall: f64,
}

pub struct Relaxed {
    pub xyz: Vec<Point>,
    pub energy: Energy,
    pub atoms: Vec<[f64; 8]>,
    pub result: Option<Minimum>,
    pub bond_limit: bool,
}

fn point(x: &[f64], i: usize) -> Point { [x[3*i], x[3*i+1], x[3*i+2]] }

fn subgradient(x: f64, g: f64, lo: f64, hi: f64) -> f64 {
    if x == lo && g > 0.0 { (g - 10.0).max(0.0) }
    else if x == hi && g < 0.0 { (g + 10.0).min(0.0) }
    else { g }
}

impl Field<'_> {
    fn drift(&self, x: &[f64]) -> bool {
        self.ligand.stretches.iter().any(|b| {
            if self.ligand.frozen[b.i] && self.ligand.frozen[b.j] { return false; }
            let r = length(sub(point(x,b.i), point(x,b.j)));
            (r - b.rest).abs() > 0.2*b.rest
        })
    }

    fn project(&self, x: &[f64], g: &[f64], trial: &mut [f64], repair: bool) -> bool {
        let mask = &self.ligand.frozen;
        for i in 0..x.len() {
            let (lo,hi) = (self.pocket.low[i%3], self.pocket.high[i%3]);
            if mask[i/3] || (g[i] == 0.0 && (x[i] == lo || x[i] == hi)) {
                trial[i] = x[i];
            } else if (x[i] < lo && trial[i] > lo) || (x[i] > lo && trial[i] < lo) {
                trial[i] = lo;
            } else if (x[i] < hi && trial[i] > hi) || (x[i] > hi && trial[i] < hi) {
                trial[i] = hi;
            }
        }
        if repair {
            for b in &self.ligand.stretches {
                if mask[b.i] && mask[b.j] { continue; }
                let d = sub(point(trial,b.j), point(trial,b.i));
                let r = length(d);
                if r < 1e-10 || (r-b.rest).abs() <= 0.2*b.rest { continue; }
                let target = b.rest * if r > b.rest { 1.199 } else { 0.801 };
                let fraction = if mask[b.i] || mask[b.j] { 1.0 } else { 0.5 };
                let v = scale(fraction*(r-target)/r, d);
                for j in 0..3 {
                    if !mask[b.i] { trial[3*b.i+j] += v[j]; }
                    if !mask[b.j] { trial[3*b.j+j] -= v[j]; }
                }
            }
        }
        !self.drift(trial)
    }

    pub fn relax(&self, item: &Prepared, start: &[Point], steps: usize, fixed: bool) -> Checked<Relaxed> {
        let mut xyz = start.to_vec();
        let n = start.len();
        let mut g = vec![[0.0;3]; n];
        let mut atoms = vec![[0.0;8]; n];
        let mut bond_limit = false;
        let result = if steps == 0 {
            None
        } else if self.cartesian {
            let mut x = Vec::new();
            for p in start { x.extend_from_slice(p); }
            let repair = !self.drift(&x);
            let mut feasible = false;
            let mut workspace = Workspace::new(x.len());
            let mut result = workspace.projected(&mut x, steps, 0.1, 0.1, |coordinates, grad| {
                for j in 0..n { xyz[j] = point(coordinates, j); }
                let e = self.evaluate(&xyz, &mut g, &mut atoms);
                for i in 0..grad.len() {
                    grad[i] = if self.ligand.frozen[i/3] { 0.0 } else {
                        subgradient(coordinates[i], g[i/3][i%3], self.pocket.low[i%3], self.pocket.high[i%3])
                    };
                }
                Some(e.objective())
            }, |current, gradient, trial| {
                let ok = self.project(current, gradient, trial, repair);
                feasible |= ok;
                ok
            }).ok_or("nonfinite Cartesian force field")?;
            if !repair && result.steps == 0 && (!feasible || result.stop == Stop::Gradient) {
                result.stop = Stop::LineSearch;
                bond_limit = true;
            }
            for j in 0..n { xyz[j] = point(&x,j); }
            Some(result)
        } else {
            let mut rot = item.rotations.clone();
            rot.extend_from_slice(&item.ff_only);
            let base = Pose::initial(start, &rot);
            let mut trial = base.clone();
            let mut u = vec![0.0; rot.len() + if fixed {0} else {6}];
            let mut workspace = Workspace::new(u.len());
            let result = workspace.minimize(&mut u, steps, 1e-5, |step, grad| {
                trial.trial(&base, &rot, fixed, step)?;
                let e = self.evaluate(&trial.xyz, &mut g, &mut atoms);
                trial.project(&rot, fixed, step, &g, grad, 0.0)?;
                Some(e.objective())
            }).ok_or("invalid internal force field objective")?;
            trial.trial(&base, &rot, fixed, &u).ok_or("invalid internal relaxation")?;
            xyz = trial.xyz;
            Some(result)
        };
        let energy = self.evaluate(&xyz, &mut g, &mut atoms);
        if !energy.objective().is_finite() { return Err("nonfinite molecular energy"); }
        Ok(Relaxed { xyz, energy, atoms, result, bond_limit })
    }
}

impl Energy {
    pub fn objective(&self) -> f64 { self.inter + self.intra + self.wall }
}

/// Allocation-free evaluation in a caller-owned derivative and per-atom buffer.
/// Columns are inter LJ, inter electrostatic, intra LJ, intra electrostatic,
/// legacy torsion, bond, angle and the ligand-dependent torsion offset.
impl Field<'_> {
    pub fn evaluate(&self, x: &[Point], g: &mut [Point], atoms: &mut [[f64; 8]]) -> Energy {
        let lig = self.ligand;
        let mut out = Energy { inter: 0.0, intra: 0.0, offset: 0.0, wall: 0.0 };
        g.fill([0.0; 3]);
        atoms.fill([0.0; 8]);
        for &(i,j,p) in &lig.pairs {
            let d = sub(x[i], x[j]);
            let (lj, el, slope) = pair_terms(p, dot(d,d), false);
            out.intra += lj+el;
            let v = scale(slope, d);
            g[i] = add(g[i], v);
            g[j] = sub(g[j], v);
            for k in [i,j] { atoms[k][2] += 0.5*lj; atoms[k][3] += 0.5*el; }
        }
        for term in &lig.stretches {
            let (i,j) = (term.i,term.j);
            let delta = sub(x[i], x[j]);
            let r = length(delta);
            let dr = r - term.rest;
            let e = term.k * dr*dr;
            out.intra += e;
            atoms[i][5] += 0.5*e;
            atoms[j][5] += 0.5*e;
            if r > 0.0 {
                let v = scale(2.0*term.k*dr/r, delta);
                g[i] = add(g[i], v);
                g[j] = sub(g[j], v);
            }
        }
        for term in &lig.bends {
            let [i,j,k] = term.atoms;
            let u = sub(x[i], x[j]);
            let v = sub(x[k], x[j]);
            let area = cross(u,v);
            let norm = length(area);
            if dot(u,u) < 1e-20 || dot(v,v) < 1e-20 { continue; }
            let delta = norm.atan2(dot(u,v)) - term.rest;
            let e = term.k * delta*delta;
            out.intra += e;
            for a in [i,j,k] { atoms[a][6] += e / 3.0; }
            if norm > 0.0 {
                let normal = scale(2.0 * term.k * delta / norm, area);
                let a = scale(1.0/dot(u,u), cross(u, normal));
                let b = scale(1.0/dot(v,v), cross(normal, v));
                g[i] = add(g[i], a);
                g[k] = add(g[k], b);
                g[j] = sub(g[j], add(a,b));
            }
        }
        for t in &lig.torsions {
            let [i,j,k,l] = t.atoms;
            let (phi, jac) = dihedral([x[i],x[j],x[k],x[l]]).unwrap_or((0.0, [[0.0; 3]; 4]));
            let (e, slope, offset) = t.value(phi);
            out.intra += e;
            out.offset += offset;
            for a in [j,k] {
                atoms[a][4] += 0.5 * (e + offset);
                atoms[a][7] += 0.5 * offset;
            }
            for h in 0..4 {
                let a = t.atoms[h];
                g[a] = add(g[a], scale(slope, jac[h]));
            }
        }
        for (i,&a) in lig.atoms.iter().enumerate() {
            let (e, wall) = self.pocket.wall(x[i], 10.0);
            out.wall += e;
            let mut local = wall;
            for &(b,y) in self.receptor {
                let d = sub(x[i], y);
                let rr = dot(d,d);
                if rr >= 144.0 { continue; }
                let (lj, el, slope) = pair_terms(a.mix(b), rr, self.cartesian);
                atoms[i][0] += lj;
                atoms[i][1] += el;
                out.inter += lj + el;
                local = add(local, scale(slope,d));
            }
            g[i] = add(g[i], local);
        }
        out
    }
}
