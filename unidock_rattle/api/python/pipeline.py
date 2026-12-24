"""Python entry point matching the positional argument order of the 0.4.8 binding."""

from ud2.config import resolve
from ud2.runner import execute


# Interface version of the 0.4.8 binding. The project version is unidock_rattle.__version__.
__version__ = "0.4.8"


def run_docking_pipeline(ligand_dms_path, receptor_dms_path, output_dir,
                         center_x, center_y, center_z, size_x, size_y, size_z,
                         task="screen", search_mode="balance", exhaustiveness=512,
                         randomize=True, mc_steps=40, opt_steps=-1, refine_steps=5,
                         num_pose=10, rescore_pool=10, rmsd_limit=1.0, energy_range=5.0,
                         seed=1234567, constraint_docking=False, use_tor_lib=False,
                         cluster_atom_indices=(), constrained_atom_indices=(), decomp=False,
                         ff_minimize_steps=0, ff_minimize_mode=0, bias="no", bias_k=0.0,
                         gpu_device_id=0, selected_poses=""):
    options = dict(
        Inputs=dict(ligand_dms_full=ligand_dms_path, receptor_dms_full=receptor_dms_path,
                    selected_poses=selected_poses),
        Outputs=dict(dir=output_dir),
        Settings=dict(center_x=center_x, center_y=center_y, center_z=center_z, size_x=size_x,
                      size_y=size_y, size_z=size_z, task=task, search_mode=search_mode,
                      constraint_docking=constraint_docking, decomp=decomp),
        Advanced=dict(exhaustiveness=exhaustiveness, randomize=randomize, mc_steps=mc_steps,
                      opt_steps=opt_steps, refine_steps=refine_steps, num_pose=num_pose,
                      rescore_pool=rescore_pool, rmsd_limit=rmsd_limit, energy_range=energy_range,
                      seed=seed, tor_lib=use_tor_lib, cluster_atom_indices=cluster_atom_indices,
                      constrained_atom_indices=constrained_atom_indices, ff_minimize_steps=ff_minimize_steps,
                      ff_minimize_mode=ff_minimize_mode),
        bias=dict(type=bias, k=bias_k),
    )
    execute(resolve(options, api=True))
