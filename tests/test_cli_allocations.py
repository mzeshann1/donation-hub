"""Unit tests for cli.py allocation actions (input mocked)."""

import builtins

import cli
from core.inventory import create_offer
from core.requests import create_request, verify_request
from core.allocations import reserve
from core.models import AllocationStatus


def _feed(monkeypatch, answers):
    answers = iter(answers)
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))


def _verified_world():
    offers, requests, allocations = [], [], []
    create_offer(offers, "bedding", "blanket", 5)
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "bedding", "item_name": "blanket", "requested": 5}])
    verify_request(requests, "R-1")
    return offers, requests, allocations


def test_reserve_action_reserves(monkeypatch):
    offers, requests, allocations = _verified_world()
    _feed(monkeypatch, ["OF-1", "RI-1", "3"])
    cli.reserve_action(offers, requests, allocations, lambda: None)
    assert len(allocations) == 1
    assert allocations[0].reserved_remaining == 3
    assert offers[0].available == 2


def test_reserve_action_reports_error(monkeypatch, capsys):
    offers, requests, allocations = _verified_world()
    _feed(monkeypatch, ["OF-1", "RI-1", "99"])
    cli.reserve_action(offers, requests, allocations, lambda: None)
    assert allocations == []
    assert "Could not reserve" in capsys.readouterr().out


def test_collect_action_collects(monkeypatch):
    offers, requests, allocations = _verified_world()
    reserve(offers, requests, allocations, "OF-1", "RI-1", 3)
    _feed(monkeypatch, ["AL-1", "3"])
    cli.collect_action(offers, requests, allocations, lambda: None)
    assert allocations[0].status == AllocationStatus.COLLECTED
    assert requests[0].items[0].fulfilled == 3


def test_release_action_releases(monkeypatch):
    offers, requests, allocations = _verified_world()
    reserve(offers, requests, allocations, "OF-1", "RI-1", 3)
    _feed(monkeypatch, ["AL-1"])
    cli.release_action(offers, allocations, lambda: None)
    assert allocations[0].status == AllocationStatus.RELEASED
    assert offers[0].available == 5