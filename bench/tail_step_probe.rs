//! Standalone development comparison. No docking or Rattle translation.
mod geometry { pub type Point = [f64; 3]; }
mod angle;

mod observed {
    include!("observed.rs");

    fn emit(tag: &str, x: &Dyad) {
        print!("{tag} {} {}", x.base, x.top());
        for d in &x.limbs { print!(" {d}"); }
        println!();
    }

    // Supply the exact first-step inputs at the shift boundary and its
    // two neighbors. These three controls bypass the coordinate path.
    pub fn scalar(w: f64, tau: f64) -> Option<(bool, f64, f64)> {
        let w = Dyad::word(w);
        let total = Dyad::word(3.);
        let square = Dyad::word(4. * tau * tau);
        let term = total.mul(&square);
        let residual = w.scale(4).combine(&term, -1);
        height(&w, &total, tau, &square, term, residual, 1).map(|(r,u)| (true,r,u))
    }
}

fn output(tag: &str, result: Option<(bool, f64, f64)>) {
    match result {
        None => println!("{tag} none"),
        Some((active, rise, unit)) => println!("{tag} {active} {} {}", rise.to_bits(), unit.to_bits()),
    }
}

fn main() {
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let mut input = line.split_ascii_whitespace();
        let id = input.next().unwrap();
        let mode = input.next().unwrap();
        let mut words = input.map(|token| f64::from_bits(token.parse().unwrap()));
        let tau = words.next().unwrap();
        println!("case {id}");
        match mode {
            "scalar" => output("observed", observed::scalar(words.next().unwrap(), tau)),
            "frame" => {
                let fallback = words.next().unwrap();
                let points = std::array::from_fn(|_| std::array::from_fn(|_| words.next().unwrap()));
                let original = angle::resolve(points, tau, fallback);
                output("observed", observed::resolve(points, tau, fallback));
                output("original", original);
            }
            _ => panic!("wrong mode"),
        }
        assert!(words.next().is_none());
    }
}
