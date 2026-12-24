// Candidate host code for the external row only. The exact cutoff remains
// authoritative for every point on or between the rounded planes.
struct RowBounds {
    lo: Point,
    hi: Point,
}

impl RowBounds {
    #[inline]
    fn new(p: Point) -> Self {
        Self {
            lo: [accumulate(p[0], -8.0), accumulate(p[1], -8.0), accumulate(p[2], -8.0)],
            hi: [accumulate(p[0], 8.0), accumulate(p[1], 8.0), accumulate(p[2], 8.0)],
        }
    }

    #[inline]
    fn outside(&self, q: Point) -> bool {
        crate::below(q[0], self.lo[0]) | crate::below(self.hi[0], q[0]) |
        crate::below(q[1], self.lo[1]) | crate::below(self.hi[1], q[1]) |
        crate::below(q[2], self.lo[2]) | crate::below(self.hi[2], q[2])
    }
}
