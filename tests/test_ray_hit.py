"""Require one selected sample to drive both parts of the ordered write."""
from pathlib import Path


def test_selected_contact_has_one_geometric_source():
    src = Path(__file__).resolve().parents[1] / "roundoff/src"
    s = " ".join((src / "RayHit.antt").read_text().split())
    for role, ligand, receptor in (("donor", "d", "a"), ("hydrogen", "d", "a"),
                                   ("acceptor", "a", "d")):
        assert f"ligand L.{role} d a = {ligand}" in s
        assert f"receptor L.{role} d a = {receptor}" in s
    assert "pub oriented :" in s
    assert "oriented d a = (refl, refl, refl)" in s
    sig = s.split("pub hit :", 1)[1].split("hit role", 1)[0]
    for link in (
        "S.Calls d z a left right angle g",
        "N.displacement2 u.0 u.1 u.2 v.0 v.1 v.2 delta",
        "N.contact_surface delta.3 p q surface",
        "N.search_gradient surface.2 c b w h t k angle.1",
        "N.gradient_update old (G.input i (L.radial role) result.1) result.0.2.2 (L.word role i g) (L.radial role) out",
        "W.Corrected m (L.radial role) old (L.word role i g) out.2",
        "(real angle.1) (weight (S.angle_at d z a)) (L.ideal role i (S.reference d z a)) (L.budget role)",
    ):
        assert link in sig
    for step in ("S.sample", "L.select", "update_from_source", "W.write"):
        assert step in s
    lib = (src / "Lib.antt").read_text()
    for module in ("RayHit", "RaySlot"):
        assert f"pub mod {module}" in lib
