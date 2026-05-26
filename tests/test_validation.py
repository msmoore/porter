import pytest
from pydantic import ValidationError

from porter.app import ServiceUpdate


def test_kind_must_be_one_of_the_six():
    with pytest.raises(ValidationError):
        ServiceUpdate(kind="bogus")


def test_each_valid_kind_accepted():
    for kind in ("web", "research", "model", "api", "datastore", "tool"):
        assert ServiceUpdate(kind=kind).kind == kind


def test_kind_none_allowed():
    assert ServiceUpdate(kind=None).kind is None


def test_max_length_name():
    ServiceUpdate(name="x" * 120)  # at limit, OK
    with pytest.raises(ValidationError):
        ServiceUpdate(name="x" * 121)


def test_max_length_description():
    ServiceUpdate(description="x" * 400)
    with pytest.raises(ValidationError):
        ServiceUpdate(description="x" * 401)


def test_max_length_stack():
    ServiceUpdate(stack="x" * 80)
    with pytest.raises(ValidationError):
        ServiceUpdate(stack="x" * 81)


def test_partial_update_strips_none():
    dumped = ServiceUpdate(name="A").model_dump(exclude_none=True)
    assert dumped == {"name": "A"}


def test_empty_update_strips_to_empty_dict():
    assert ServiceUpdate().model_dump(exclude_none=True) == {}
