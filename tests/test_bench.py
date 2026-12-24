import pytest

from bench.batch import panel
from bench.check_numeric import bits, gaussian
from bench.paired_timing import summarize
from bench.tyk2 import check_pose_sum


def test_batch_groups_and_duplicate_seeds(tmp_path):
    sample = tmp_path / "Astex" / "example"
    sample.mkdir(parents=True)
    (sample / "grid.json").touch()
    with pytest.raises(ValueError, match="missing input"):
        panel(tmp_path, ["Astex"], [3])
    for name in ("ligand.dms", "receptor.dms"):
        (sample / name).touch()
    assert panel(tmp_path, ["Astex"], [2, 3]) == [sample.relative_to(tmp_path)]
    with pytest.raises(ValueError, match="incomplete group"):
        panel(tmp_path, ["Astex", "CASF2016"], [3])
    with pytest.raises(ValueError, match="distinct uint64"):
        panel(tmp_path, ["Astex"], [3, 3])


def test_reference_identity_must_be_explicit_and_cannot_replace_a_release(tmp_path):
    from bench.batch import identity
    from bench.run import digest

    # Synthetic bytes exercise artifact identification only.
    exe = tmp_path / "bin/ud2"
    exe.parent.mkdir()
    exe.write_bytes(b"\x7fELFreference fixture")
    exe.chmod(0o755)
    sha = digest(exe)
    with pytest.raises(FileNotFoundError):
        identity(tmp_path, None)
    assert identity(tmp_path, sha) == {"binary": sha, "reference": True}
    exe.write_bytes(b"\x7fELFchanged")
    with pytest.raises(ValueError, match="digest"):
        identity(tmp_path, sha)
    (tmp_path / "manifest.json").write_text("{}")
    with pytest.raises(ValueError, match="release"):
        identity(tmp_path, digest(exe))


def test_timing_uses_medians_and_detects_drift():
    def run(label, cpu, wall):
        return dict(sha256={"out/a.sdf": label}, cpu=cpu, wall=wall,
                    cpu_fraction=cpu/wall, slow_ms=[2037] if label == "a" else [])

    rows = [dict(reference=run("a", 2, 5), candidate=run("b", 1, 4)),
            dict(reference=run("a", 4, 7), candidate=run("b", 3, 4))]
    assert summarize(rows) == dict(speedup=dict(cpu=1.5, wall=1.5),
                                   min_cpu_fraction=0.25, max_warning_ms=2037)
    rows[1]["candidate"]["sha256"]["out/a.sdf"] = "changed"
    with pytest.raises(ValueError, match="candidate repeats"):
        summarize(rows)


def test_probe_rejects_correct_combination_of_wrong_exponentials():
    # At gap zero, exp(0) must be one. The dummy pair has a consistent
    # weighted sum and slope, but supplies 0.5 for both exponentials.
    row = (0., 16384., 16384., 0., 0., 0., 0., 0., 0.)
    words = tuple(map(bits, (-0., -2.25, 0.5, 0.5, 0.5, 0.5, 1., 0.75)))
    with pytest.raises(ValueError, match="near64"):
        gaussian(row, words)
    with pytest.raises(ValueError, match="order"):
        gaussian(row, words[:-1] + (bits(-0.75),))


def test_binary64_does_not_inherit_large_binary32_box_error():
    row = terms(0.556, 83.527, 2536705.832, 2536789.915)
    assert abs(check_pose_sum(row, "binary64")) < 1e-9
    with pytest.raises(ValueError):
        check_pose_sum(terms(0.556, 83.527, 2536705.832, 2536789.919), "binary64")


def terms(intra, inter, penalty, total):
    return dict(vina_pose_intra=intra, vina_pose_inter=inter,
                vina_pose_penalty=penalty, vina_pose_score=total)


def test_high_penalty_float32_spacing():
    # TYK2 randomize, seed 12345. At this magnitude adjacent floats differ by 0.125.
    row = terms(0.261, 192.299, 1176181.750, 1176374.250)
    assert check_pose_sum(row) == pytest.approx(0.06)
    row["vina_pose_score"] += 0.25
    with pytest.raises(ValueError):
        check_pose_sum(row)


def test_small_pose_score_is_checked_at_the_reported_precision():
    assert check_pose_sum(terms(0.123, -4.567, 0.0, -4.445)) == pytest.approx(0.001)
    with pytest.raises(ValueError):
        check_pose_sum(terms(0.123, -4.567, 0.0, -4.44))
