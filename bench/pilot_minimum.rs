
// Report the returned Minimum, including zero-step and rejected proposals.
fn pilot_minimum(chain: usize, step: usize, m: &Minimum) {
    use crate::minimize::Stop;
    let stop = match m.stop {
        Stop::Gradient => "Gradient",
        Stop::LineSearch => "LineSearch",
        Stop::Iterations => "Iterations",
    };
    eprintln!("minimum {} {} {} {} {} {} {}", chain, step, m.energy.to_bits(),
              m.steps, m.evaluations, m.norm.to_bits(), stop);
}
