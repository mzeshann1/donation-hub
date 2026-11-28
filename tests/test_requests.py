"""Unit tests for core.requests (request service)."""

from datetime import datetime, timezone

import pytest

from core.requests import (
    RequestError,
    get_request,
    list_requests,
    create_request,
    update_request,
    verify_request,
    cancel_request,
    search_requests,

)
from core.validation import ValidationError
from core.models import RequestStatus, VerificationStatus

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def a_line(category="bedding", item_name="blanket", requested=3, variant=""):
    return {"category": category, "item_name": item_name, "requested": requested, "variant": variant}


def make_request(requests, **changes):
    params = dict(
        case_reference="CASE-1", postcode_area="AB1", urgency=2,
        referral_source="council", lines=[a_line()], now=NOW,
    )
    params.update(changes)
    return create_request(requests, **params)


def test_create_request_builds_ids_and_defaults():
    requests = []
    request = make_request(requests)
    assert request.request_id == "R-1"
    assert request.items[0].requested_item_id == "RI-1"
    assert request.items[0].request_id == "R-1"
    assert request.status == RequestStatus.OPEN
    assert request.verification == VerificationStatus.UNVERIFIED
    assert requests == [request]


def test_create_request_multiple_lines_get_sequential_item_ids():
    requests = []
    request = make_request(requests, lines=[a_line(), a_line(item_name="pillow")])
    assert [item.requested_item_id for item in request.items] == ["RI-1", "RI-2"]


def test_create_request_ids_continue_across_requests():
    requests = []
    make_request(requests)
    second = make_request(requests)
    assert second.request_id == "R-2"
    assert second.items[0].requested_item_id == "RI-2"


def test_create_request_no_lines_raises():
    with pytest.raises(ValidationError):
        create_request([], "CASE-1", "AB1", 2, "council", lines=[], now=NOW)


def test_create_request_bad_urgency_raises():
    with pytest.raises(ValidationError):
        make_request([], urgency=5)


def test_get_request_found_and_missing():
    requests = []
    request = make_request(requests)
    assert get_request(requests, "R-1") is request
    with pytest.raises(RequestError):
        get_request(requests, "R-99")


def test_verify_request_makes_it_reservable():
    requests = []
    make_request(requests)
    request = verify_request(requests, "R-1")
    assert request.verification == VerificationStatus.VERIFIED
    assert request.is_reservable is True


def test_cancel_request_sets_status():
    requests = []
    make_request(requests)
    verify_request(requests, "R-1")
    request = cancel_request(requests, "R-1")
    assert request.status == RequestStatus.CANCELLED
    assert request.is_reservable is False


def test_list_requests_hides_cancelled():
    requests = []
    make_request(requests)
    make_request(requests)
    cancel_request(requests, "R-2")
    assert [r.request_id for r in list_requests(requests)] == ["R-1"]
    assert len(list_requests(requests, include_cancelled=True)) == 2


def test_verify_unknown_id_raises():
    with pytest.raises(RequestError):
        verify_request([], "R-1")


def test_cancel_unknown_id_raises():
    with pytest.raises(RequestError):
        cancel_request([], "R-1")



def test_search_requests_by_keyword_matches_case_ref_and_line_name():
    requests = []
    make_request(requests, case_reference="CASE-100", lines=[a_line(item_name="rice")])
    make_request(requests, case_reference="CASE-200", lines=[a_line(item_name="coat")])
    assert [r.case_reference for r in search_requests(requests, keyword="case-100")] == ["CASE-100"]
    assert [r.case_reference for r in search_requests(requests, keyword="RICE")] == ["CASE-100"]


def test_search_requests_status_and_verified_filters():
    requests = []
    r1 = make_request(requests, case_reference="CASE-1")
    make_request(requests, case_reference="CASE-2")
    verify_request(requests, r1.request_id)
    assert [r.case_reference for r in search_requests(requests, verified_only=True)] == ["CASE-1"]
    opens = search_requests(requests, status=RequestStatus.OPEN)
    assert {r.case_reference for r in opens} == {"CASE-1", "CASE-2"}


def test_search_requests_excludes_cancelled_unless_requested():
    requests = []
    make_request(requests, case_reference="CASE-1")
    r2 = make_request(requests, case_reference="CASE-2")
    cancel_request(requests, r2.request_id)
    assert [r.case_reference for r in search_requests(requests)] == ["CASE-1"]
    assert {r.case_reference for r in search_requests(requests, include_cancelled=True)} == {"CASE-1", "CASE-2"}




def test_update_request_changes_only_given_fields():
    requests = []
    r = make_request(requests, case_reference="CASE-1", postcode_area="AB1",
                     urgency=2, referral_source="council")
    update_request(requests, r.request_id, case_reference="CASE-9", urgency=3)
    assert r.case_reference == "CASE-9"
    assert r.urgency == 3
    assert r.postcode_area == "AB1"          
    assert r.referral_source == "council"    


def test_update_request_leaves_verification_unchanged():
    requests = []
    r = make_request(requests)
    verify_request(requests, r.request_id)
    update_request(requests, r.request_id, urgency=1)
    assert r.verification == VerificationStatus.VERIFIED


def test_update_request_blocked_when_cancelled():
    requests = []
    r = make_request(requests)
    cancel_request(requests, r.request_id)
    with pytest.raises(RequestError):
        update_request(requests, r.request_id, urgency=1)


def test_update_request_blocked_when_fulfilled():
    requests = []
    r = make_request(requests)
    r.status = RequestStatus.FULFILLED
    with pytest.raises(RequestError):
        update_request(requests, r.request_id, urgency=1)


def test_update_request_rejects_invalid_urgency():
    requests = []
    r = make_request(requests)
    with pytest.raises(ValidationError):
        update_request(requests, r.request_id, urgency=9)


def test_update_request_unknown_id_raises():
    requests = []
    make_request(requests)
    with pytest.raises(RequestError):
        update_request(requests, "R-999", urgency=1)