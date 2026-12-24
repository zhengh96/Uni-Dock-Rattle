// Experimental replacement for the external cutoff loop only.
struct RowHits<'a> {
    row: &'a [usize],
    squared: [f64; 8],
    mask: u32,
}

impl<'a> RowHits<'a> {
    #[inline]
    fn new(p: Point, xyz: &[Point], row: &'a [usize]) -> Self {
        let mut squared = [0.0; 8];
        let mut mask = 0_u32;
        for (lane, &j) in row.iter().enumerate() {
            let q = xyz[j];
            let (_, d2) = separation(p, q);
            squared[lane] = d2;
            let (inner, outer) = crate::contact_edges(d2);
            let hit = if inner | outer { inner } else { crate::cutoff::inside(p, q, d2) };
            mask |= (hit as u32) << lane;
        }
        Self { row, squared, mask }
    }

    #[inline]
    fn pop(&mut self) -> Option<(usize, f64)> {
        if self.mask == 0 { return None; }
        let lane = self.mask.trailing_zeros() as usize;
        self.mask &= self.mask - 1;
        Some((self.row[lane], self.squared[lane]))
    }
}
