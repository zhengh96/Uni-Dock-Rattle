//! Unverified development preview of the Rattle function bodies.
include!(concat!(env!("UNIDOCK_DEV_DIALECT"), "/kernels.rs"));
#[path = "../physics/src/cutoff.rs"]
pub mod cutoff;
#[path = "../physics/src/grid.rs"]
pub mod grid;
#[path = "../physics/src/fixed.rs"]
pub mod fixed;
#[path = "../physics/src/geometry.rs"]
pub mod geometry;
#[path = "../physics/src/input.rs"]
pub mod input;
#[path = "../physics/src/objective.rs"]
pub mod objective;
#[path = "../physics/src/score.rs"]
pub mod score;
#[path = "../physics/src/topology.rs"]
pub mod topology;
#[path = "../physics/src/torsion.rs"]
pub mod torsion;
#[path = "../physics/src/vina.rs"]
pub mod vina;

use std::io::{self, Read};

fn main() -> std::process::ExitCode {
    let mut data = String::new();
    io::stdin().read_to_string(&mut data).unwrap();
    match fixed::run(&data) {
        Ok(()) => std::process::ExitCode::SUCCESS,
        Err(reason) => {
            eprintln!("{reason}");
            std::process::ExitCode::from(2)
        }
    }
}
