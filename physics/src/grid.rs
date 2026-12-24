//! Build lists in receptor order so the final fold matches a direct scan.
use crate::{cell_separation, clipped_window, grid_address, grid_cell, raster};
use crate::geometry::Point;
use crate::score::Pocket;

pub struct Grid {
    origin: Point,
    shape: [u16; 3],
    lists: Vec<Vec<usize>>,
}

#[inline]
fn ticks(origin: Point, p: Point) -> Option<[u32; 3]> {
    let mut result = [0; 3];
    for i in 0..3 {
        let (scaled, shifted) = crate::shifted_tick(p[i], origin[i]);
        let (allowed, index) = crate::grid_index(scaled, shifted);
        if !allowed { return None; }
        result[i] = index;
    }
    Some(result)
}

impl Grid {
    pub fn build(pocket: Pocket, xyz: &[Point], heavy: &[usize]) -> Option<Self> {
        let mut origin = pocket.low;
        let mut end = pocket.high;
        for k in 0..3 {
            origin[k] -= 8.0;
            end[k] += 8.0;
        }
        let shape = ticks(origin, end)?.map(|v| grid_cell(v) + 1);
        // Each axis has at most 2148 cells on the u32 lattice. Limit empty
        // tables for wide, sparse pockets, retaining the exact scan path.
        let n = u64::from(shape[0]) * u64::from(shape[1]) * u64::from(shape[2]);
        if n > 524_288 || heavy.len() > 65_536 { return None; }
        let mut grid = Self { origin, shape, lists: vec![Vec::new(); n as usize] };
        for &index in heavy {
            let p = ticks(origin, *xyz.get(index)?)?;
            let mut lower = [[0u32; 9]; 3];
            let mut start = [0; 3];
            let mut count = [0; 3];
            for i in 0..3 {
                if grid_cell(p[i]) >= shape[i] { return None; }
                let (lo, len) = clipped_window(p[i], shape[i]);
                start[i] = lo;
                count[i] = usize::from(len);
                for k in 0..count[i] {
                    lower[i][k] = cell_separation(p[i], u32::from(lo) + k as u32);
                }
            }
            for a in 0..count[0] {
                for b in 0..count[1] {
                    let base = grid_address(start[0] + a as u16, start[1] + b as u16,
                                            start[2], shape[1], shape[2]) as usize;
                    for c in 0..count[2] {
                        if raster(lower[0][a], lower[1][b], lower[2][c]) {
                            grid.lists[base + c].push(index);
                        }
                    }
                }
            }
        }
        Some(grid)
    }

    #[inline]
    pub fn lookup(&self, p: Point) -> Option<&[usize]> {
        let [x,y,z] = ticks(self.origin, p)?.map(grid_cell);
        let [nx, ny, nz] = self.shape;
        if x >= nx || y >= ny || z >= nz { return None; }
        let i = grid_address(x, y, z, ny, nz) as usize;
        Some(&self.lists[i])
    }
}
