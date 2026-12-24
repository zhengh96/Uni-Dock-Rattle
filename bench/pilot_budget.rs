
// A separate optimizer sees the complete pose before the live call. Its
// result can leave the diagnostic only through stderr.
fn pilot_budget(chain: usize, step: usize, original: &Pose, obj: &Search,
                rot: &[Torsion], cfg: &Schedule) -> Option<()> {
    use crate::minimize::Stop;
    let mut pose = original.clone();
    let mut work = Local::new(&pose, cfg.fixed);
    let limit = cfg.local_steps.checked_mul(2)?;
    let m = work.optimize(obj, rot, &mut pose, cfg.fixed, limit)?;
    let why = match m.stop {
        Stop::Gradient => "Gradient",
        Stop::LineSearch => "LineSearch",
        Stop::Iterations => "Iterations",
    };
    eprintln!("budget {} {} {} {} {} {} {}", chain, step, m.energy.to_bits(),
              m.steps, m.evaluations, m.norm.to_bits(), why);
    for (i, p) in pose.xyz.iter().enumerate() {
        eprintln!("longxyz {} {} {} {} {} {}", chain, step, i,
                  p[0].to_bits(), p[1].to_bits(), p[2].to_bits());
    }
    Some(())
}
