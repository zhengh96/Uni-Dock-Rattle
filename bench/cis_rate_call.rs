// Experimental kind-1 consumer. Pass the unmodified ramp for the same
// distance, sign and share. Leave all other penalty kinds untouched.
fn after_threefold(
    dist: f64,
    negative: bool,
    share: f64,
    ramp: (f64, f64, f64, f64, f64),
) -> f64 {
    let (width, height, _, old_rate, _) = ramp;
    if height == width
        && 0.0 < dist && dist < width && width <= 1.75
        && 0.0 < share && share <= 1.1235582092889474e307 * width
    {
        cis_rate(dist, !negative, width, share)
    } else {
        old_rate
    }
}
