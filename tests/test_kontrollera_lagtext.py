"""Tester för aktualitetskontrollen (scripts/kontrollera_lagtext.py).

Skriptet ska hitta ändringar men aldrig skriva. Nätverket är utbytt, så
testerna säger inget om hur källornas sidor ser ut just nu.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import hamta_lagtext as hamtare  # noqa: E402
import kontrollera_lagtext as kontroll  # noqa: E402


def test_jamfor_hittar_alla_slags_skillnader():
    rapport = kontroll.jamfor(
        {"1": "Samma.", "2": "Sex månader.", "3": "Borta."},
        {"1": "Samma .", "2": "Ett år.", "4": "Ny."},
        {"1": ("2031-09-10", "X"), "99": (None, "Utanför registret")},
        {"1", "2", "3", "4"},
    )
    assert rapport.andrade == {"2": ("Sex månader.", "Ett år.")}
    assert rapport.tillkomna == ("4",)
    assert rapport.borta == ("3",)
    assert rapport.kommande == {"1": "2031-09-10"}
    assert not rapport.aktuell


def test_kommande_andring_ar_ingen_skillnad():
    rapport = kontroll.jamfor({"1": "A"}, {"1": "A"}, {"1": (None, "B")}, {"1"})
    assert rapport.aktuell


def test_skillnaden_visar_bara_orden_som_andrats():
    assert kontroll.skillnad("i högst sex månader", "i högst ett år") == (
        "[sex månader -> ett år]"
    )


def test_berorda_moduler_hittas_via_facit():
    assert "fastighetsratt" in kontroll.moduler_som_anvander("4:3", "JB")
    assert kontroll.moduler_som_anvander("999", "AvtL") == []


@pytest.fixture
def lagrad_avtl(tmp_path, monkeypatch):
    fil = tmp_path / "1915-218.json"
    fil.write_text(
        json.dumps({"hamtad": "2020-01-01", "paragrafer": {"36": "Gammal text."}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(hamtare, "LAGTEXT_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["x", "--lag", "AvtL", "--kalla", "lagen.nu"])
    return fil


def test_rapporten_skriver_aldrig_till_filen(lagrad_avtl, monkeypatch, capsys):
    fore = lagrad_avtl.read_bytes()
    monkeypatch.setattr(
        hamtare,
        "hamta_sida",
        lambda _u: '<section class="paragraf"><span class="n">36 §</span>'
        '<div class="paragraf-body"><p>Ny text.</p></div></section>',
    )
    assert kontroll.main() == 1
    ut = capsys.readouterr().out
    assert "36 § AvtL: ny lydelse [Gammal -> Ny]" in ut
    assert "avtalsratt" in ut
    assert lagrad_avtl.read_bytes() == fore


def test_en_kalla_som_ar_nere_ger_inte_klartecken(lagrad_avtl, monkeypatch, capsys):
    def nere(_url: str) -> str:
        raise OSError("nere")

    monkeypatch.setattr(hamtare, "hamta_sida", nere)
    assert kontroll.main() == 2
    assert "Kunde inte kontrolleras: AvtL" in capsys.readouterr().out
