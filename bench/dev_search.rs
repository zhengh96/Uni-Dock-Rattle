//! Unverified development preview of the Rattle function bodies.
include!(concat!(env!("UNIDOCK_DEV_DIALECT"), "/kernels.rs"));
#[path = "../physics/src/rmsd.rs"]
pub mod rmsd;
#[path = "../physics/src/cutoff.rs"]
pub mod cutoff;
#[path = "../physics/src/forcefield.rs"]
pub mod forcefield;
#[path = "../physics/src/geometry.rs"]
pub mod geometry;
#[path = "../physics/src/grid.rs"]
pub mod grid;
#[path = "../physics/src/hydrogen.rs"]
pub mod hydrogen;
#[path = "../physics/src/input.rs"]
pub mod input;
#[path = "../physics/src/minimize.rs"]
pub mod minimize;
#[path = "../physics/src/objective.rs"]
pub mod objective;
#[path = "../physics/src/pipeline.rs"]
pub mod pipeline;
#[path = "../physics/src/pose.rs"]
pub mod pose;
#[path = "../physics/src/score.rs"]
pub mod score;
#[path = "../physics/src/search.rs"]
pub mod search;
#[path = "../physics/src/topology.rs"]
pub mod topology;
#[path = "../physics/src/torsion.rs"]
pub mod torsion;
#[path = "../physics/src/vina.rs"]
pub mod vina;

use std::io::{self, BufWriter, Read};

fn main() -> Result<(), &'static str> {
    let mut data = String::new();
    io::stdin().read_to_string(&mut data).map_err(|_| "input failed")?;
    pipeline::run(&data, &mut BufWriter::new(io::stdout().lock()))
}
