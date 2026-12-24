use objective::{Bias, Search, RING};

fn main() {
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let mut fields = line.splitn(4, ' ');
        let name = fields.next().unwrap();
        let bias = match fields.next().unwrap() {
            "off" => Bias::Off,
            "gaussian" => Bias::Gaussian(1.0),
            "alignment" => Bias::Alignment(1.0),
            _ => panic!("invalid bias"),
        };
        let torsion_strain = fields.next().unwrap().parse::<f64>().unwrap();
        let batch = input::parse(fields.next().unwrap()).unwrap();
        let item = &batch.inputs[0];
        assert!(item.ligand.pairs.is_empty() && batch.receptor.heavy.is_empty());
        let search = Search {
            rec: &batch.receptor, lig: &item.ligand, angular: false, inner: None,
            anchors: &item.anchors, rings: &item.rings, bias, ring_weights: RING,
            weights: vina::Weights { torsion_strain, ..vina::SEARCH },
        };
        println!("case {name}");
        let mut gradient = vec![[f64::NAN; 3]; item.xyz.len()];
        let result = search.cartesian(&item.xyz, &mut gradient);
        assert!(gradient.iter().flatten().all(|v| v.is_finite()));
        println!("end {}", result.to_bits());
    }
}

#[cfg(observe)]
mod observed {
    use super::*;
    use geometry::Point;
    use objective::{Anchor, Ring, RingWeights};
    use score::Ligand;
    use torsion::Penalty;

    impl Bias {
        pub fn accumulate(self, rows: &[Anchor], lig: &Ligand, x: &[Point], g: &mut [Point]) -> f64 {
            println!("tail");
            let label = match self {
                Bias::Off => "off",
                Bias::Gaussian(_) => "gaussian",
                Bias::Alignment(_) => "alignment",
            };
            let result = self.raw_bias(rows, lig, x, g);
            println!("bias {label} {}", result.to_bits());
            result
        }
    }

    impl Ring {
        pub fn add_gradient(&self, x: &[Point], g: &mut [Point], w: RingWeights, k: f64) -> f64 {
            let result = self.raw_ring(x, g, w, k);
            println!("ring {} {} {}", self.strength.to_bits(), k.to_bits(), result.to_bits());
            result
        }
    }

    pub fn strain(rows: &[Penalty], x: &[Point], g: Option<&mut [Point]>, weight: f64) -> f64 {
        println!("strain {} {}", weight.to_bits(), rows.len());
        let subtotal = torsion::raw_strain(rows, x, g, weight);
        println!("subtotal {}", subtotal.to_bits());
        subtotal
    }

    pub fn accumulate(prior: f64, term: f64) -> f64 {
        let result = raw_add(prior, term);
        println!("add {} {} {}", prior.to_bits(), term.to_bits(), result.to_bits());
        result
    }

    pub fn strain_finish(prior: f64, weight: f64, subtotal: f64) -> (f64, f64) {
        let (product, result) = raw_finish(prior, weight, subtotal);
        println!("finish {} {} {} {} {}", prior.to_bits(), weight.to_bits(), subtotal.to_bits(),
                 product.to_bits(), result.to_bits());
        (product, result)
    }
}

#[cfg(observe)]
pub use observed::{accumulate, strain_finish};
