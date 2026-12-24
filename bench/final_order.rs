// Append to an isolated pipeline.rs. The ring field is a synthetic tag,
// independent of the input position and excluded from the final sort key.
pub fn final_order(text: &str) -> Option<()> {
    let mut fields = text.split_whitespace();
    let mut read = || fields.next()?.parse::<u64>().ok();
    let limit = read()?;
    let radius = f64::from_bits(read()?);
    let external = read()?;
    let mask = read()?;
    let n = read()?;
    if n > 8 || limit > 8 || external > 1 || mask > 1 || !(0.0..=8.0).contains(&radius) {
        return None;
    }
    let mut rows = Vec::new();
    let mut seen = [false; 8];
    for _ in 0..n {
        let tag = read()?;
        if tag >= 8 || seen[tag as usize] { return None; }
        seen[tag as usize] = true;
        let x = f64::from_bits(read()?);
        let pose = PoseEnergy {
            intra: f64::from_bits(read()?),
            inter: f64::from_bits(read()?),
            penalty: f64::from_bits(read()?),
        };
        let bias = f64::from_bits(read()?);
        if !(-16384.0..=16384.0).contains(&x) || !(bias + pose.score()).is_finite() {
            return None;
        }
        rows.push(Ranked { xyz: vec![[x, 0.0, 0.0]], pose, ring: tag as f64, bias });
    }
    if fields.next().is_some() { return None; }
    let indices: &[usize] = if mask == 1 { &[0] } else { &[] };
    let result = rank_poses(rows, external == 1, limit as usize, radius, indices);
    print!("{}", result.len());
    for entry in result {
        print!(" {} {} {} {} {} {} {}", entry.ring.to_bits(), entry.xyz[0][0].to_bits(),
               entry.pose.intra.to_bits(), entry.pose.inter.to_bits(), entry.pose.penalty.to_bits(),
               entry.bias.to_bits(), (entry.pose.score() + entry.bias).to_bits());
    }
    println!();
    Some(())
}
