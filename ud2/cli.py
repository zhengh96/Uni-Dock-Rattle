"""Command line interface compatible with the CPU YAML dispatcher."""

import argparse
from pathlib import Path
import re
import sys
import yaml

from .config import WEIGHTS, integer, mapping, resolve as resolve_config
from .runner import ENGINE, execute


# yaml-cpp reads these as strings. Only literal "no" disables a bias.
_STRING_FIELDS = {
    "Inputs": {"ligand_dms_full", "receptor_dms_full", "selected_poses"},
    "Outputs": {"dir"},
    "Advanced": {"ligand_dms", "protein_dms", "bias"},
    "bias": {"type"},
}
_INTEGER_FIELDS = {
    "Hardware": {"ncpu"},
    "Advanced": {"exhaustiveness", "mc_steps", "opt_steps", "refine_steps", "num_pose",
                 "rescore_pool", "seed", "rng_period", "ff_minimize_steps", "ff_minimize_mode"},
}
_BOOL_FIELDS = {
    "Settings": {"constraint_docking", "decomp", "angular_hbond"},
    "Advanced": {"randomize", "tor_lib", "use_grid"},
}
# The pinned yaml-cpp converter accepts only these spellings and cases.
_BOOL_TEXT = {
    spelling: result
    for result, words in (("true", ("y", "yes", "true", "on")), ("false", ("n", "no", "false", "off")))
    for name in words
    for spelling in (name, name.upper(), name.capitalize())
}
_REAL_FIELDS = {
    "Settings": {"center_x", "center_y", "center_z", "size_x", "size_y", "size_z", "inner_box"},
    "Advanced": {"rmsd_limit", "energy_range", "bias_k"},
    "bias": {"k"},
}
_REAL_BLOCKS = {
    ("Settings", "score_weights"): WEIGHTS,
    ("Settings", "rescore_weights"): WEIGHTS,
    ("Settings", "affinity_weights"): WEIGHTS,
    ("bias", "ring"): {"k", "s", "d0"},
}
_SCALAR_TAGS = {f"tag:yaml.org,2002:{kind}" for kind in
                ("str", "int", "float", "bool", "timestamp", "null", "merge", "value")}


class _ConfigLoader(yaml.SafeLoader):
    """Apply the CPU option type before PyYAML implicitly converts its scalar."""

    @staticmethod
    def _integer(value, name):
        # yaml-cpp extracts a signed int with the base inferred from the
        # scalar spelling, including quotes around an octal or hex number.
        if not isinstance(value, yaml.ScalarNode) or value.tag not in _SCALAR_TAGS:
            raise ValueError(f"{name} must be a CPU integer")
        text = value.value.rstrip(" \t\n\r\v\f")
        if not re.fullmatch(r"[+-]?(?:0[xX][0-9a-fA-F]+|0[0-7]*|[1-9][0-9]*)", text):
            raise ValueError(f"{name} must be a CPU integer")
        digits = text.lstrip("+-")
        base = 16 if digits.startswith(("0x", "0X")) else 8 if digits.startswith("0") else 10
        number = int(text, base)
        if not -(2**31) <= number < 2**31:
            raise ValueError(f"{name} must fit in a signed 32-bit integer")
        return yaml.ScalarNode("tag:yaml.org,2002:int", str(number))

    @classmethod
    def _cluster_indices(cls, value):
        def items(node, name):
            if isinstance(node, yaml.ScalarNode) and node.implicit_null:
                return []
            if not isinstance(node, yaml.SequenceNode) or node.tag != cls.DEFAULT_SEQUENCE_TAG:
                raise ValueError(f"{name} must be a sequence or null")
            return node.value

        # Preserve empty slots and leave aliased sequences in other fields intact.
        name = "Advanced.cluster_atom_indices"
        rows = []
        for i, row in enumerate(items(value, name)):
            label = f"{name}[{i}]"
            atoms = [cls._integer(atom, f"{label}[{j}]")
                     for j, atom in enumerate(items(row, label))]
            rows.append(yaml.SequenceNode(cls.DEFAULT_SEQUENCE_TAG, atoms))
        return yaml.SequenceNode(cls.DEFAULT_SEQUENCE_TAG, rows)

    @staticmethod
    def _decimal_reals(mapping, fields, section):
        # Read the spelling before PyYAML converts e.g. 1:20 to 80 or -0 to 0.
        # Replace only this use since a coordinate and a seed can share an anchor.
        for index, (key, value) in enumerate(mapping.value):
            if not isinstance(key, yaml.ScalarNode) or key.value not in fields:
                continue
            if not isinstance(value, yaml.ScalarNode) or value.tag not in _SCALAR_TAGS:
                raise ValueError(f"{section}.{key.value} must be a decimal number")
            text = value.value.rstrip(" \t\n\r\v\f")
            if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", text):
                raise ValueError(f"{section}.{key.value} must be a decimal number")
            mapping.value[index] = (key, yaml.ScalarNode("tag:yaml.org,2002:float", text))

    def compose_scalar_node(self, anchor):
        # After tag resolution, !!null ~ and a plain ~ have the same tag.
        implicit = self.peek_event().tag is None
        node = super().compose_scalar_node(anchor)
        node.implicit_null = implicit and node.tag == "tag:yaml.org,2002:null"
        return node

    def compose_mapping_node(self, anchor):
        # yaml-cpp looks up the first direct key. It never expands <<.
        node = super().compose_mapping_node(anchor)
        direct = []
        seen = set()
        for key, value in node.value:
            if isinstance(key, yaml.ScalarNode):
                if key.tag not in _SCALAR_TAGS:
                    raise ValueError(f"unsupported configuration key tag {key.tag}")
                if key.value == "<<" or key.value in seen:
                    continue
                seen.add(key.value)
                # The CPU reader compares scalar key text even for tagged keys.
                key = yaml.ScalarNode(self.DEFAULT_SCALAR_TAG, key.value)
            direct.append((key, value))
        node.value = direct
        return node

    def construct_document(self, node):
        if not isinstance(node, yaml.MappingNode):
            raise ValueError("config must be a mapping")
        for section, options in node.value:
            if not isinstance(section, yaml.ScalarNode) or not isinstance(options, yaml.MappingNode):
                continue
            self._decimal_reals(options, _REAL_FIELDS.get(section.value, ()), section.value)
            fields = _STRING_FIELDS.get(section.value, ())
            integers = _INTEGER_FIELDS.get(section.value, ())
            flags = _BOOL_FIELDS.get(section.value, ())
            for index, (key, value) in enumerate(options.value):
                if not isinstance(key, yaml.ScalarNode):
                    continue
                if section.value == "Advanced" and key.value == "cluster_atom_indices":
                    options.value[index] = (key, self._cluster_indices(value))
                    continue
                if key.value in integers:
                    options.value[index] = (key, self._integer(value, f"{section.value}.{key.value}"))
                    continue
                if key.value in flags:
                    if (not isinstance(value, yaml.ScalarNode) or value.tag not in _SCALAR_TAGS
                            or value.value not in _BOOL_TEXT):
                        raise ValueError(f"{section.value}.{key.value} must be a CPU boolean")
                    # Retag only this use. A path can alias the same scalar.
                    options.value[index] = (key, yaml.ScalarNode("tag:yaml.org,2002:bool", _BOOL_TEXT[value.value]))
                    continue
                block = _REAL_BLOCKS.get((section.value, key.value))
                if block and isinstance(value, yaml.MappingNode):
                    self._decimal_reals(value, block, f"{section.value}.{key.value}")
                if key.value not in fields:
                    continue
                if not isinstance(value, yaml.ScalarNode) or value.tag not in _SCALAR_TAGS:
                    raise ValueError(f"{section.value}.{key.value} must be a string scalar")
                # yaml-cpp as<std::string>() maps a null node to the literal "null".
                # Replace the use, not its target: a YAML alias can also supply a number.
                text = "null" if value.implicit_null else value.value
                options.value[index] = (key, yaml.ScalarNode(self.DEFAULT_SCALAR_TAG, text))
        return super().construct_document(node)


def resolve(config, *, api=False):
    """Expand the CLI-only schedule before the common task rules are applied."""
    settings = mapping(config, "config").get("Settings")
    if api or not isinstance(settings, dict) or settings.get("search_mode") != "thorough":
        return resolve_config(config, api=api)

    advanced = mapping(config.get("Advanced", {}), "Advanced")
    # Named schedules still reject malformed limits even when overriding them.
    for key, minimum in (("exhaustiveness", 1), ("mc_steps", 0)):
        if key in advanced:
            integer(advanced[key], key, minimum)
    return resolve_config(dict(config, Settings=dict(settings, search_mode="free"),
                               Advanced=dict(advanced, exhaustiveness=69, mc_steps=20)))


def example_config():
    """Keep the 0.4.8 example search policy and use the DMS inputs the CPU accepts."""
    return dict(
        Inputs=dict(ligand_dms_full="ligand.dms", receptor_dms_full="receptor.dms"),
        Outputs=dict(dir="./res2"),
        Hardware=dict(ncpu=10),
        Settings=dict(task="screen", search_mode="free", constraint_docking=False,
                      angular_hbond=True, center_x=-22.3, center_y=1., center_z=27.3,
                      size_x=30., size_y=30., size_z=30.),
        Advanced=dict(seed=1234567, exhaustiveness=512, randomize=True, mc_steps=40,
                      opt_steps=-1, refine_steps=5, rmsd_limit=1., num_pose=10,
                      rescore_pool=10, energy_range=10., tor_lib=False))


def main(argv=None, *, binary=ENGINE):
    p = argparse.ArgumentParser(prog="ud2")
    p.add_argument("--version", action="version",
                   version="0.4.8 (Uni-Dock-Rattle 0.1.0, UD2-compatible interface)")
    p.add_argument("--log", type=Path, default=Path("ud.log"))
    p.add_argument("--dump_config", nargs="?", const="default.yaml", type=Path)
    p.add_argument("config", nargs="?", type=Path,
                   help="CPU YAML file. Under Settings, use search_mode: thorough "
                        "for 69 chains and 20 Monte Carlo steps per chain in screen mode.")
    args = p.parse_args(argv)
    try:
        if args.dump_config:
            args.dump_config.write_text(yaml.safe_dump(example_config(), sort_keys=False))
            return 0
        if args.config is None:
            p.error("missing configuration file")
        cfg = resolve(yaml.load(args.config.read_text(), Loader=_ConfigLoader))
        paths = execute(cfg, binary)
        status = "Scoring fixed poses on CPU" if cfg.task == "score" else f"CPU task {cfg.task}"
        text = "\n".join([status, *(str(path) for path in paths)])
        args.log.write_text(text + "\n")
        print(text)
        return 0
    except (KeyError, OSError, RuntimeError, ValueError, TypeError, yaml.YAMLError) as exc:
        print(f"ud2: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
