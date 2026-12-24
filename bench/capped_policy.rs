
// The diagnostic loads counts only, once per chain and once at refinement.
struct Budget {
    mode: usize,
    left: usize,
    slots: usize,
}

impl Budget {
    fn load(index: usize, slots: usize, refine: bool) -> Option<Self> {
        let line = std::env::var("UDR_CEILING").ok()?;
        let numbers = line.split_whitespace().map(|n| n.parse::<usize>())
            .collect::<Result<Vec<_>, _>>().ok()?;
        if numbers.len() != 66 || numbers[0] > 2 || index >= 64 || slots == 0 { return None; }
        let left = if refine { numbers[1] } else { numbers[index+2] };
        if left < slots || left > 1_000_000 { return None; }
        Some(Self { mode: if refine { 0 } else { numbers[0] }, left, slots })
    }

    fn plan(&self, work: &mut Workspace, n: usize, previous: Option<f64>) -> usize {
        let available = self.left - self.slots + 1;
        work.allowance = match self.mode {
            0 => available,
            1 => self.left / self.slots,
            _ => available.min((3 * self.left) / (2 * self.slots)),
        };
        work.check_at = usize::MAX;
        if self.mode == 2 {
            if let Some(best) = previous {
                work.check_at = 3 * n / 4;
                work.bound = best + 1.2;
            }
        }
        if self.mode == 0 { n } else { 2 * n }
    }

    fn charge(&mut self, work: &Workspace, m: &Minimum) -> Option<()> {
        if m.evaluations > work.allowance || m.evaluations == 0 { return None; }
        let value = m.checked.map(|v| v.to_bits()).unwrap_or(0);
        eprintln!("cap {} {} {} {} {} {}", self.left, self.slots, work.allowance,
                  m.interrupt, m.checked.is_some(), value);
        self.left -= m.evaluations;
        self.slots -= 1;
        Some(())
    }
}
