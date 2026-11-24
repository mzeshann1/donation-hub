"""Unit tests for cli.py request actions (input mocked)."""

import builtins

import cli
from core.inventory import create_offer
from core.requests import create_request, verify_request
from core.allocations import reserve
from core.models import VerificationStatus, RequestStatus


def _feed(monkeypatch, answers):
    answers = iter(answers)
    monkeypatch.setattr(builtins, "input", lambda prompt="": next(answers))


def test_add_request_creates_and_saves(monkeypatch):
    _feed(monkeypatch, ["C1", "AB1", "2", "council", "bedding", "blanket", "", "3", "n"])
    requests = []
    saved = []
    cli.add_request(requests, lambda: saved.append(True))
    assert len(requests) == 1
    assert requests[0].request_id == "R-1"
    assert len(requests[0].items) == 1
    assert saved == [True]


def test_add_request_multiple_lines(monkeypatch):
    _feed(monkeypatch, ["C1", "AB1", "2", "council",
                        "bedding", "blanket", "", "3", "y",
                        "food", "beans", "", "2", "n"])
    requests = []
    cli.add_request(requests, lambda: None)
    assert len(requests[0].items) == 2


def test_verify_request_action(monkeypatch):
    requests = []
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "bedding", "item_name": "blanket", "requested": 3}])
    _feed(monkeypatch, ["R-1"])
    cli.verify_request_action(requests, lambda: None)
    assert requests[0].verification == VerificationStatus.VERIFIED


def test_cancel_request_action_releases(monkeypatch):
    offers, requests, allocations = [], [], []
    create_offer(offers, "bedding", "blanket", 5)
    create_request(requests, "C1", "AB1", 2, "council",
                   lines=[{"category": "bedding", "item_name": "blanket", "requested": 5}])
    verify_request(requests, "R-1")
    reserve(offers, requests, allocations, "OF-1", "RI-1", 3)
    _feed(monkeypatch, ["R-1"])
    cli.cancel_request_action(offers, requests, allocations, lambda: None)
    assert requests[0].status == RequestStatus.CANCELLED
    assert offers[0].available == 5