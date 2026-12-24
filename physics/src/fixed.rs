//! Compact fixed-pose results for differential checks.
use crate::input::parse;
use crate::score::rescore;
use crate::vina::{RESCORE, STANDARD};

pub fn run(data: &str) -> Result<(), &'static str> {
    let batch = parse(data)?;
    for flex in &batch.inputs {
        let l = &flex.ligand;
        if flex.selected.len() > 1 { return Err("fixed probe requires one pose per molecule"); }
        let x = flex.selected.first().unwrap_or(&flex.xyz);
        let pose = rescore(&batch.receptor, l, x, RESCORE, batch.angular);
        let affinity = rescore(&batch.receptor, l, x, STANDARD, batch.angular);
        let mut atom_sum = 0.0;
        let mut receptor_sum = 0.0;
        for v in &pose.atoms { atom_sum += v[0]; }
        for v in &pose.receptor_atoms { receptor_sum += v[0]; }
        let values = [
            pose.score(), pose.intra, pose.inter, pose.penalty, affinity.intra, affinity.inter,
            affinity.affinity(affinity.intra, l.torsion_count), pose.torsion, pose.polar, pose.aromatic,
            atom_sum, receptor_sum,
        ];
        if !values.iter().all(|x| x.is_finite()) { return Err("nonfinite energy"); }
        print!("{} {} {} {}", batch.receptor.heavy.len(), l.pairs.len(), flex.rotations.len(), flex.ff_only.len());
        for value in values { print!(" {}", value); }
        println!();
    }
    Ok(())
}
