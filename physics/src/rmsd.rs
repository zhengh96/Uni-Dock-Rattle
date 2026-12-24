//! Squared RMSD in the common receptor frame, without a rigid fit.
use crate::geometry::{separation, Point};

pub struct Cutoff<'a> {
    mask: &'a [usize],
    radius: f64,
    lower: f64,
    upper: f64,
    pub threshold: f64,
}

impl<'a> Cutoff<'a> {
    /// Keep the first representative in priority order. A rejected pose
    /// cannot suppress a later candidate because proximity is not transitive.
    pub fn representatives<T>(&self, ordered: Vec<T>, xyz: impl Fn(&T) -> &[Point]) -> Vec<T> {
        let mut selected = Vec::new();
        for pose in ordered {
            if !selected.iter().any(|old| self.similar(xyz(old), xyz(&pose))) {
                selected.push(pose);
            }
        }
        selected
    }

    pub fn new(radius: f64, mask: &'a [usize]) -> Self {
        let count = mask.len() as f64;
        let (_, threshold) = crate::rmsd_limit(radius, count);
        let (lower, upper) = crate::rmsd_edges(threshold, count);
        Self { mask, radius, lower, upper, threshold }
    }

    #[inline]
    pub fn similar(&self, left: &[Point], right: &[Point]) -> bool {
        if self.mask.is_empty() { return crate::below(0.0, self.radius); }
        if !(self.radius > 0.0) { return false; }
        let exact = || crate::cutoff::within_rmsd(left, right, self.mask, self.radius);
        if self.radius > 8.0 || self.mask.len() > 8192 { return exact(); }
        let mut sum = 0.0;
        for &i in self.mask {
            let a = left[i];
            let b = right[i];
            for k in 0..3 {
                if !(a[k].abs() <= 16384.0 && b[k].abs() <= 16384.0) { return exact(); }
            }
            sum = crate::accumulate(sum, separation(a, b).1);
            if crate::below(self.upper, sum) { return false; }
        }
        crate::below(sum, self.lower) || exact()
    }
}
