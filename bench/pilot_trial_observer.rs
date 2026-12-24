
// Diagnostic stderr only. Read existing words without another score or draw.
fn pilot_header(workers: usize, ligand: usize, cfg: &Schedule, atoms: usize, rot: &[Torsion]) {
    let ranged = rot.iter().filter(|t| !t.ranges.is_empty()).count();
    eprintln!("pilot1 {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {}",
              workers, cfg.seed, ligand, cfg.chains, cfg.steps, cfg.local_steps, cfg.refine,
              cfg.randomize, cfg.fixed, cfg.rmsd.to_bits(), cfg.energy_range.to_bits(),
              cfg.pool, cfg.write, atoms, rot.len(), ranged);
}

fn pilot_xyz(chain: usize, step: usize, xyz: &[Point]) {
    for (atom, p) in xyz.iter().enumerate() {
        eprintln!("xyz {} {} {} {} {} {}", chain, step, atom,
                  p[0].to_bits(), p[1].to_bits(), p[2].to_bits());
    }
}

fn pilot_initial(chain: usize, e: f64, state: u64, xyz: &[Point]) {
    eprintln!("init {} 0 {} {}", chain, e.to_bits(), state);
    pilot_xyz(chain, 0, xyz);
}

fn pilot_trial(chain: usize, step: usize, value: f64, current: f64, best: f64,
               accepted: bool, improved: bool, draw: bool, before: u64, after: u64, xyz: &[Point]) {
    eprintln!("trial {} {} {} {} {} {} {} {} {} {}", chain, step,
              value.to_bits(), current.to_bits(), best.to_bits(),
              accepted, improved, draw, before, after);
    pilot_xyz(chain, step, xyz);
}
