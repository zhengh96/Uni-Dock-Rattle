"""A changed assertion must be challenged by a proof, not a missing identifier."""
import pytest

from scripts import proof_audit as audit


@pytest.mark.parametrize("kind", ["Scope", "Parse", "Layout", "ResourceLimit", "Unknown"])
def test_misdirected_rejection_is_an_audit_failure(monkeypatch, kind):
    trial = next(row for row in audit.MUTATIONS if row[1] == "evaluated"
                 and "rational r - strength r * response" in row[2])
    error = dict(kind=kind, finding="operator not in scope")
    declaration = dict(name=trial[1], status="rejected", errors=[error],
                       depends_on_unadmitted=False)
    report = dict(verdict="rejected:user", modules=[dict(declaration_reports=[declaration])])
    monkeypatch.setattr(audit, "report", lambda *args: report)
    with pytest.raises(ValueError, match="diagnostic"):
        audit.mutation(*trial)
