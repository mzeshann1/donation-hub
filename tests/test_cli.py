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
    _feed(monkeypatch, ["bedding", "blanket", "", "5"])
    offers = []
    saved = []
    cli.add_offer(offers, lambda: saved.append(True))
    assert len(offers) == 1
    assert offers[0].offer_id == "OF-1"
    assert offers[0].total == 5
    assert saved == [True]


def test_add_offer_rejects_bad_total_and_does_not_save(monkeypatch, capsys):
    _feed(monkeypatch, ["bedding", "blanket", "", "0"])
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