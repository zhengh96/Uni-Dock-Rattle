//! Twelve binary64 words in A, B, C, D order. Return sign, magnitude word and binary exponent.
pub fn run() -> u8 {
    let mut line = String::new();
    loop {
        line.clear();
        match std::io::stdin().read_line(&mut line) {
            Ok(0) => return 0,
            Err(_) => return 1,
            Ok(_) => {}
        }
        let mut words = line.split_ascii_whitespace();
        let mut points = [[0.0; 3]; 4];
        for point in &mut points {
            for scalar in point {
                let Some(bits) = words.next().and_then(|s| s.parse::<u64>().ok()) else { return 2; };
                *scalar = f64::from_bits(bits);
            }
        }
        if words.next().is_some() { return 2; }
        let [a, b, c, d] = points;
        match crate::cutoff::orientation(a, b, c, d) {
            Some((s, m, e)) => println!("{} {} {}", s, m.to_bits(), e),
            None => println!("invalid"),
        }
    }
}
