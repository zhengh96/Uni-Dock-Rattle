//! Internal, numeric-only wire format. All molecular and spatial identifiers
//! are checked before a scoring routine receives slices.
use crate::geometry::{length, scale, Point};
use crate::objective::{Anchor, Ring};
use crate::score::{Ligand, Pocket, Receptor};
use crate::topology::{Atom, Environment, Torsion, internal_pairs, neighbors, sites};
use crate::torsion::Penalty;

type Checked<T> = Result<T, &'static str>;

pub(crate) struct Reader<'a> {
    pub(crate) fields: std::str::SplitAsciiWhitespace<'a>,
}

pub struct Prepared {
    pub ligand: Ligand,
    pub neighbors: Vec<Vec<usize>>,
    pub xyz: Vec<Point>,
    pub selected: Vec<Vec<Point>>,
    pub rotations: Vec<Torsion>,
    pub ff_only: Vec<Torsion>,
    pub anchors: Vec<Anchor>,
    pub rings: Vec<Ring>,
}

pub struct Batch {
    pub receptor: Receptor,
    pub inputs: Vec<Prepared>,
    pub angular: bool,
}

struct Graph {
    atoms: Vec<Atom>,
    xyz: Vec<Point>,
    nb: Vec<Vec<usize>>,
    rotations: Vec<Torsion>,
    exclusions: Vec<(usize, usize)>,
    penalties: Vec<Penalty>,
}

impl Reader<'_> {
    pub(crate) fn word(&mut self) -> Checked<&str> {
        self.fields.next().ok_or("truncated input")
    }

    pub(crate) fn uint(&mut self) -> Checked<usize> {
        self.word()?.parse().map_err(|_| "invalid count or index")
    }

    pub(crate) fn id(&mut self, n: usize) -> Checked<usize> {
        let i = self.uint()?;
        if i >= n { return Err("atom index outside molecule"); }
        Ok(i)
    }

    pub(crate) fn flag(&mut self) -> Checked<bool> {
        match self.word()? {
            "1" => Ok(true),
            "0" => Ok(false),
            _ => Err("invalid flag"),
        }
    }

    pub(crate) fn real(&mut self) -> Checked<f64> {
        let v: f64 = self.word()?.parse().map_err(|_| "invalid scalar")?;
        if !v.is_finite() { return Err("nonfinite scalar"); }
        Ok(v)
    }

    pub(crate) fn point(&mut self) -> Checked<Point> {
        Ok([self.real()?, self.real()?, self.real()?])
    }

    pub(crate) fn quad(&mut self, n: usize) -> Checked<[usize; 4]> {
        let q = [self.id(n)?, self.id(n)?, self.id(n)?, self.id(n)?];
        for i in 0..4 {
            if q[..i].contains(&q[i]) { return Err("repeated dihedral atom"); }
        }
        Ok(q)
    }

    fn graph(&mut self) -> Checked<Graph> {
        let n = self.uint()?;
        let bonds_n = self.uint()?;
        let nt = self.uint()?;
        let ne = self.uint()?;
        let np = self.uint()?;
        if n == 0 { return Err("empty molecule"); }
        let mut xyz = Vec::new();
        let mut atoms = Vec::new();
        for _ in 0..n {
            xyz.push(self.point()?);
            atoms.push(Atom {
                element: self.word()?.parse().map_err(|_| "invalid element")?,
                partial: self.real()?,
                kind: self.uint()?,
                formal: self.word()?.parse().map_err(|_| "invalid formal charge")?,
                aromatic: self.flag()?,
            });
        }
        let mut bonds = Vec::new();
        for _ in 0..bonds_n { bonds.push((self.id(n)?, self.id(n)?)); }
        let nb = neighbors(n, &bonds)?;
        let mut rotations = Vec::new();
        for _ in 0..nt {
            let indices = self.quad(n)?;
            let start = self.real()?;
            let mut mobile = Vec::new();
            for _ in 0..self.uint()? { mobile.push(self.id(n)?); }
            let mut ranges = Vec::new();
            for _ in 0..self.uint()? {
                let lo = self.real()?;
                let hi = self.real()?;
                if lo > hi { return Err("inverted interval"); }
                ranges.push((lo, hi));
            }
            rotations.push(Torsion { atoms: indices, start, mobile, ranges });
        }
        let mut exclusions = Vec::new();
        for _ in 0..ne { exclusions.push((self.id(n)?, self.id(n)?)); }
        let mut penalties = Vec::new();
        for _ in 0..np {
            let quadrangle = self.quad(n)?;
            let kind = self.id(3)? as u8;
            let tolerance = self.real()?;
            let share = self.real()?;
            let limit = std::f64::consts::PI / if kind == 0 { 2.0 } else { 3.0 };
            if tolerance < 0.0 || (kind != 2 && tolerance >= limit) || share < 0.0 {
                return Err("invalid torsion parameters");
            }
            penalties.push(Penalty { atoms: quadrangle, kind, tolerance, share });
        }
        Ok(Graph { atoms, xyz, nb, rotations, exclusions, penalties })
    }
}

pub fn parse(data: &str) -> Checked<Batch> {
    let mut reader = Reader { fields: data.split_ascii_whitespace() };
    if reader.word()? != "RD3" { return Err("unrecognized input format"); }
    let pocket = Pocket { low: reader.point()?, high: reader.point()? };
    if (0..3).any(|i| pocket.high[i] <= pocket.low[i]) { return Err("invalid pocket"); }
    let angular = reader.flag()?;
    let graph = reader.graph()?;
    let mut included = Vec::new();
    let mut heavy = Vec::new();
    for (i, a) in graph.atoms.iter().enumerate() {
        let keep = a.kind != 0 && pocket.contains_receptor(graph.xyz[i]);
        included.push(keep);
        if keep { heavy.push(i); }
    }
    let receptor = Receptor {
        grid: crate::grid::Grid::build(pocket, &graph.xyz, &heavy),
        sites: sites(&graph.atoms, &graph.xyz, &graph.nb, Environment::Receptor(&included))?,
        xyz: graph.xyz, heavy, pocket,
    };
    let mut inputs = Vec::new();
    for _ in 0..reader.uint()? {
        let g = reader.graph()?;
        let atoms = sites(&g.atoms, &g.xyz, &g.nb, Environment::Ligand)?;
        let pairs = internal_pairs(&atoms, &g.rotations, &g.nb, &g.exclusions)?;
        let torsion_count = g.rotations.len();
        let mut rotations = Vec::new();
        let mut ff_only = Vec::new();
        for t in g.rotations {
            if t.in_search(&atoms) { rotations.push(t); } else { ff_only.push(t); }
        }
        let ligand = Ligand { sites: atoms, pairs, penalties: g.penalties, torsion_count };
        let na = reader.uint()?;
        let nr = reader.uint()?;
        let mut anchors = Vec::new();
        for _ in 0..na {
            anchors.push(Anchor {
                atom: reader.id(g.xyz.len())?, target: reader.point()?,
                strength: reader.real()?, width_squared: reader.real()?,
            });
        }
        let mut rings = Vec::new();
        for _ in 0..nr {
            let m = reader.uint()?;
            if m != 5 && m != 6 { return Err("invalid ring size"); }
            let mut indices = Vec::new();
            for _ in 0..m {
                let i = reader.id(g.xyz.len())?;
                if indices.contains(&i) { return Err("repeated ring atom"); }
                indices.push(i);
            }
            let target = reader.point()?;
            let normal = reader.point()?;
            let norm = length(normal);
            if !norm.is_finite() || norm < 1e-6 { return Err("invalid ring normal"); }
            rings.push(Ring {
                indices, target, normal: scale(1.0 / norm, normal), strength: reader.real()?,
            });
        }
        let mut selected = Vec::new();
        for _ in 0..reader.uint()? {
            let mut coords = Vec::new();
            for _ in 0..g.xyz.len() { coords.push(reader.point()?); }
            selected.push(coords);
        }
        inputs.push(Prepared { ligand, neighbors: g.nb, xyz: g.xyz, selected, rotations, ff_only, anchors, rings });
    }
    if inputs.is_empty() || reader.fields.next().is_some() { return Err("empty or trailing data"); }
    Ok(Batch { receptor, inputs, angular })
}
