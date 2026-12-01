"""Unit tests for cli.py offer actions (input mocked)."""

import builtins

import pytest

import cli
from core.inventory import create_offer
from core.models import OfferStatus


def _feed(monkeypatch, answers):
    answers = iter(answers)
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))


def test_add_offer_creates_and_saves(monkeypatch):
    _feed(monkeypatch, ["bedding", "blanket", "", "5", ""])
    offers = []
    saved = []
    cli.add_offer(offers, lambda: saved.append(True))
    assert len(offers) == 1
    assert offers[0].offer_id == "OF-1"
    assert offers[0].total == 5
    assert saved == [True]


def test_add_offer_rejects_bad_total_and_does_not_save(monkeypatch, capsys):
    _feed(monkeypatch, ["bedding", "blanket", "", "0", ""])
    offers = []
    cli.add_offer(offers, lambda: pytest.fail("should not save on invalid input"))
    assert offers == []
    assert "Could not add offer" in capsys.readouterr().out


def test_archive_offer_action(monkeypatch):
    offers = []
    create_offer(offers, "bedding", "blanket", 5)
    _feed(monkeypatch, ["OF-1"])
    cli.archive_offer_action(offers, lambda: None)
    assert offers[0].status == OfferStatus.ARCHIVED


def test_archive_offer_action_unknown_id(monkeypatch, capsys):
    _feed(monkeypatch, ["OF-99"])
    cli.archive_offer_action([], lambda: None)
    assert "Could not archive offer" in capsys.readouterr().out



def test_export_shortage_action_writes_csv(monkeypatch, tmp_path, capsys):
    from core.requests import create_request, verify_request
    offers = []
    requests = []
    create_offer(offers, "food", "rice", 2)
    r = create_request(requests, "CASE-1", "M1", 3, "council",
                       [{"category": "food", "item_name": "rice", "requested": 8, "variant": ""}])
    verify_request(requests, r.request_id)
    path = tmp_path / "out.csv"
    _feed(monkeypatch, [str(path)])
    cli.export_shortage_action(offers, requests)
    assert path.exists()
    text = path.read_text(encoding="utf-8")
    assert "item_name" in text
    assert "rice" in text
    assert "Exported 1 shortage row" in capsys.readouterr().out




def test_show_expiring_lists_expired(capsys):
    offers = []
    create_offer(offers, "food", "milk", 5, expiry_date="2020-01-01")
    cli.show_expiring(offers)
    out = capsys.readouterr().out
    assert "EXPIRED" in out
    assert "milk" in out