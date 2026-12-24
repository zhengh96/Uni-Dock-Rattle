//! Independent chains use integer stream identifiers. Their concatenation order
//! depends on the ligand and chain indices, never the worker schedule.
use crate::geometry::{add, dot, length, scale, sub, Point};
use crate::minimize::{Minimum, Workspace};
use crate::objective::Search;
use crate::pose::Pose;
use crate::score::{Ligand, Pocket};
use crate::topology::Torsion;
use std::f64::consts::{PI, TAU};

pub struct Schedule {
    pub seed: u64,
    pub chains: usize,
    pub steps: usize,
    pub local_steps: usize,
    pub refine: usize,
    pub randomize: bool,
    pub fixed: bool,
    pub rmsd: f64,
    pub energy_range: f64,
    pub pool: usize,
    pub write: usize,
}

/// SplitMix64. A uniform sample uses the top 53 bits, hence is always < 1.
struct Stream(u64);

impl Stream {
    fn next(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9e3779b97f4a7c15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
        z ^ (z >> 31)
    }

    fn unit(&mut self) -> f64 {
        (self.next() >> 11) as f64 * (1.0 / 9007199254740992.0)
    }

    fn index(&mut self, n: usize) -> usize {
        ((self.unit() * n as f64) as usize).min(n - 1)
    }

    fn in_ball(&mut self) -> Point {
        // Radius U^(1/3) and uniform azimuth/cosine, no rejection loop.
        let r = self.unit().cbrt();
        let z = 2.0 * self.unit() - 1.0;
        let (s, c) = (TAU * self.unit()).sin_cos();
        let radial = r * (1.0 - z*z).sqrt();
        [c*radial, s*radial, r*z]
    }

    fn angle(&mut self, t: &Torsion) -> f64 {
        if t.ranges.is_empty() { return TAU * self.unit() - PI; }
        let (lo, hi) = t.ranges[self.index(t.ranges.len())];
        lo + self.unit() * (hi - lo)
    }

    fn center(&mut self, pocket: Pocket, radius: f64) -> Point {
        let mut center = [0.0; 3];
        for i in 0..3 {
            let size = pocket.high[i] - pocket.low[i];
            let span = (size - 2.0 * radius).max(0.0);
            center[i] = pocket.low[i] + 0.5 * size + span * (self.unit() - 0.5);
        }
        center
    }
}

fn orientation(id: usize, n: usize) -> Point {
    let s = id as f64 + 0.5;
    let p = s / n as f64;
    let (a,b) = (TAU*s/1.4142135623730951).sin_cos();
    let (c,d) = (TAU*s/1.5337511687552043).sin_cos();
    let v = [p.sqrt() * b, (1.0-p).sqrt() * c, (1.0-p).sqrt() * d];
    let w = p.sqrt() * a;
    let r = length(v);
    if r == 0.0 { return [0.0; 3]; }
    scale(2.0 * r.atan2(w) / r, v)
}

fn gyration(pose: &Pose, lig: &Ligand) -> f64 {
    let mut count = 0;
    let mut squares = 0.0;
    for (i, a) in lig.sites.iter().enumerate() {
        if a.kind == 0 { continue; }
        let d = sub(pose.xyz[i], pose.center);
        squares += dot(d,d);
        count += 1;
    }
    if count == 0 { 0.0 } else { (squares / count as f64).sqrt() }
}

pub fn inside(x: &[Point], lig: &Ligand, p: Pocket) -> bool {
    let mut n = 0;
    let mut sum = [0.0; 3];
    for (i, a) in lig.sites.iter().enumerate() {
        if a.kind != 0 { sum = add(sum, x[i]); n += 1; }
    }
    n > 0 && p.wall(scale(1.0 / n as f64, sum), 1.0).0 == 0.0
}

pub struct State {
    pub pose: Pose,
    pub energy: f64,
    pub chain: usize,
}

pub struct Local {
    work: Workspace,
    step: Vec<f64>,
    g: Vec<Point>,
    trial: Pose,
}

impl Local {
    pub fn new(initial: &Pose, fixed: bool) -> Self {
        let n = initial.angles.len() + if fixed { 0 } else { 6 };
        Self {
            work: Workspace::new(n), step: vec![0.0; n],
            g: vec![[0.0; 3]; initial.xyz.len()], trial: initial.clone(),
        }
    }

    pub fn optimize(&mut self, obj: &Search, rotations: &[Torsion], base: &mut Pose,
                    fixed: bool, n: usize) -> Option<Minimum> {
        self.step.fill(0.0);
        let min = self.work.minimize(&mut self.step, n, 1e-5, |u, grad| {
            self.trial.trial(base, rotations, fixed, u)?;
            let e = obj.cartesian(&self.trial.xyz, &mut self.g);
            let penalty = self.trial.project(rotations, fixed, u, &self.g, grad, 5.0)?;
            Some(e + penalty)
        })?;
        if min.steps > 0 {
            self.trial.trial(base, rotations, fixed, &self.step)?;
            std::mem::swap(base, &mut self.trial);
        }
        Some(min)
    }
}

impl Search<'_> {
    pub(crate) fn cavity_score(&self, point: Point) -> i64 {
        let mut score = 0;
        for &j in self.rec.candidates(point) {
            // The sphere volume ratio (8 / 3.5)^3 is approximately 12.
            score += crate::cutoff::shell(point, self.rec.xyz[j]);
        }
        score
    }

    fn randomize(&self, p: &mut Pose, torsions: &[Torsion], cfg: &Schedule,
                 id: usize, rng: &mut Stream) -> Option<()> {
        if !cfg.fixed {
            let pocket = self.inner.unwrap_or(self.rec.pocket);
            let radius = if self.inner.is_none() { gyration(p, self.lig) } else { 0.0 };
            let mut center = rng.center(pocket, radius);
            if id % 2 == 1 && cfg.steps > 0 && self.inner.is_none()
                && matches!(self.bias, crate::objective::Bias::Off) {
                let mut probes = Stream(rng.0 ^ 0x2d358dccaa6c78a5);
                let mut best = self.cavity_score(center);
                for _ in 1..8 {
                    let point = probes.center(pocket, radius);
                    let value = self.cavity_score(point);
                    if value > best {
                        best = value;
                        center = point;
                    }
                }
            }
            p.rigid(center, orientation(id, cfg.chains));
        }
        for (i, t) in torsions.iter().enumerate() {
            p.twist(i, t, rng.angle(t) - p.angles[i])?;
        }
        Some(())
    }

    fn mutate(&self, p: &mut Pose, torsions: &[Torsion], fixed: bool, rng: &mut Stream) -> Option<()> {
        if fixed && torsions.is_empty() { return Some(()); }
        let choice = if fixed { rng.index(torsions.len()) + 2 } else { rng.index(torsions.len()+2) };
        if choice == 0 {
            let pocket = self.inner.unwrap_or(self.rec.pocket);
            let mut center = add(p.center, rng.in_ball());
            for j in 0..3 { center[j] = center[j].max(pocket.low[j]).min(pocket.high[j]); }
            let delta = sub(center, p.center);
            for v in &mut p.xyz { *v = add(*v, delta); }
            p.center = center;
        } else if choice == 1 {
            let radius = gyration(p, self.lig);
            if radius > 1e-9 { p.rigid(p.center, scale(1.0 / radius, rng.in_ball())); }
        } else {
            let i = choice - 2;
            p.twist(i, &torsions[i], rng.angle(&torsions[i]) - p.angles[i])?;
        }
        Some(())
    }

    pub fn chain(&self, initial: &Pose, rot: &[Torsion], cfg: &Schedule, index: usize,
                 ligand_id: usize, local: &mut Local) -> Option<State> {
        let key = (ligand_id as u64).wrapping_mul(cfg.chains as u64).wrapping_add(index as u64);
        let mut rng = Stream(Stream(crate::chain_origin(cfg.seed, key)).next());
        let mut current = initial.clone();
        if cfg.randomize { self.randomize(&mut current, rot, cfg, index, &mut rng)?; }
        if cfg.steps == 0 {
            let e = self.cartesian(&current.xyz, &mut local.g);
            if !e.is_finite() { return None; }
            return Some(State { pose: current, energy: e, chain: index });
        }
        // A randomized chain scores its first mutation. A warm chain also
        // competes with the locally minimized input, even on the first move.
        if cfg.randomize { self.mutate(&mut current, rot, cfg.fixed, &mut rng)?; }
        let mut e = local.optimize(self, rot, &mut current, cfg.fixed, cfg.local_steps)?.energy;
        let mut best = State { pose: current.clone(), energy: e, chain: index };
        let mut trial = current.clone();
        let start = if cfg.randomize { 1 } else { 0 };
        for _ in start..cfg.steps {
            trial.clone_from(&current);
            self.mutate(&mut trial, rot, cfg.fixed, &mut rng)?;
            let value = local.optimize(self, rot, &mut trial, cfg.fixed, cfg.local_steps)?.energy;
            let draw = value > e && rng.unit() < ((e - value)/1.2).exp();
            let (accepted, improved) = crate::mc_step(e, best.energy, value, draw);
            if improved {
                best.pose.clone_from(&trial);
                best.energy = value;
            }
            if accepted {
                std::mem::swap(&mut current, &mut trial);
                e = value;
            }
        }
        Some(best)
    }

    /// Assign whole chains to workers. All per-chain buffers are private,
    /// and the energy/chain ordering below removes scheduling dependence.
    pub fn chains(&self, base: &Pose, rot: &[Torsion], cfg: &Schedule, ligand_id: usize,
                  workers: usize, main: &mut Local) -> Option<Vec<State>> {
        if workers == 0 || workers > cfg.chains { return None; }
        let partition = |start: usize, local: &mut Local| {
            let mut states = Vec::new();
            for id in (start..cfg.chains).step_by(workers) {
                states.push(self.chain(base, rot, cfg, id, ligand_id, local)?);
            }
            Some(states)
        };
        if workers == 1 { return partition(0, main); }
        std::thread::scope(|scope| {
            let mut handles = Vec::new();
            for worker in 1..workers {
                handles.push(scope.spawn(move || {
                    let mut local = Local::new(base, cfg.fixed);
                    partition(worker, &mut local)
                }));
            }
            let mut states = partition(0, main)?;
            for handle in handles {
                states.extend(handle.join().ok()??);
            }
            Some(states)
        })
    }

    pub fn shortlist(&self, mut states: Vec<State>, cfg: &Schedule, rot: &[Torsion],
                     cluster: &[usize], local: &mut Local) -> Option<Vec<State>> {
        states.sort_by(|a,b| a.energy.total_cmp(&b.energy).then(a.chain.cmp(&b.chain)));
        let cutoff = crate::rmsd::Cutoff::new(cfg.rmsd, cluster);
        let mut selected = cutoff.representatives(states, |s| &s.pose.xyz);
        if cfg.refine > 0 {
            for state in &mut selected {
                state.energy = local.optimize(self, rot, &mut state.pose, cfg.fixed, cfg.refine)?.energy;
            }
            selected.sort_by(|a,b| a.energy.total_cmp(&b.energy).then(a.chain.cmp(&b.chain)));
        }
        if let Some(p) = self.inner {
            if selected.iter().any(|s| inside(&s.pose.xyz, self.lig, p)) {
                selected.retain(|s| inside(&s.pose.xyz, self.lig, p));
            }
        }
        let bound = selected.first()?.energy + cfg.energy_range;
        selected.truncate(cfg.pool.max(cfg.write));
        selected.retain(|s| s.energy <= bound);
        Some(selected)
    }
}
