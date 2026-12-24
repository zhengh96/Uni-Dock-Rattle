/// Only offsets are narrow. Original site IDs remain full usize values.
struct Packed {
    offsets: Vec<u32>,
    indices: Vec<usize>,
}

impl Packed {
    fn new(rows: Vec<Vec<usize>>) -> Self {
        // Grid::build visits <= 9^3 cells per heavy atom for <= 65,536 atoms.
        let count = rows.iter().map(Vec::len).sum::<usize>();
        let mut indices = Vec::with_capacity(count);
        let mut offsets = Vec::with_capacity(rows.len() + 1);
        offsets.push(0);
        for row in rows {
            indices.extend_from_slice(&row);
            offsets.push(u32::try_from(indices.len()).expect("bounded by grid visit count"));
        }
        Self { offsets, indices }
    }

    #[inline]
    fn get(&self, i: usize) -> &[usize] {
        &self.indices[self.offsets[i] as usize..self.offsets[i + 1] as usize]
    }
}
