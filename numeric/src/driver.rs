//! Read and write raw IEEE bit patterns to avoid decimal conversion in comparisons.
use std::io;

fn radial_table(mut fields: std::str::SplitAsciiWhitespace<'_>) -> Option<f64> {
    let mut sum = 0.0;
    let mut n = 0;
    while fields.clone().next().is_some() {
        if n == 255 { return None; }
        n += 1;
        let mut row = [0.0; 7];
        for x in &mut row {
            *x = f64::from_bits(fields.next()?.parse().ok()?);
            if !x.is_finite() || x.abs() > 16384.0 { return None; }
        }
        let [x,y,z,u,v,w,a] = row;
        if a.abs() > 4096.0 { return None; }
        let (_,_,_,s) = crate::displacement2(x,y,z,u,v,w);
        let (_,_,_,e) = crate::alignment_at(s, a);
        sum = crate::accumulate(sum, e);
    }
    Some(sum)
}

fn alignment(mut fields: std::str::SplitAsciiWhitespace<'_>) -> Option<(f64, f64, f64)> {
    let r = f64::from_bits(fields.next()?.parse().ok()?);
    let a = f64::from_bits(fields.next()?.parse().ok()?);
    if fields.next().is_some() || !(0.0 <= r && r <= 1024.0 && a.abs() <= 4096.0) {
        return None;
    }
    let x = crate::alignment_argument(r);
    let t = crate::near_exp(x);
    Some((x, t, crate::alignment_energy(a, t)))
}

fn switching(mut fields: std::str::SplitAsciiWhitespace<'_>) -> Option<(f64, f64)> {
    let mut row = [0.0; 3];
    for x in &mut row {
        *x = f64::from_bits(fields.next()?.parse().ok()?);
        if !x.is_finite() || x.abs() > 8.0 { return None; }
    }
    let [x, a, b] = row;
    let width = b - a;
    if fields.next().is_some() || width < 0.5 { return None; }
    if width == 0.5 {
        // Recover the sign of the residual with FastTwoSum at the domain boundary.
        let residual = if b.abs() >= a.abs() { (b-width)-a } else { (-a-width)+b };
        if residual < 0.0 { return None; }
    }
    Some(crate::descending(x, a, b))
}

fn rmsd(mut fields: std::str::SplitAsciiWhitespace<'_>) -> Option<(bool, f64)> {
    let radius = f64::from_bits(fields.next()?.parse().ok()?);
    if !((radius*radius).is_normal() && radius > 0.0 && radius <= 8.0) { return None; }
    let mut left = Vec::new();
    let mut right = Vec::new();
    let mut mask = Vec::new();
    while fields.clone().next().is_some() {
        if mask.len() == 8192 { return None; }
        let mut pair = [0.0; 6];
        for x in &mut pair {
            *x = f64::from_bits(fields.next()?.parse().ok()?);
            if !x.is_finite() || x.abs() > 16384.0 { return None; }
        }
        mask.push(left.len());
        left.push([pair[0], pair[1], pair[2]]);
        right.push([pair[3], pair[4], pair[5]]);
    }
    if mask.is_empty() { return None; }
    let cutoff = crate::rmsd::Cutoff::new(radius, &mask);
    Some((cutoff.similar(&left, &right), cutoff.threshold))
}

fn clusters(mut fields: std::str::SplitAsciiWhitespace<'_>) -> Option<Vec<usize>> {
    let radius = f64::from_bits(fields.next()?.parse().ok()?);
    let size: usize = fields.next()?.parse().ok()?;
    let atoms: usize = fields.next()?.parse().ok()?;
    let count: usize = fields.next()?.parse().ok()?;
    if !radius.is_finite() || radius < 0.0 || size == 0 || size > 256 ||
        atoms == 0 || atoms > 8192 || count > 8192 { return None; }
    let mut mask = Vec::new();
    for _ in 0..count {
        let key: usize = fields.next()?.parse().ok()?;
        if key >= atoms { return None; }
        mask.push(key);
    }
    let mut poses = Vec::new();
    for i in 0..size {
        let mut xyz = Vec::new();
        for _ in 0..atoms {
            let mut point = [0.0; 3];
            for x in &mut point {
                *x = f64::from_bits(fields.next()?.parse().ok()?);
                if !x.is_finite() { return None; }
            }
            xyz.push(point);
        }
        poses.push((i, xyz));
    }
    if fields.next().is_some() { return None; }
    let cutoff = crate::rmsd::Cutoff::new(radius, &mask);
    let selected = cutoff.representatives(poses, |p| &p.1);
    Some(selected.into_iter().map(|p| p.0).collect())
}

fn cutoff(mut fields: std::str::SplitAsciiWhitespace<'_>) -> Option<bool> {
    let limit = f64::from_bits(fields.next()?.parse().ok()?);
    if !limit.is_finite() || limit < 0.0 { return None; }
    let mut terms = Vec::new();
    for raw in fields {
        let x = f64::from_bits(raw.parse().ok()?);
        if !x.is_finite() || x < 0.0 || x > 4294967296.0 || terms.len() == 8192 { return None; }
        terms.push(x);
    }
    let mut sum = 0.0;
    for d2 in terms {
        sum = crate::accumulate(sum, d2);
        if !crate::below(sum, limit) { return Some(false); }
    }
    Some(crate::below(sum, limit))
}

fn projection_domain(r: f64, delta: &[f64; 3]) -> bool {
    let min_radius = f64::from_bits((1023 - 537) << 52);
    delta.iter().all(|x| x.is_finite()) &&
        (r == 0.0 || (r >= min_radius && delta.iter().all(|x| x.abs() <= 2.0*r)))
}

pub fn run() -> u8 {
    let mut line = String::new();
    loop {
        line.clear();
        match io::stdin().read_line(&mut line) {
            Ok(0) => return 0,
            Err(_) => return 1,
            Ok(_) => {}
        }
        let mut row = [0.0; 9];
        let mut fields = line.split_ascii_whitespace();
        let operation = fields.clone().next();
        let shell = operation == Some("shell");
        if shell || operation == Some("ray") || operation == Some("bins") || operation == Some("direction") {
            fields.next();
            let mut coords = [0.0; 6];
            for v in &mut coords {
                let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                *v = f64::from_bits(bits);
                if !v.is_finite() { return 2; }
            }
            if fields.next().is_some() { return 2; }
            let [x,y,z,u,v,w] = coords;
            if operation == Some("ray") {
                if coords.iter().any(|x| x.abs() > 16384.0) { return 2; }
                let (d, r, axis) = crate::direction_ray(x, y, z, u, v, w);
                println!("{} {} {} {} {} {} {} {} {}", d.0.to_bits(), d.1.to_bits(), d.2.to_bits(),
                         d.3.to_bits(), r.to_bits(), axis.0.to_bits(), axis.1.to_bits(),
                         axis.2.to_bits(), axis.3.to_bits());
                continue;
            }
            if operation == Some("direction") {
                if coords.iter().any(|x| x.abs() > 2.0) { return 2; }
                let (c, weight, partial) = crate::explicit_direction(x, y, z, u, v, w);
                println!("{} {} {}", c.to_bits(), weight.to_bits(), partial.to_bits());
                continue;
            }
            if shell {
                if coords.iter().any(|x| x.abs() > 16384.0) { return 2; }
                println!("{}", crate::cutoff::shell([x,y,z], [u,v,w]));
                continue;
            }
            let bins = crate::cutoff::coefficients([x,y,z], [u,v,w]);
            let mut line = (crate::cutoff::negative(&bins) as u8).to_string();
            for bin in &bins {
                line.push(' ');
                line.push_str(&bin.to_string());
            }
            println!("{}", line);
            continue;
        }
        if operation == Some("gradient_update") {
            fields.next();
            let has_radial = match fields.next() {
                Some("0") => false, Some("1") => true, _ => return 2,
            };
            let mut data = [0.0; 4];
            for (x, limit) in data.iter_mut().zip([1073741824., 8193., 3., 16777216.]) {
                let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                *x = f64::from_bits(bits);
                if !x.is_finite() || x.abs() > limit { return 2; }
            }
            if fields.next().is_some() { return 2; }
            let (base, term, total) = crate::gradient_update(data[0], data[1], data[2], data[3], has_radial);
            println!("{} {} {}", base.to_bits(), term.to_bits(), total.to_bits());
            continue;
        }
        if operation == Some("charge_product") {
            fields.next();
            let charged = match fields.next() {
                Some("0") => false, Some("1") => true, _ => return 2,
            };
            let mut data = [0.0; 3];
            for (x, limit) in data.iter_mut().zip([4., 4., 1.]) {
                let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                *x = f64::from_bits(bits);
                if !x.is_finite() || x.abs() > limit { return 2; }
            }
            if fields.next().is_some() { return 2; }
            let (p, q) = crate::charge_product(data[0], data[1], data[2], charged);
            println!("{} {}", p.to_bits(), q.to_bits());
            continue;
        }
        if operation == Some("projection") {
            fields.next();
            let mut data = [0.0; 5];
            for x in &mut data {
                let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                *x = f64::from_bits(bits);
                if !x.is_finite() { return 2; }
            }
            let [r, g, x, y, z] = data;
            if fields.next().is_some() || r < 0.0 || r > 8.0 || g.abs() > 4096.0 { return 2; }
            if !projection_domain(r, &[x, y, z]) { return 2; }
            let (k, gx, gy, gz) = crate::radial_projection(r, g, x, y, z);
            println!("{} {} {} {}", k.to_bits(), gx.to_bits(), gy.to_bits(), gz.to_bits());
            continue;
        }
        if operation == Some("electrostatic") {
            fields.next();
            let mut data = [0.0; 5];
            for (x, bound) in data.iter_mut().zip([8., 1., 16., 256., 1024.]) {
                let Some(bits) = fields.next().and_then(|v| v.parse().ok()) else { return 2; };
                *x = f64::from_bits(bits);
                if !x.is_finite() || x.abs() > bound { return 2; }
            }
            let [r, w, q, e, s] = data;
            if fields.next().is_some() || r < 0.0 { return 2; }
            let (v, g, c, a, z, term, energy, radial) = crate::add_electrostatic(r, w, q, e, s);
            println!("{} {} {} {} {} {} {} {}", v.to_bits(), g.to_bits(), c.to_bits(), a.to_bits(),
                     z.to_bits(), term.to_bits(), energy.to_bits(), radial.to_bits());
            continue;
        }
        if operation == Some("table") {
            fields.next();
            let Some(value) = radial_table(fields) else { return 2; };
            println!("{}", value.to_bits());
            continue;
        }
        if matches!(operation, Some("hydrophobic" | "hbond")) {
            fields.next();
            let hydro = operation == Some("hydrophobic");
            let aromatic = hydro && match fields.next() {
                Some("0") => false,
                Some("1") => true,
                _ => return 2,
            };
            let limits = if hydro { [6., 1., 1., 64., 256.] } else { [6., 1., 1., 128., 512.] };
            let mut data = [0.0; 5];
            for (v, bound) in data.iter_mut().zip(limits) {
                let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                *v = f64::from_bits(bits);
                if !v.is_finite() || v.abs() > bound { return 2; }
            }
            if fields.next().is_some() { return 2; }
            let [d, weight, other, e, s] = data;
            let (v, g, partial, term, energy, radial) = if hydro {
                crate::add_hydrophobic(d, weight, other, aromatic, e, s)
            } else {
                crate::add_hbond(d, weight, other, e, s)
            };
            println!("{} {} {} {} {} {}", v.to_bits(), g.to_bits(), partial.to_bits(),
                     term.to_bits(), energy.to_bits(), radial.to_bits());
            continue;
        }
        if matches!(operation, Some("contacts" | "interaction" | "search_pair" | "search_gradient" | "internal_gradient")) {
            fields.next();
            let mut flags = [false; 3];
            for flag in &mut flags {
                *flag = match fields.next() {
                    Some("0") => false, Some("1") => true, _ => return 2,
                };
            }
            let internal = operation == Some("internal_gradient");
            let mut data = [0.0; 8];
            for (i, x) in data.iter_mut().enumerate() {
                if internal && (i == 5 || i == 7) {
                    // The internal kernel fixes aromatic weight and direction.
                    *x = if i == 5 { 0.0 } else { 1.0 };
                    continue;
                }
                let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                *x = f64::from_bits(bits);
                let limit = if i == 0 { 6.0 } else { 1.0 };
                if !x.is_finite() || x.abs() > limit { return 2; }
            }
            let [d, a, b, w, h, t, k, direction] = data;
            let [hydro, aromatic, bond] = flags;
            let mut products = None;
            let mut capped = None;
            let mut axes = None;
            let gradient = operation == Some("search_gradient");
            let mut scaled = None;
            let (((g, r), c, z), correction) = if internal {
                let mut extra = [0.0; 5];
                for x in &mut extra {
                    let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                    *x = f64::from_bits(bits);
                    if !x.is_finite() { return 2; }
                }
                let [intra, radius, dx, dy, dz] = extra;
                if fields.next().is_some() || intra.abs() > 1.0 || radius < 0.0 || radius > 8.0 ||
                   !projection_domain(radius, &[dx, dy, dz]) { return 2; }
                let (contacts, inputs, out, vector) = crate::internal_gradient(
                    d, a, b, w, h, k, hydro, aromatic, bond, intra, radius, dx, dy, dz);
                scaled = Some(inputs);
                capped = Some(out);
                axes = Some(vector);
                (contacts, None)
            } else if operation == Some("search_pair") || gradient {
                let charged = match fields.next() {
                    Some("0") => false, Some("1") => true, _ => return 2,
                };
                let mut extra = [0.0; 5];
                for (x, limit) in extra.iter_mut().zip([8., 1., 4., 4., 1.]) {
                    let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                    *x = f64::from_bits(bits);
                    if !x.is_finite() || x.abs() > limit { return 2; }
                }
                let [radius, f, x, y, scale] = extra;
                let mut delta = [0.; 3];
                if gradient {
                    for v in &mut delta {
                        let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                        *v = f64::from_bits(bits);
                    }
                    if !projection_domain(radius, &delta) { return 2; }
                }
                if radius < 0.0 || fields.next().is_some() { return 2; }
                let (p, (contacts, charge), out) = if gradient {
                    let (search, vector) = crate::search_gradient(
                        d, a, b, w, h, t, k, direction, hydro, aromatic, bond, radius, f, x, y, scale,
                        charged, delta[0], delta[1], delta[2]);
                    axes = Some(vector);
                    search
                } else {
                    crate::search_pair(
                        d, a, b, w, h, t, k, direction, hydro, aromatic, bond, radius, f, x, y, scale, charged)
                };
                products = Some(p);
                capped = Some(out);
                (contacts, Some(charge))
            } else if operation == Some("interaction") {
                let mut extra = [0.0; 3];
                for (x, limit) in extra.iter_mut().zip([8., 1., 16.]) {
                    let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                    *x = f64::from_bits(bits);
                    if !x.is_finite() || x.abs() > limit { return 2; }
                }
                let [radius, f, q] = extra;
                if radius < 0.0 || fields.next().is_some() { return 2; }
                let (contacts, charge) = crate::pair_interaction(
                    d, a, b, w, h, t, k, direction, hydro, aromatic, bond, radius, f, q);
                (contacts, Some(charge))
            } else {
                if fields.next().is_some() { return 2; }
                (crate::pair_contacts(d, a, b, w, h, t, k, direction, hydro, aromatic, bond), None)
            };
            let results = [g.0, g.1, g.2, g.3, g.4, g.5, g.6, g.7, r.0, r.1, r.2,
                           c.0, c.1, c.2, c.3, c.4, c.5, z.0, z.1, z.2, z.3, z.4, z.5];
            if let Some((p, q)) = products {
                print!("{} {} ", p.to_bits(), q.to_bits());
            }
            print!("{}", results[0].to_bits());
            for x in &results[1..] { print!(" {}", x.to_bits()); }
            if let Some(t) = correction {
                for x in [t.0, t.1, t.2, t.3, t.4, t.5, t.6, t.7] { print!(" {}", x.to_bits()); }
            }
            if let Some((e, s)) = scaled {
                print!(" {} {}", e.to_bits(), s.to_bits());
            }
            if let Some((e, s, u)) = capped {
                print!(" {} {} {}", e.to_bits(), s.to_bits(), u.to_bits());
            }
            if let Some((factor, x, y, z)) = axes {
                print!(" {} {} {} {}", factor.to_bits(), x.to_bits(), y.to_bits(), z.to_bits());
            }
            println!();
            continue;
        }
        if operation == Some("repulsion") || operation == Some("pair") {
            fields.next();
            let mut data = [0.0; 4];
            for v in &mut data {
                let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                *v = f64::from_bits(bits);
                if !v.is_finite() { return 2; }
            }
            if operation == Some("pair") {
                let [d,a,b,w] = data;
                if fields.next().is_some() || d.abs() > 6.0 || a.abs() > 1.0 ||
                    b.abs() > 1.0 || w.abs() > 1.0 { return 2; }
                let (g, base) = crate::pair_base(d, a, b, w);
                println!("{} {} {} {} {} {} {} {} {} {} {}",
                         g.0.to_bits(), g.1.to_bits(), g.2.to_bits(), g.3.to_bits(),
                         g.4.to_bits(), g.5.to_bits(), g.6.to_bits(), g.7.to_bits(),
                         base.0.to_bits(), base.1.to_bits(), base.2.to_bits());
                continue;
            }
            let [d,w,e,s] = data;
            if fields.next().is_some() || d.abs() > 6.0 || w.abs() > 1.0 ||
                e.abs() > 4.0 || s.abs() > 128.0 { return 2; }
            let (rep, energy, radial) = crate::add_repulsion(d, w, e, s);
            println!("{} {} {}", rep.to_bits(), energy.to_bits(), radial.to_bits());
            continue;
        }
        if fields.clone().next() == Some("band") {
            fields.next();
            let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
            let s = f64::from_bits(bits);
            if fields.next().is_some() || !s.is_finite() || s < 0.0 { return 2; }
            let (inner, outer) = crate::contact_edges(s);
            println!("{} {}", inner as u8, outer as u8);
            continue;
        }
        if fields.clone().next() == Some("surface") {
            fields.next();
            let mut data = [0.0; 8];
            for v in &mut data {
                let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                *v = f64::from_bits(bits);
                if !v.is_finite() || v.abs() > 16384.0 { return 2; }
            }
            let [x,y,z,u,v,w,a,b] = data;
            if fields.next().is_some() || a < 1.0625 || b < 1.0625 || a > 2.5 || b > 2.5 { return 2; }
            let (_,_,_,s) = crate::displacement2(x,y,z,u,v,w);
            if crate::cutoff::inside([x,y,z], [u,v,w], s) {
                let (r, _, gap) = crate::contact_surface(s, a, b);
                println!("{} {}", r.to_bits(), gap.to_bits());
            } else {
                println!("outside");
            }
            continue;
        }
        if fields.clone().next() == Some("norm") {
            fields.next();
            let mut coords = [0.0; 6];
            for x in &mut coords {
                let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
                *x = f64::from_bits(bits);
                if !x.is_finite() || x.abs() > 16384.0 { return 2; }
            }
            if fields.next().is_some() { return 2; }
            let [a,b,c,u,v,w] = coords;
            let (_,_,_,s) = crate::displacement2(a,b,c,u,v,w);
            println!("{} {}", s.to_bits(), crate::radius(s).to_bits());
            continue;
        }
        if fields.clone().next() == Some("radius") {
            fields.next();
            let Some(bits) = fields.next().and_then(|s| s.parse().ok()) else { return 2; };
            let x = f64::from_bits(bits);
            if fields.next().is_some() || !(0.0 <= x && x <= 1046529.0) { return 2; }
            println!("{}", crate::radius(x).to_bits());
            continue;
        }
        if fields.clone().next() == Some("align") {
            fields.next();
            let Some((x, t, e)) = alignment(fields) else { return 2; };
            println!("{} {} {}", x.to_bits(), t.to_bits(), e.to_bits());
            continue;
        }
        if fields.clone().next() == Some("explicit_angle") {
            fields.next();
            let Some(bits) = fields.next().and_then(|s| s.parse::<u64>().ok()) else { return 2; };
            let c = f64::from_bits(bits);
            if fields.next().is_some() || !c.is_finite() || c.abs() > 2.0 { return 2; }
            let (weight, partial) = crate::explicit_angle(c);
            println!("{} {}", weight.to_bits(), partial.to_bits());
            continue;
        }
        if fields.clone().next() == Some("switch") {
            fields.next();
            let Some((value, slope)) = switching(fields) else { return 2; };
            println!("{} {}", value.to_bits(), slope.to_bits());
            continue;
        }
        if fields.clone().next() == Some("clusters") {
            fields.next();
            let Some(keys) = clusters(fields) else { return 2; };
            for (i, key) in keys.iter().enumerate() {
                if i != 0 { print!(" "); }
                print!("{}", key);
            }
            println!();
            continue;
        }
        if fields.clone().next() == Some("rmsd") {
            fields.next();
            let Some((answer, limit)) = rmsd(fields) else { return 2; };
            println!("{} {}", answer as u8, limit.to_bits());
            continue;
        }
        if fields.clone().next() == Some("cut") {
            fields.next();
            let Some(answer) = cutoff(fields) else { return 2; };
            println!("{}", answer as u8);
            continue;
        }
        if fields.clone().next() == Some("sum") {
            let mut sum = 0.0;
            for (i, raw) in fields.skip(1).enumerate() {
                let Ok(bits) = raw.parse::<u64>() else { return 2 };
                let u = f64::from_bits(bits);
                if i >= 8191 || !u.is_finite() || u.abs() > 128.0 { return 2; }
                sum = crate::accumulate(sum, crate::curl(u, 0.0, 0.0).0);
            }
            println!("{}", sum.to_bits());
            continue;
        }
        let explicit = operation == Some("explicit_gradient");
        if explicit { fields.next(); }
        for item in &mut row {
            let Some(bits) = fields.next().and_then(|s| s.parse::<u64>().ok()) else { return 2 };
            *item = f64::from_bits(bits);
            if !item.is_finite() { return 2; }
        }
        if fields.next().is_some() { return 2; }
        if explicit {
            if row.iter().any(|v| v.abs() > 16384.0) { return 2; }
            let [dx, dy, dz, hx, hy, hz, ax, ay, az] = row;
            let result = crate::geometry::explicit([dx, dy, dz], [hx, hy, hz], [ax, ay, az]);
            let [d, h, a] = result.gradient;
            println!("{} {} {} {} {} {} {} {} {} {}", result.value.to_bits(),
                     d[0].to_bits(), d[1].to_bits(), d[2].to_bits(),
                     h[0].to_bits(), h[1].to_bits(), h[2].to_bits(),
                     a[0].to_bits(), a[1].to_bits(), a[2].to_bits());
            continue;
        }
        let [a,b,c,u,v,w,e,r,t] = row;
        let (x,y,z,d2) = crate::displacement2(a,b,c,u,v,w);
        let (s,h) = crate::shifted_tick(a,u);
        let (f,g,k) = crate::curl(e,r,t);
        let update = crate::bfgs_entry(a/4.0,b/4.0,c/4.0,u/1024.0,v/1024.0,w/4.0,t/4.0);
        let descent = crate::armijo(r,t,e);
        let (accepted, improved) = crate::mc_step(r,r.min(a),t,b < 0.0);
        let gap = a*(3.0/8192.0);
        let (p,q,m,n,left,right,total,slope) = crate::gaussian_pair(gap,b/16384.0,c/16384.0);
        println!("{} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {}", x.to_bits(), y.to_bits(), z.to_bits(),
                 d2.to_bits(), s.to_bits(), h.to_bits(), f.to_bits(), g.to_bits(), k.to_bits(),
                 update.to_bits(), descent as u8, accepted as u8, improved as u8,
                 p.to_bits(), q.to_bits(), m.to_bits(), n.to_bits(),
                 left.to_bits(), right.to_bits(), total.to_bits(), slope.to_bits());
    }
}
