
// Diagnostic build only. One single-ligand, single-worker request.
pub(crate) fn trace_snapshot(stage: &str, slot: usize, id: usize, energy: f64, xyz: &[Point]) {
    eprintln!("snapshot {} {} {} {} {}", stage, slot, id, energy.to_bits(), xyz.len());
    for point in xyz {
        eprintln!("xyz {} {} {}", point[0].to_bits(), point[1].to_bits(), point[2].to_bits());
    }
}
