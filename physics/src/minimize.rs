//! Inverse BFGS with Armijo backtracking. A rejected step cannot replace the
//! incumbent. The step stored in the secant pair is the one actually evaluated.

#[inline]
fn product(a: &[f64], b: &[f64]) -> f64 {
    a.iter().zip(b).map(|(&x, &y)| x * y).sum()
}

fn scaled_identity(h: &mut [f64], n: usize, diagonal: f64) {
    h.fill(0.0);
    for i in 0..n { h[i*n+i] = diagonal; }
}

fn multiply(h: &[f64], v: &[f64], result: &mut [f64]) {
    for (row, y) in h.chunks_exact(v.len()).zip(result) {
        *y = product(row, v);
    }
}

#[derive(Debug, PartialEq, Clone, Copy)]
pub enum Stop {
    Gradient,
    LineSearch,
    Iterations,
}

pub struct Minimum {
    pub energy: f64,
    pub steps: usize,
    pub evaluations: usize,
    pub norm: f64,
    pub stop: Stop,
}

pub struct Workspace {
    h: Vec<f64>,
    g: Vec<f64>,
    trial_g: Vec<f64>,
    trial: Vec<f64>,
    direction: Vec<f64>,
    y: Vec<f64>,
    hy: Vec<f64>,
}

impl Workspace {
    pub fn new(n: usize) -> Self {
        Self {
            h: vec![0.0; n*n], g: vec![0.0; n], trial_g: vec![0.0; n], trial: vec![0.0; n],
            direction: vec![0.0; n], y: vec![0.0; n], hy: vec![0.0; n],
        }
    }

    pub fn minimize<F>(&mut self, x: &mut [f64], limit: usize, tolerance: f64, evaluate: F)
        -> Option<Minimum>
    where F: FnMut(&[f64], &mut [f64]) -> Option<f64> {
        self.projected(x, limit, tolerance, f64::INFINITY, evaluate, |_,_,_| true)
    }

    pub fn projected<F,P>(&mut self, x: &mut [f64], limit: usize, tolerance: f64, max_step: f64,
                          mut evaluate: F, mut project: P) -> Option<Minimum>
    where F: FnMut(&[f64], &mut [f64]) -> Option<f64>,
          P: FnMut(&[f64], &[f64], &mut [f64]) -> bool {
        let n = x.len();
        if n != self.g.len() || !x.iter().all(|v| v.is_finite()) { return None; }
        let mut e = evaluate(x, &mut self.g)?;
        let mut gg = product(&self.g, &self.g);
        if !e.is_finite() || !gg.is_finite() { return None; }
        let mut evaluations = 1;
        let mut steps = 0;
        let mut scaled = false;
        let mut stop = Stop::Iterations;
        let bounded = max_step.is_finite();
        let mut retry = false;
        let start = if bounded && n > 0 { 0.05 / (gg / n as f64).sqrt().max(1e-6) } else { 1.0 };
        scaled_identity(&mut self.h, n, start);
        while steps < limit {
            if gg <= tolerance*tolerance || n == 0 { stop = Stop::Gradient; break; }
            multiply(&self.h, &self.g, &mut self.direction);
            let descent = product(&self.g, &self.direction);
            if !descent.is_finite() || descent <= 0.0 {
                scaled_identity(&mut self.h, n, 1.0);
                self.direction.copy_from_slice(&self.g);
                scaled = false;
            }
            let mut alpha = 1.0;
            if bounded {
                let mut largest = 0.0_f64;
                for v in &self.direction { largest = largest.max(v.abs()); }
                if largest > max_step { alpha = max_step / largest; }
            }
            let mut accepted = None;
            let attempts = if bounded { 24 } else { 16 };
            for _ in 0..attempts {
                for i in 0..n { self.trial[i] = x[i] - alpha * self.direction[i]; }
                let feasible = project(x, &self.g, &mut self.trial);
                let mut predicted = 0.0;
                for i in 0..n { predicted += (self.trial[i] - x[i]) * self.g[i]; }
                if feasible && predicted < 0.0 && self.trial.iter().all(|v| v.is_finite()) {
                    evaluations += 1;
                    if let Some(next) = evaluate(&self.trial, &mut self.trial_g) {
                        if next.is_finite() && crate::armijo(e, next, predicted) {
                            let norm2 = product(&self.trial_g, &self.trial_g);
                            if norm2.is_finite() { accepted = Some((next, norm2)); break; }
                        }
                    }
                }
                alpha *= 0.5;
            }
            let Some((next, norm2)) = accepted else {
                if bounded && !retry && steps > 0 {
                    retry = true;
                    scaled = false;
                    scaled_identity(&mut self.h, n, start);
                    continue;
                }
                stop = Stop::LineSearch;
                break;
            };
            retry = false;
            for i in 0..n {
                self.y[i] = self.trial_g[i] - self.g[i];
                self.direction[i] = self.trial[i] - x[i];
            }
            x.copy_from_slice(&self.trial);
            self.g.copy_from_slice(&self.trial_g);
            e = next;
            gg = norm2;
            steps += 1;
            if steps == limit { break; }
            let s = &self.direction;
            let curvature = product(s, &self.y);
            let yy = product(&self.y, &self.y);
            let ss = product(s, s);
            if !curvature.is_finite() || curvature <= 1.0e-12 * (ss * yy).sqrt() || yy == 0.0 {
                continue;
            }
            if !scaled {
                scaled_identity(&mut self.h, n, curvature / yy);
                scaled = true;
            }
            multiply(&self.h, &self.y, &mut self.hy);
            let rho = 1.0 / curvature;
            let factor = rho * (1.0 + rho * product(&self.y, &self.hy));
            for i in 0..n {
                for j in 0..=i {
                    let h = crate::bfgs_entry(self.h[i*n+j], factor, rho, s[i], s[j], self.hy[i], self.hy[j]);
                    self.h[i*n+j] = h;
                    self.h[j*n+i] = h;
                }
            }
        }
        if gg <= tolerance*tolerance { stop = Stop::Gradient; }
        Some(Minimum { energy: e, steps, evaluations, norm: gg.sqrt(), stop })
    }
}
