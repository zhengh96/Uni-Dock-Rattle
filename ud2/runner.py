"""Run the numerical process on DMS batches and publish complete SDF files."""

from concurrent.futures import ThreadPoolExecutor
import io
from itertools import groupby
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import warnings

from rdkit import Chem

from .batching import batches, capacity, receptor_count
from .dms import load, selected_poses
from . import forcefield
from .output import records, residue_layout
from .protocol import write_batch


ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "libexec/dock" if (ROOT / "libexec/dock").is_file() else ROOT / "bazel-bin/dock/dock"


def chunks(indices, ligands, cfg):
    """Give all process chunks in the same output group the same local search budget."""
    local = cfg.local if cfg.local >= 0 else (25 + max(ligands[i].size for i in indices)) // 3
    step = min(64, (len(indices) + cfg.ncpu - 1) // cfg.ncpu)
    workers = min(cfg.ncpu, (len(indices) + step - 1) // step)
    for first in range(0, len(indices), step):
        slot = (first // step) % workers
        threads = cfg.ncpu // workers + int(slot < cfg.ncpu % workers)
        yield indices[first:first + step], local, min(threads, cfg.chains)


def _restore(path, previous):
    if previous is None:
        path.unlink(missing_ok=True)
        return
    try:
        current = path.lstat()
    except FileNotFoundError:
        pass
    else:
        if os.path.samestat(current, previous.lstat()):
            return
    previous.replace(path)


def _publish(drafts: Path, paths: list[Path]) -> None:
    """Replace a single writer's SDF batch, undoing failed renames in reverse."""
    backup = None
    prior = {}
    attempted = []
    can_discard = True
    try:
        for path in paths:
            try:
                mode = path.lstat().st_mode
            except FileNotFoundError:
                continue
            if stat.S_ISDIR(mode):
                raise IsADirectoryError(path)
            if not (stat.S_ISREG(mode) or stat.S_ISLNK(mode)):
                raise ValueError(f"unsupported batch output {path}")
            if backup is None:
                # A failed restore must survive automatic cleanup of the drafts.
                backup = Path(tempfile.mkdtemp(dir=drafts.parent, prefix=".ud2-restore-"))
            saved = backup / path.name
            os.link(path, saved, follow_symlinks=False)
            prior[path] = saved

        can_discard = False
        try:
            for path in paths:
                # An I/O error can arrive after the rename took effect.
                attempted.append(path)
                (drafts / path.name).replace(path)
        except (OSError, KeyboardInterrupt) as error:
            failed = []
            for path in reversed(attempted):
                try:
                    _restore(path, prior.get(path))
                except OSError as undo:
                    failed.append(f"{path}: {undo}")
            if failed:
                recovery = f"saved originals in {backup}" if backup else "no prior files"
                raise RuntimeError(
                    f"incomplete SDF rollback ({recovery}): {', '.join(failed)}"
                ) from error
            can_discard = True
            raise
        can_discard = True
    finally:
        if can_discard and backup is not None:
            shutil.rmtree(backup)


def execute(cfg, binary=ENGINE):
    if cfg.task == "benchmark_one":
        warnings.warn("benchmark_one is a compatibility placeholder in the reference CPU engine")
        return []
    exe = binary.resolve(strict=True)
    (receptor,) = load(cfg.receptor, receptor=True, strict=False)
    ligands = load(cfg.ligand, use_ranges=cfg.use_ranges, strict=False)
    pocket_atoms = receptor_count(receptor, cfg.grid)
    host = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    limit = capacity(host, pocket_atoms)
    parameters = forcefield.prepare(cfg, ligands, receptor)
    field_keys = parameters[1].keys() if parameters else frozenset()
    layout = residue_layout(receptor, cfg.grid) if cfg.decomp else None
    cfg.output.mkdir(exist_ok=True, parents=True)

    def request(indices, local, threads, fields):
        chunk = [ligands[i] for i in indices]
        poses = None
        if cfg.selected:
            poses = {mol.key: selected_poses(cfg.selected, mol, cfg.count) for mol in chunk}
        data = io.StringIO()
        cfg.header(data, indices, chunk, local, threads)
        write_batch(data, cfg.grid, receptor, chunk, cfg.angular, poses)
        forcefield.write(data, fields, cfg, chunk)
        result = subprocess.run([exe], text=True, input=data.getvalue(), capture_output=True)
        if result.returncode:
            raise RuntimeError(f"docking exited with {result.returncode}: {result.stderr[-1000:]}")
        counts = [len(poses[mol.key]) for mol in chunk] if poses is not None else None
        return chunk, result.stdout, counts

    def batch(job):
        if not cfg.ff_steps or len(field_keys) == len(ligands):
            return [request(*job, parameters)]
        # FF1 has one minimization budget per request. Run contiguous subsets
        # serially inside the original worker, retaining its IDs and budgets.
        indices, local, threads = job
        groups = groupby(indices, key=lambda i: ligands[i].key in field_keys)
        return [request(list(run), local, threads, parameters if enabled else None)
                for enabled, run in groups]

    paths = []
    with tempfile.TemporaryDirectory(dir=cfg.output, prefix=".ud2-") as tmp:
        with ThreadPoolExecutor(max_workers=cfg.ncpu) as executor:
            routing = batches(ligands, pocket_atoms, cfg.chains, limit)
            for group_id, indices in enumerate(routing, 1):
                path = cfg.output / f"{cfg.ligand.stem}_{group_id}.sdf"
                draft = Path(tmp) / path.name
                jobs = list(chunks(indices, ligands, cfg))
                with Chem.SDWriter(str(draft)) as writer:
                    writer.SetKekulize(False)
                    for start in range(0, len(jobs), cfg.ncpu):
                        for results in executor.map(batch, jobs[start:start + cfg.ncpu]):
                            for chunk, response, counts in results:
                                for mol in records(io.StringIO(response), cfg, chunk, layout, counts, field_keys):
                                    writer.write(mol)
                if not draft.stat().st_size and not cfg.selected:
                    raise ValueError("no SDF records written")
                paths.append(path)
        # The processing collector concatenates SDFs left by earlier batches.
        # Check before replacing any current file and never remove a user's data.
        batch_name = re.compile(re.escape(cfg.ligand.stem) + r"_[1-9][0-9]*\.sdf")
        expected = set(paths)
        for previous in cfg.output.iterdir():
            if batch_name.fullmatch(previous.name) and previous not in expected:
                raise ValueError(f"stale batch output {previous}, choose a fresh output directory")
        _publish(Path(tmp), paths)
    return paths
