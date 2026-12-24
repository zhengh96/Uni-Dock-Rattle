//! Development-only adapter. One row is A, B, C, D as twelve decimal u64 words.
include!(concat!(env!("UNIDOCK_DEV_DIALECT"), "/kernels.rs"));
#[path = "../physics/src/geometry.rs"]
pub mod geometry;
#[path = "../physics/src/cutoff.rs"]
pub mod cutoff;

#[path = "orientation/src/driver.rs"]
mod driver;

fn main() -> std::process::ExitCode { std::process::ExitCode::from(driver::run()) }
