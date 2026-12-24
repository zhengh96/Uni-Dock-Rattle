#[cfg(test)]
#[path = "direct_grid.rs"]
mod direct;

#[cfg(test)]
mod checks {
    use super::*;

    #[test]
    fn exact_rows_and_order_control() {
        let rows = vec![vec![], vec![usize::MAX], vec![], vec![9, 4, 9, 1], vec![]];
        let packed = Packed::new(rows.clone());
        let mut mismatches = Vec::new();
        for (i, expected) in rows.iter().enumerate() {
            assert_eq!(packed.get(i), expected.as_slice());
            let mut wrong = packed.get(i).to_vec();
            wrong.reverse();
            if wrong != *expected { mismatches.push(i); }
        }
        assert_eq!(mismatches, [3]);
        assert_eq!(Packed::new(vec![]).offsets, [0]);
    }

    #[test]
    fn compare_each_grid_cell() {
        let pocket = Pocket { low: [-8.; 3], high: [8.; 3] };
        let mut xyz = Vec::new();
        for i in -4..=4 {
            for j in -4..=4 {
                for k in -4..=4 {
                    xyz.push([(3*i) as f64, (3*j) as f64, (3*k) as f64]);
                }
            }
        }
        let ids: Vec<_> = (0..xyz.len()).collect();
        let a = direct::Grid::build(pocket, &xyz, &ids).unwrap();
        let b = Grid::build(pocket, &xyz, &ids).unwrap();
        // 32,000,000 ticks span 16 cells of width 2,000,001.
        assert_eq!(b.shape, [16; 3]);
        let mut seen = 0;
        for i in 0..16 {
            for j in 0..16 {
                for k in 0..16 {
                    let p = [i, j, k].map(|v| 2.0 * f64::from(v) - 15.0);
                    assert_eq!(ticks(b.origin, p).unwrap().map(grid_cell), [i,j,k]);
                    let original = a.lookup(p).unwrap();
                    assert_eq!(b.lookup(p).unwrap(), original);
                    seen += original.len();
                }
            }
        }
        for p in [[-17., 0., 0.], [0., 18., 0.], [0., 0., f64::MAX]] {
            assert_eq!(a.lookup(p), None);
            assert_eq!(b.lookup(p), None);
        }
        assert_eq!(seen, b.lists.indices.len());
        let bytes = b.lists.offsets.capacity() * size_of::<u32>()
                  + b.lists.indices.capacity() * size_of::<usize>();
        println!("\nvisit {} {} {} {}", b.lists.offsets.len()-1, seen, direct::payload(&a), bytes);
    }
}
