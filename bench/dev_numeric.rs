//! Unverified development preview of the Rattle function bodies.
include!(concat!(env!("UNIDOCK_DEV_DIALECT"), "/kernels.rs"));
#[path = "../physics/src/rmsd.rs"]
pub mod rmsd;
#[path = "../physics/src/geometry.rs"]
pub mod geometry;
#[path = "../physics/src/cutoff.rs"]
pub mod cutoff;
#[path = "../numeric/src/driver.rs"]
mod driver;

fn main() -> std::process::ExitCode { std::process::ExitCode::from(driver::run()) }
