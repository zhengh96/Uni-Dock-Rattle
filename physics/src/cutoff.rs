//! Strict 8 Å contact on the exact real values of the six binary64 coordinates.
use crate::geometry::Point;

const WIDTH: usize = 26;
const MASK: u64 = (1_u64 << WIDTH) - 1;
// In units of 2^-1074 a finite binary64 has at most 2098 bits. Each coordinate
// occupies three consecutive radix-2^26 digits with highest index at most 80.
const BINS: usize = 161;

fn digits(x: f64, sign: i64) -> (usize, [i64; 3]) {
    let bits = x.to_bits();
    let exp = ((bits >> 52) & 2047) as usize;
    let frac = bits & ((1_u64 << 52) - 1);
    let m = if exp == 0 { frac } else { frac + (1_u64 << 52) };
    let start = exp.saturating_sub(1);
    let shift = start % WIDTH;
    let s = if bits >> 63 == 0 { sign } else { -sign };
    (start / WIDTH, [
        s * (((m & MASK) << shift) & MASK) as i64,
        s * ((m >> (WIDTH - shift)) & MASK) as i64,
        s * (m >> (2 * WIDTH - shift)) as i64,
    ])
}

// Signed volume in units of 2^-3222. A product touches bins 0..=240.
// Two extra bins hold the carries: 24 * 2^(3*2098) < 2^(243*26).
const VOLUME_BINS: usize = 243;
type Coordinate = (usize, [i64; 3]);

fn volume_product(bins: &mut [i128; VOLUME_BINS], sign: i128,
                  x: Coordinate, y: Coordinate, z: Coordinate) {
    for i in 0..3 {
        if x.1[i] == 0 { continue; }
        for j in 0..3 {
            if y.1[j] == 0 { continue; }
            // The first product fits in 52 magnitude bits. Widen before the third.
            let xy = sign * i128::from(x.1[i] * y.1[j]);
            for k in 0..3 {
                let index = x.0 + i + y.0 + j + z.0 + k;
                bins[index] += xy * i128::from(z.1[k]);
            }
        }
    }
}

fn determinant(bins: &mut [i128; VOLUME_BINS], x: &[Coordinate; 3],
               y: &[Coordinate; 3], z: &[Coordinate; 3]) {
    for i in 0..3 {
        let j = (i + 1) % 3;
        let k = (i + 2) % 3;
        volume_product(bins, 1, x[i], y[j], z[k]);
        volume_product(bins, -1, x[i], y[k], z[j]);
    }
}

fn normalized_volume(bins: &mut [i128; VOLUME_BINS]) -> (i8, f64, i32) {
    // Every raw coefficient has magnitude < 24 * 27 * 2^78 < 2^88.
    // The final floor carry is -1 for negative volumes and 0 otherwise.
    let mut carry = 0_i128;
    for &bin in bins.iter() { carry = (carry + bin) >> WIDTH; }
    let sign = if carry < 0 { -1_i8 } else { 1_i8 };
    let mut end = 0;
    carry = 0;
    for i in 0..VOLUME_BINS {
        let sum = i128::from(sign) * bins[i] + carry;
        bins[i] = sum & i128::from(MASK);
        if bins[i] != 0 { end = i + 1; }
        carry = sum >> WIDTH;
    }
    if end == 0 { return (0, 0.0, 0); }

    // Four leading digits span 79..104 significant bits. Keep all digits
    // for shorter values and consult the tail for midpoint decisions.
    let first = end.saturating_sub(4);
    let mut head = 0_u128;
    for i in 0..(end - first) {
        head = (head << WIDTH) | bins[end - 1 - i] as u128;
    }
    let bits = 128 - head.leading_zeros() as usize;
    let mut exponent = (first * WIDTH + bits - 1) as i32 - 3222;
    let mut mantissa = if bits <= 53 {
        head << (53 - bits)
    } else {
        let shift = bits - 53;
        let kept = head >> shift;
        let rest = head & ((1_u128 << shift) - 1);
        let half = 1_u128 << (shift - 1);
        let mut sticky = false;
        if rest == half {
            for i in 0..first {
                if bins[i] != 0 { sticky = true; break; }
            }
        }
        if rest > half || (rest == half && (sticky || kept & 1 != 0)) { kept + 1 } else { kept }
    };
    if mantissa == 1_u128 << 53 {
        mantissa >>= 1;
        exponent += 1;
    }
    let fraction = mantissa as u64 & ((1_u64 << 52) - 1);
    (sign, f64::from_bits((1023_u64 << 52) | fraction), exponent)
}

/// Exact sign of ((a-b) × (d-c)) · (c-b) on the input binary64 values.
/// Return (sign, m, e) for the nearest-even 53-bit magnitude m * 2^e,
/// 1 <= m < 2. Exact zero maps to (0, 0, 0). Nonfinite inputs give None.
#[cold]
#[inline(never)]
pub fn orientation(a: Point, b: Point, c: Point, d: Point) -> Option<(i8, f64, i32)> {
    let points = [a, b, c, d];
    let mut words = [[(0_usize, [0_i64; 3]); 3]; 4];
    for i in 0..4 {
        for j in 0..3 {
            let x = points[i][j];
            if !x.is_finite() { return None; }
            words[i][j] = digits(x, 1);
        }
    }
    // Expand before subtracting to avoid overflow and lost low bits.
    // [a-b,d-c,c-b] = [a,d,c] + [b,c,d] + [a,b,d] + [a,c,b].
    let mut bins = [0_i128; VOLUME_BINS];
    determinant(&mut bins, &words[0], &words[3], &words[2]);
    determinant(&mut bins, &words[1], &words[2], &words[3]);
    determinant(&mut bins, &words[0], &words[1], &words[3]);
    determinant(&mut bins, &words[0], &words[2], &words[1]);
    Some(normalized_volume(&mut bins))
}

fn outer(bins: &mut [i64; BINS], factor: i64, x: (usize, [i64; 3]), y: (usize, [i64; 3])) {
    for i in 0..3 {
        for j in 0..3 {
            bins[(x.0 + i) + (y.0 + j)] += factor * (x.1[i] * y.1[j]);
        }
    }
}

fn expansion(a: Point, b: Point, threshold: i64) -> [i64; BINS] {
    let mut bins = [0_i64; BINS];
    bins[82] = -threshold;
    for axis in 0..3 {
        let x = digits(a[axis], 1);
        let y = digits(b[axis], -1);
        outer(&mut bins, 1, x, x);
        outer(&mut bins, 1, y, y);
        outer(&mut bins, 2, x, y);
    }
    bins
}

/// Signed coefficients of (|a-b|² − 64) × 2^2148 for finite inputs.
pub fn coefficients(a: Point, b: Point) -> [i64; BINS] {
    expansion(a, b, 1_i64 << 22)
}

/// Sign of the exact masked sum of |a-b|² − radius² in units of 2^-2148.
#[cold]
#[inline(never)]
pub fn within_rmsd(left: &[Point], right: &[Point], mask: &[usize], radius: f64) -> bool {
    if !radius.is_finite() || radius <= 0.0 { return false; }
    let r = digits(radius, 1);
    let mut total = [0_i128; BINS];
    for &i in mask {
        let a = left[i];
        let b = right[i];
        for axis in 0..3 {
            if !a[axis].is_finite() || !b[axis].is_finite() { return false; }
        }
        let mut term = expansion(a, b, 0);
        outer(&mut term, -1, r, r);
        // Each term has weight at most 117 * 2^52, even before cancellation.
        for k in 0..BINS { total[k] += term[k] as i128; }
    }
    let mut carry = 0_i128;
    for bin in total { carry = (carry + bin) >> WIDTH; }
    carry < 0
}

pub fn negative(bins: &[i64; BINS]) -> bool {
    crate::negative_bins(bins)
}

#[test]
fn public_bin_sign_handles_extreme_adjacent_coefficients() {
    for (value, sign) in [(i64::MAX, false), (i64::MIN, true)] {
        let mut bins = [0; BINS];
        bins[BINS - 2..].fill(value);
        assert_eq!(negative(&bins), sign);
        bins[BINS - 1] = if sign { 1 } else { -1 };
        assert_eq!(negative(&bins), sign);
    }
}

#[cold]
#[inline(never)]
fn strict(a: Point, b: Point) -> bool {
    negative(&coefficients(a, b))
}

#[cold]
#[inline(never)]
fn inner_strict(a: Point, b: Point) -> bool {
    // (49 / 4) × 2^2148 = (49 × 2^14) × (2^26)^82.
    negative(&expansion(a, b, 49_i64 << 14))
}

/// One receptor atom contributes -11, +1 or 0 to the placement score.
#[inline]
pub fn shell(a: Point, b: Point) -> i64 {
    let (_, squared) = crate::geometry::separation(a, b);
    if !inside(a, b, squared) { return 0; }
    let (inner, outer) = crate::cavity_edges(squared);
    if inner || (!outer && inner_strict(a, b)) { -11 } else { 1 }
}

#[inline]
pub fn inside(a: Point, b: Point, squared: f64) -> bool {
    // For squared = displacement2(a,b).3 the proven error near 64 is
    // below 2^-40 Å². Greater separations cannot enter the uncertainty band.
    let (inner, outer) = crate::contact_edges(squared);
    inner || (!outer && squared.is_finite() && strict(a, b))
}

#[cfg(test)]
mod word_tests {
    use super::digits;

    #[test]
    fn signed_digits_before_squaring() {
        // Reversing both signs leaves all squared coefficients unchanged.
        // Place the known input bits individually in units of 2^-1074.
        for e in 0_u64..=2046 {
            let first = e.max(1) - 1;
            let offset = first / 26;
            let fractions = (0..52).map(|i| 1_u64 << i).chain([0, (1_u64 << 52) - 1]);
            for frac in fractions {
                let mantissa = if e > 0 { frac + (1_u64 << 52) } else { frac };
                let mut chunks = [0_i64; 3];
                for i in 0..53 {
                    if (mantissa >> i) & 1 == 1 {
                        let position = first + i;
                        chunks[(position / 26 - offset) as usize] += 1_i64 << (position % 26);
                    }
                }
                for sign_bit in [0, 1] {
                    let bits = (sign_bit << 63) | (e << 52) | frac;
                    for factor in [-1, 1] {
                        let expected = chunks.map(|x| if sign_bit == 0 { x * factor } else { -x * factor });
                        assert_eq!(digits(f64::from_bits(bits), factor), (offset as usize, expected),
                                   "word {bits:016x}, factor {factor}");
                    }
                }
            }
        }
    }
}
