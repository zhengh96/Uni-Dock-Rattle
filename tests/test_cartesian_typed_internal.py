"""Coverage and distinguishing inputs for the intraligand typing proofs."""

from collections import Counter

from scripts.proof_audit import MUTATIONS, ROOT


def test_internal_journal_uses_native_results_and_the_existing_log():
    src = ROOT / "roundoff/src"
    assert "pub mod CartesianTypedInternal" in (src / "Lib.antt").read_text().splitlines()
    module = (src / "CartesianTypedInternal.antt").read_text()
    for token in ("L.prepare", "C.Contract", "C.exchange", "C.Meaning",
                  "N.internal_gradient", "T.Run", "T.visited", "L.pairs",
                  "O.after_inner", "O.linked"):
        assert token in module
    assert "N.contact_flags" in (src / "CartesianContactFlags.antt").read_text()


def test_direct_mutations_target_the_two_indices_calls_and_composition():
    module = (ROOT / "roundoff/src/CartesianTypedInternal.antt").read_text()
    variants = [(name, before, after) for group, name, before, after in MUTATIONS
                if group == "roundoff" and before in module]
    assert Counter(name for name, _, _ in variants) == {
        "prepared_flags": 2, "typed_run": 4, "typed_objective": 1,
    }
    for name, before, after in variants:
        assert f"pub {name} :" in module
        assert module.count(before) == 1 and before != after


def test_witnesses_distinguish_slot_index_skip_and_restart_errors():
    # Synthetic ligand with a donor, an acceptor and an acceptor at the
    # cutoff. Only a saturated hydrogen bond has nonzero weight (-1).
    x = (0, -2, 8)
    donors, acceptors = {0}, {1, 2}
    eligible = {(i, j) for i in donors for j in acceptors}
    eligible |= {(j, i) for i, j in eligible}
    assert (0, 1) in eligible and (0, 0) not in eligible
    assert (1, 0) in eligible and (1, 1) not in eligible
    assert 2 - (1.8 + 1.7) == -1.5 != 2 - (1.8 + 1.8)

    keys = [(0, 1), (0, 2), (1, 0), (0, 1)]
    active = [k for k in keys if (x[k[0]] - x[k[1]]) ** 2 < 64]
    assert active == [(0, 1), (1, 0), (0, 1)]
    assert active != list(dict.fromkeys(active))
    assert all(k in eligible and abs(x[k[0]] - x[k[1]]) - 3.5 < -0.7 for k in active)
    # An eligible but skipped pair has no flag call and must retain the
    # previous accumulator. Starting before the optional inner wall differs.
    before = 0
    center = sum(x) / len(x)
    after = before + 10 * max(0, center - 1)  # inner upper x face at 1 Å
    assert (0, 2) in eligible and (0, 2) not in active
    def trajectory(bonds):
        words = [after]
        for key in keys:
            words.append(words[-1] - int(key in active and key in bonds))
        return words

    trace = trajectory(eligible)
    assert trace == [10, 9, 9, 8, 7]
    # Both the unused receptor table and the aromatic table can be empty.
    assert trajectory(set()) == [10] * 5
    assert trace[2] != trace[0]
    assert trace[-1] != before - len(active)
