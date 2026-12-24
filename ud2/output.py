"""Check the response and preserve DMS order in structure-data files."""

import math
from rdkit import Chem

from .protocol import pocket_bounds


SCALARS = (
    "vina_pose_score", "vina_affinity_score", "vina_intra_inter", "vina_intra", "vina_inter",
    "vina_box_penalty", "vina_torsion_number_energy", "vina_pose_intra", "vina_pose_inter",
    "vina_pose_penalty", "ud2_polar_env_raw", "ud2_arom_contact_raw", "ud2_torsion_strain_raw",
    "ud2_elec_neutral", "ud2_elec_charged", "ud2_polar_env_burial", "ud2_polar_env_hbond_sat",
    "ud2_n_class", "ud2_n_heavy", "ud2_ring_bias_raw", "ud2_bias_energy",
)
HEAVY = ("type", "class", "apolar", "polar", "hbond")
TERMS = ("inter_energy", "gauss1", "gauss2", "repulsion", "hydrophobic",
         "hbond", "elec", "arom_contact", "polar_env")
RESERVED = {*SCALARS, "vina_binding_free_energy", "residue_labels", "opt_ff_vina_affinity_score",
            "ff_total_energy", "ff_interaction_energy", "ff_intra_ligand_energy",
            "ff_minimize_status", "ff_minimize_steps", "ff_minimize_gradient_norm"}
RESERVED.update(f"{prefix}_{k}" for k in TERMS for prefix in ("atom", "residue"))


def residue_layout(rec, grid):
    # Match pocket_axis on the rounded RD3 endpoints. Recentering the atom
    # first can change membership on either side of an inclusive plane.
    low, high = pocket_bounds(grid)
    bounds = tuple((a - 8.0, b + 8.0) for a, b in zip(low, high, strict=True))
    labels, index = {}, {}
    for i, atom in enumerate(rec.atoms):
        if not atom.kind or not all(lo <= float(x) <= hi
                                    for x, (lo, hi) in zip(atom.xyz, bounds, strict=True)):
            continue
        name, rid, chain = atom.residue
        key = f"{chain or 'A'}:{name}:{rid}"
        index[i] = labels.setdefault(key, len(labels))
    return list(labels), index


def molecule(mol, xyz):
    n = int(mol.metadata.get("sdf_natom", mol.size))
    if n == 0:
        n = mol.size
    if not 1 <= n <= mol.size:
        raise ValueError("invalid sdf_natom")
    m = Chem.RWMol()
    conf = Chem.Conformer(n)
    conf.Set3D(True)
    for i in range(n):
        atom = Chem.Atom(mol.atoms[i].element)
        atom.SetFormalCharge(mol.atoms[i].formal)
        m.AddAtom(atom)
        conf.SetAtomPosition(i, xyz[i])
    orders = (Chem.BondType.UNSPECIFIED, Chem.BondType.SINGLE, Chem.BondType.DOUBLE,
              Chem.BondType.TRIPLE, Chem.BondType.AROMATIC)
    for i, j, order in mol.bonds:
        if max(i, j) >= n:
            continue
        if not 0 <= order < len(orders):
            raise ValueError(f"unsupported SDF bond order {order}")
        m.AddBond(i, j, orders[order])
    m.AddConformer(conf)
    m.UpdatePropertyCache(strict=False)
    # V2000 crossed doubles and wavy singles explicitly leave stereo unknown.
    # Input wedge directions (1/6) describe a different orientation.
    for (i, j), flag in mol.stereo.items():
        if max(i, j) >= n:
            continue
        bond = m.GetBondBetweenAtoms(i, j)
        if bond is None:
            continue
        if flag == 3 and bond.GetBondType() == Chem.BondType.DOUBLE:
            bond.SetStereo(Chem.BondStereo.STEREOANY)
        elif flag == 4 and bond.GetBondType() == Chem.BondType.SINGLE:
            bond.SetBondDir(Chem.BondDir.UNKNOWN)
    # Otherwise SDWriter can emit crossed bonds even for a resolved 3D pose.
    Chem.SetDoubleBondNeighborDirections(m, m.GetConformer())
    name = mol.name
    if "\n" in name or "\r" in name:
        raise ValueError("invalid SDF title")
    m.SetProp("_Name", name)
    for key, value in mol.properties:
        if key not in RESERVED and not key.startswith(("ud2_", "atom_ff_", "decomp_unwritten_")):
            m.SetProp(key, value or "")
    m.SetProp("ud2_molecule_name", name)
    return m


def numbers(parts, width):
    if len(parts) != width:
        raise ValueError("truncated or malformed response row")
    values = tuple(map(float, parts))
    if not all(map(math.isfinite, values)):
        raise ValueError("nonfinite result")
    return values


def array(m, key, values):
    m.SetProp(key, " ".join(f"{v:.4f}" for v in values))


def forcefield(m, stream, cfg, n, *, expected=None):
    line = stream.readline().split()
    if line == ["none"] and (expected is False or (expected is None and not cfg.ff_steps)):
        return
    if expected is False:
        raise ValueError("unexpected force field record")
    if line[:1] != ["ff"]:
        raise ValueError("missing force field record")
    values = numbers(line[1:], 5)
    keys = ("ff_total_energy", "ff_interaction_energy", "ff_intra_ligand_energy",
            "ud2_ff_torsion_offset", "ud2_ff_total_dms_torsion")
    for k, v in zip(keys, values):
        m.SetProp(k, f"{v:.3f}")
    line = stream.readline().split()
    optimized = None
    if line[:1] == ["opt"]:
        (optimized,) = numbers(line[1:], 1)
        m.SetProp("opt_ff_vina_affinity_score", f"{optimized:.3f}")
        line = stream.readline().split()
    needs_score = cfg.ff_steps > 0
    if cfg.ff_mode:
        if len(line) < 4 or line[0] != "cart":
            raise ValueError("missing Cartesian minimization outcome")
        (gradient,) = numbers(line[2:3], 1)
        steps = int(line[1])
        status = " ".join(line[3:])
        # The solver checks convergence again after its last accepted step.
        valid_steps = {
            "gradient converged": 0 <= steps <= cfg.ff_steps,
            "step limit": steps == cfg.ff_steps,
            "line search stalled": 0 <= steps < cfg.ff_steps,
            "bond length limit": steps == 0,
        }
        if gradient < 0 or not valid_steps.get(status, False):
            raise ValueError("inconsistent Cartesian minimization outcome")
        # At this tolerance the rounded sqrt separates the two sides of
        # gg <= 0.1**2. A bond-limit stop can override convergence at step zero.
        converged = status == "gradient converged"
        if status != "bond length limit" and converged != (gradient <= 0.1):
            raise ValueError("inconsistent Cartesian gradient and stop reason")
        needs_score = steps > 0 or converged
        m.SetProp("ff_minimize_steps", str(steps))
        m.SetProp("ff_minimize_gradient_norm", f"{gradient:.9g}")
        m.SetProp("ff_minimize_status", status)
        line = stream.readline().split()
    if (optimized is not None) != needs_score:
        raise ValueError("inconsistent optimized force field score")
    if line != ["terms"]:
        raise ValueError("invalid force field result")
    if not cfg.decomp:
        return
    terms = [numbers(stream.readline().split(), 8) for _ in range(n)]
    atom = [(math.fsum(row[:7]), *row[:7]) for row in terms]
    if not math.isclose(math.fsum(a[0] for a in atom), values[0], rel_tol=1e-10, abs_tol=1e-7):
        raise ValueError("force field decomposition mismatch")
    for j, key in enumerate(("total", "inter_lj", "inter_coulomb", "intra_lj", "intra_coulomb",
                             "torsion", "bond", "angle")):
        size = m.GetNumAtoms()
        array(m, "atom_ff_" + key, (a[j] for a in atom[:size]))
        if size < n:
            m.SetProp(f"decomp_unwritten_ff_{key}", f"{math.fsum(a[j] for a in atom[size:]):.3f}")


def decomposition(m, cfg, stream, n, layout, inter):
    atom = [numbers(stream.readline().split(), 9) for _ in range(n)]
    labels, index = layout
    residue = [[0.0] * 9 for _ in labels]
    last = -1
    while True:
        line = stream.readline().split()
        if line == ["end"]:
            break
        if len(line) != 10:
            raise ValueError("incomplete receptor decomposition")
        i = int(line[0])
        if i <= last or i not in index:
            raise ValueError("invalid receptor index")
        last = i
        row = residue[index[i]]
        for j, value in enumerate(numbers(line[1:], 9)):
            row[j] += value
    for rows in (atom, residue):
        if not math.isclose(math.fsum(a[0] for a in rows), inter, abs_tol=1e-8, rel_tol=1e-10):
            raise ValueError("decomposition differs from pose interaction energy")
        for a in rows:
            if not math.isclose(math.fsum(a[1:]), a[0], abs_tol=1e-8, rel_tol=1e-10):
                raise ValueError("interaction differs from component sum")
    if labels:
        m.SetProp("residue_labels", " ".join(labels))
    written = m.GetNumAtoms()
    for j, k in enumerate(TERMS):
        if j >= 6 and not cfg.weights[1].get(k, 0.0 if k == "elec" else 1.0):
            continue
        array(m, f"atom_{k}", (a[j] for a in atom[:written]))
        if written < n:
            m.SetProp(f"decomp_unwritten_{k}", f"{math.fsum(a[j] for a in atom[written:]):.3f}")
        if labels:
            array(m, f"residue_{k}", (a[j] for a in residue))


def records(stream, cfg, ligands, layout, selected_counts=None, field_keys=None):
    if bool(cfg.selected) != (selected_counts is not None):
        raise ValueError("missing or unexpected selected pose counts")
    for i, mol in enumerate(ligands):
        header = stream.readline().split()
        if len(header) != 3 or header[:2] != ["poses", str(i)]:
            raise ValueError(f"missing or misordered poses for ligand {i}")
        count = int(header[2])
        if selected_counts is not None and count != selected_counts[i]:
            raise ValueError(f"wrong selected pose count for ligand {i}")
        if not (0 if selected_counts is not None else 1) <= count <= cfg.count:
            raise ValueError(f"invalid pose count for ligand {i}")
        for pose in range(count):
            values = numbers(stream.readline().split(), len(SCALARS))
            fields = dict(zip(SCALARS, values))
            xyz = [numbers(stream.readline().split(), 3) for _ in mol.atoms]
            m = molecule(mol, xyz)
            m.SetProp("ud2_pose_index", str(pose))
            if not cfg.decomp:
                for key in ("intra", "inter", "penalty"):
                    del fields["vina_pose_" + key]
            if not mol.rings:
                del fields["ud2_ring_bias_raw"]
            if cfg.bias == "no":
                del fields["ud2_bias_energy"]
            fields["vina_binding_free_energy"] = fields["vina_affinity_score"]
            for k, v in fields.items():
                m.SetProp(k, f"{v:.3f}")
            heavy = [numbers(stream.readline().split(), 5) for a in mol.atoms if a.kind]
            if fields["ud2_n_heavy"] != len(heavy):
                raise ValueError("heavy atom count mismatch")
            count = sum(a.kind != 0 for a in mol.atoms[:m.GetNumAtoms()])
            for j, k in enumerate(HEAVY):
                if count:
                    array(m, "ud2_heavy_" + k, (a[j] for a in heavy[:count]))
            if cfg.decomp:
                decomposition(m, cfg, stream, mol.size, layout, fields["vina_pose_inter"])
            expected = None if field_keys is None else mol.key in field_keys
            forcefield(m, stream, cfg, mol.size, expected=expected)
            yield m
    if stream.read().strip():
        raise ValueError("unexpected result data")
