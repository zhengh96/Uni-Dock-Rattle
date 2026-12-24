//! Internal numeric interface to the command line and Python adapters.
use crate::geometry::Point;
use crate::forcefield::{self, Field, Relaxed};
use crate::minimize::Stop;
use crate::input::{parse, Batch, Prepared, Reader};
use crate::objective::{Bias, RingWeights, Search};
use crate::pose::Pose;
use crate::score::{ranking, rescore, summary, Pocket, PoseEnergy, Totals};
use crate::search::{Local, Schedule};
use crate::vina::{Weights, RESCORE, SEARCH, STANDARD};
use std::io::{self, Write};

type Checked<T> = Result<T, &'static str>;

struct Options {
    schedule: Schedule,
    external: bool,
    workers: usize,
    ligand_ids: Vec<usize>,
    inner: Option<Pocket>,
    bias: Bias,
    bias_k: f64,
    ring: RingWeights,
    search: Weights,
    pose: Weights,
    affinity: Weights,
    cluster: Vec<Vec<usize>>,
    decomp: bool,
}

fn weights(r: &mut Reader, mut base: Weights) -> Checked<Weights> {
    for _ in 0..r.uint()? {
        let v = r.real()?;
        match r.word()? {
            "gauss1" => base.gauss1 = v,
            "gauss2" => base.gauss2 = v,
            "repulsion" => base.repulsion = v,
            "hydrophobic" => base.hydrophobic = v,
            "hbond" => base.hbond = v,
            "intra" => base.intra = v,
            "elec" => base.elec = v,
            "elec_charged_scale" => base.elec_charged_scale = v,
            "arom_contact" => base.arom_contact = v,
            "polar_env" => base.polar_env = v,
            "torsion_strain" => base.torsion_strain = v,
            _ => return Err("unknown weight"),
        }
    }
    Ok(base)
}

fn options(line: &str, batch: &Batch) -> Checked<Options> {
    let mut r = Reader { fields: line.split_ascii_whitespace() };
    let external = match r.word()? {
        "SELECTED3" => true,
        "DOCK3" => false,
        _ => return Err("unknown request"),
    };
    let workers = r.uint()?;
    let schedule = Schedule {
        seed: r.word()?.parse().map_err(|_| "invalid seed")?,
        chains: r.uint()?, steps: r.uint()?, local_steps: r.uint()?, refine: r.uint()?,
        randomize: r.flag()?, fixed: r.flag()?, rmsd: r.real()?, energy_range: r.real()?,
        pool: r.uint()?, write: r.uint()?,
    };
    if workers == 0 || workers > schedule.chains || schedule.write == 0 ||
        schedule.energy_range < 0.0 || schedule.rmsd < 0.0 {
        return Err("invalid search schedule");
    }
    let decomp = r.flag()?;
    let size = r.real()?;
    let inner = if size > 0.0 {
        let mut region = batch.receptor.pocket;
        for j in 0..3 {
            let center = 0.5 * (region.low[j] + region.high[j]);
            region.low[j] = region.low[j].max(center - 0.5 * size);
            region.high[j] = region.high[j].min(center + 0.5 * size);
        }
        Some(region)
    } else { None };
    let bias_k = r.real()?;
    let bias = match r.word()? {
        "no" => Bias::Off,
        "pos" => Bias::Gaussian(bias_k),
        "align" => Bias::Alignment(bias_k),
        _ => return Err("unknown bias"),
    };
    let ring = RingWeights { k: r.real()?, slope: r.real()?, midpoint: r.real()? };
    let search = weights(&mut r, SEARCH)?;
    let pose = weights(&mut r, RESCORE)?;
    let affinity = weights(&mut r, STANDARD)?;
    let mut cluster = Vec::new();
    let mut ligand_ids = Vec::new();
    for f in &batch.inputs {
        if let Bias::Gaussian(_) = bias {
            if f.anchors.iter().any(|a| a.width_squared <= 0.0) { return Err("invalid Gaussian width"); }
        }
        let id = r.uint()?;
        if ligand_ids.last().is_some_and(|&prev| prev >= id) { return Err("unordered ligand ids"); }
        ligand_ids.push(id);
        let mut ids = Vec::new();
        for _ in 0..r.uint()? { ids.push(r.id(f.xyz.len())?); }
        if ids.is_empty() {
            for (i,a) in f.ligand.sites.iter().enumerate() {
                if a.kind != 0 { ids.push(i); }
            }
        }
        cluster.push(ids);
    }
    if r.fields.next().is_some() { return Err("trailing settings"); }
    Ok(Options { schedule, external, workers, ligand_ids, inner, bias, bias_k, ring, search, pose, affinity, cluster, decomp })
}

struct Ranked {
    xyz: Vec<Point>,
    pose: PoseEnergy,
    ring: f64,
    bias: f64,
}

fn select(obj: &Search, item: &Prepared, opts: &Options, id: usize) -> Checked<Vec<Ranked>> {
    let cfg = &opts.schedule;
    let rot = &item.rotations;
    let mut pool = Vec::new();
    if !opts.external && !item.selected.is_empty() { return Err("unexpected external poses"); }
    if opts.external {
        if cfg.steps != 0 || cfg.refine != 0 || cfg.randomize { return Err("external poses require score"); }
        if item.selected.len() > cfg.write { return Err("too many external poses"); }
        if item.selected.is_empty() { return Ok(Vec::new()); }
        pool.clone_from(&item.selected);
    } else if !cfg.randomize && cfg.steps == 0 && cfg.refine == 0 {
        pool.push(item.xyz.clone());
    } else {
        let base = Pose::initial(&item.xyz, rot);
        let mut local = Local::new(&base, cfg.fixed);
        let ligand_id = opts.ligand_ids[id];
        let states = obj.chains(&base, rot, cfg, ligand_id, opts.workers, &mut local)
            .ok_or("worker failed, nonfinite energy or singular rotation in search")?;
        let selected = obj.shortlist(states, cfg, rot, &opts.cluster[id], &mut local)
            .ok_or("invalid optimization or empty cluster list")?;
        for state in selected { pool.push(state.pose.xyz); }
    }
    let mut output = Vec::new();
    let mut g = vec![[0.0; 3]; item.xyz.len()];
    for mut xyz in pool {
        if obj.angular && (cfg.steps > 0 || cfg.refine > 0) && !cfg.fixed && matches!(opts.bias, Bias::Off) {
            crate::hydrogen::place(item, obj.rec, &mut xyz);
        }
        let mut ring = 0.0;
        for row in obj.rings { ring += row.add_gradient(&xyz, &mut g, opts.ring, opts.bias_k); }
        let mut bias = opts.bias.accumulate(obj.anchors, obj.lig, &xyz, &mut g);
        if let Bias::Alignment(_) = opts.bias { bias += ring; }
        let pose = ranking(obj.rec, obj.lig, &xyz, opts.pose, obj.angular);
        if !(bias + pose.score()).is_finite() || !ring.is_finite() { return Err("invalid ranking score"); }
        output.push(Ranked { xyz, pose, ring, bias });
    }
    let output = rank_poses(output, opts.external, cfg.write, cfg.rmsd, &opts.cluster[id]);
    if output.is_empty() { return Err("empty result"); }
    Ok(output)
}

fn rank_poses(mut output: Vec<Ranked>, external: bool, limit: usize, radius: f64, mask: &[usize]) -> Vec<Ranked> {
    if !external {
        output.sort_by(|a,b| (a.pose.score() + a.bias).total_cmp(&(b.pose.score() + b.bias)));
        // Refinement and hydrogen placement can bring two representatives
        // inside the radius. Prefer the higher final rank before truncation.
        if output.len() > 1 && limit > 1 && radius > 0.0 {
            let cutoff = crate::rmsd::Cutoff::new(radius, mask);
            output = cutoff.representatives(output, |pose| &pose.xyz);
        }
    }
    output.truncate(limit);
    output
}

fn row(out: &mut impl Write, values: &[f64]) -> io::Result<()> {
    for v in values { write!(out, " {}", v)?; }
    writeln!(out)
}

fn record(out: &mut impl Write, selected: &Ranked, details: Option<&Totals>, label: &Totals,
          reference: f64, item: &Prepared, ff: Option<&Relaxed>,
          optimized: Option<f64>, cartesian: bool) -> io::Result<()> {
    let pose = selected.pose;
    let affinity = label.affinity(reference, item.ligand.torsion_count);
    row(out, &[pose.score(), affinity, label.score(), label.intra, label.inter, label.penalty,
               affinity - (label.score() - reference), pose.intra, pose.inter, pose.penalty,
               label.polar, label.aromatic, label.torsion, label.electrostatic[0], label.electrostatic[1],
               label.burial, label.saturation, label.class_count as f64, label.heavy.len() as f64,
               selected.ring, selected.bias])?;
    let xyz = if let Some(f) = ff { &f.xyz } else { &selected.xyz };
    for p in xyz { row(out, p)?; }
    for a in &label.heavy { row(out, a)?; }
    if let Some(detail) = details {
        for a in &detail.atoms { row(out, a)?; }
        for (i, a) in detail.receptor_atoms.iter().enumerate() {
            if a.iter().any(|&v| v != 0.0) {
                write!(out, "{}", i)?;
                row(out, a)?;
            }
        }
        writeln!(out, "end")?;
    }
    if let Some(f) = ff {
        let e = &f.energy;
        let legacy = e.intra + e.offset;
        write!(out, "ff")?;
        row(out, &[e.inter + legacy, e.inter, legacy, e.offset, e.intra + e.inter])?;
        if let Some(value) = optimized { writeln!(out, "opt {}", value)?; }
        if cartesian {
            if let Some(m) = &f.result {
                let status = match m.stop {
                    Stop::Gradient => "gradient converged",
                    Stop::Iterations => "step limit",
                    Stop::LineSearch => if f.bond_limit { "bond length limit" } else { "line search stalled" },
                };
                writeln!(out, "cart {} {} {}", m.steps, m.norm, status)?;
            }
        }
        writeln!(out, "terms")?;
        if details.is_some() {
            for a in &f.atoms { row(out, a)?; }
        }
    } else {
        writeln!(out, "none")?;
    }
    Ok(())
}

pub fn run(data: &str, out: &mut impl Write) -> Checked<()> {
    let (line, rest) = data.split_once('\n').ok_or("missing molecular stream")?;
    let (body, parameters) = match rest.split_once("\nFF1 ") {
        Some((m, ff)) => (m, Some(ff)),
        None => (rest, None),
    };
    let batch = parse(body)?;
    let fields = match parameters {
        Some(text) => Some(forcefield::parse(text, &batch.inputs)?),
        None => None,
    };
    let opts = options(line, &batch)?;
    for (i, f) in batch.inputs.iter().enumerate() {
        let obj = Search {
            rec: &batch.receptor, lig: &f.ligand, weights: opts.search, angular: batch.angular,
            inner: opts.inner, bias: opts.bias, anchors: &f.anchors, rings: &f.rings, ring_weights: opts.ring,
        };
        let selected = select(&obj, f, &opts, i)?;
        writeln!(out, "poses {} {}", i, selected.len()).map_err(|_| "output failed")?;
        let mut reference = 0.0;
        let mut opt_reference = 0.0;
        for (rank, result) in selected.iter().enumerate() {
            let details = if opts.decomp {
                Some(rescore(obj.rec, obj.lig, &result.xyz, opts.pose, obj.angular))
            } else { None };
            let label = summary(obj.rec, obj.lig, &result.xyz, opts.affinity, obj.angular);
            if rank == 0 { reference = label.intra; }
            let mut optimized = None;
            let mut relaxed = None;
            let mut cartesian = false;
            if let Some(data) = &fields {
                if let Some(ligand) = &data.ligands[i] {
                    cartesian = data.cartesian;
                    let engine = Field { ligand, receptor: &data.receptor, pocket: obj.rec.pocket, cartesian };
                    let ff = engine.relax(f, &result.xyz, data.steps, opts.schedule.fixed)?;
                    if let Some(min) = &ff.result {
                        let after = summary(obj.rec, obj.lig, &ff.xyz, opts.affinity, obj.angular);
                        if rank == 0 { opt_reference = after.intra; }
                        if !cartesian || min.stop == Stop::Gradient || min.steps > 0 {
                            optimized = Some(after.affinity(opt_reference, obj.lig.torsion_count));
                        }
                    }
                    relaxed = Some(ff);
                }
            }
            record(out, result, details.as_ref(), &label, reference, f,
                   relaxed.as_ref(), optimized, cartesian).map_err(|_| "output failed")?;
        }
    }
    out.flush().map_err(|_| "output flush failed")
}

#[test]
fn final_ranking_keeps_ties_in_input_order_and_fills_vacancies() {
    let input = || [(0.25, 1.0, 0.0), (0.0, 2.0, -2.0), (1.0, 0.0, 0.0), (3.0, 3.0, 0.0)]
        .into_iter().map(|(x, pose_score, bias)| Ranked {
            xyz: vec![[x, 0.0, 0.0]], pose: PoseEnergy { intra: pose_score, inter: 0., penalty: 0. }, ring: 0.0, bias,
        }).collect::<Vec<_>>();
    let positions = |limit, radius, mask: &[usize]| {
        rank_poses(input(), false, limit, radius, mask).into_iter()
            .map(|pose| pose.xyz[0][0]).collect::<Vec<_>>()
    };
    // The first two tied poses are exactly at the radius. Reject only
    // the near copy and permit a lower-ranked pose to fill its slot.
    assert_eq!(positions(3, 1.0, &[0]), [0.0, 1.0, 3.0]);
    assert_eq!(positions(3, 0.0, &[0]), [0.0, 1.0, 0.25]);
    assert_eq!(positions(3, 1.0, &[]), [0.0]);
    assert_eq!(positions(1, 1.0, &[0]), [0.0]);
}

#[test]
fn final_ranking_preserves_external_order_and_duplicates() {
    let input = [2.0, -1.0, -1.0].into_iter().map(|pose_score| Ranked {
        xyz: vec![[0.0; 3]], pose: PoseEnergy { intra: pose_score, inter: 0., penalty: 0. }, ring: 0.0, bias: 0.0,
    }).collect();
    let output = rank_poses(input, true, 3, 1.0, &[0]);
    assert_eq!(output.iter().map(|pose| pose.pose.score()).collect::<Vec<_>>(), [2.0, -1.0, -1.0]);
}

#[test]
fn signed_zero_and_cancellation_preserve_the_original_total_order() {
    let pose = |intra, inter, penalty, bias| Ranked {
        xyz: vec![[0.0; 3]], pose: PoseEnergy { intra, inter, penalty }, ring: 0.0, bias,
    };
    let entries = vec![
        pose(0., 0., 0., 0.),
        pose(1e20, -1e20, 1., 0.),
        pose(-0., -0., -0., -0.),
    ];
    let ranked = rank_poses(entries, false, 3, 0., &[0]);
    let scores: Vec<_> = ranked.iter().map(|p| p.pose.score().to_bits()).collect();
    assert_eq!(scores, [(-0.0_f64).to_bits(), 0, 1.0_f64.to_bits()]);
}
