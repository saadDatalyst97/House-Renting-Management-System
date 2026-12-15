"""Automated tests for the House Renting Management System logic.

Every test uses its own temporary SQLite database, so the real houses.db
is never touched.
"""
import pytest

from house_renting import (
    HouseRentingSystem,
    NotFoundError,
    StateError,
    ValidationError,
)


@pytest.fixture
def system(tmp_path):
    """Empty system on a fresh temporary database."""
    return HouseRentingSystem(db_path=str(tmp_path / "test.db"), seed=False)


@pytest.fixture
def filled(system):
    """System with three houses: 1 and 2 available, 3 in another city."""
    system.add_house(1, "Karachi", "Gulshan", 3, 50000)
    system.add_house(2, "Karachi", "Clifton", 4, 90000)
    system.add_house(3, "Lahore", "Gulberg", 2, 40000)
    return system


# ---------- Input validation ----------

@pytest.mark.parametrize("rooms", [0, -1, -10])
def test_add_rejects_zero_or_negative_rooms(system, rooms):
    with pytest.raises(ValidationError, match="Rooms must be greater than 0"):
        system.add_house(1, "Karachi", "Gulshan", rooms, 50000)
    assert system.get_all_houses() == []


@pytest.mark.parametrize("rent", [0, -1, -5000])
def test_add_rejects_zero_or_negative_rent(system, rent):
    with pytest.raises(ValidationError, match="Rent must be greater than 0"):
        system.add_house(1, "Karachi", "Gulshan", 3, rent)
    assert system.get_all_houses() == []


def test_add_rejects_empty_city_or_location(system):
    with pytest.raises(ValidationError):
        system.add_house(1, "   ", "Gulshan", 3, 50000)
    with pytest.raises(ValidationError):
        system.add_house(1, "Karachi", "", 3, 50000)


def test_add_rejects_non_integer_numbers(system):
    with pytest.raises(ValidationError):
        system.add_house(1, "Karachi", "Gulshan", "3", 50000)
    with pytest.raises(ValidationError):
        system.add_house(1, "Karachi", "Gulshan", 3, 1500.5)


def test_add_valid_house_is_available_and_saved(system):
    house = system.add_house(1, "Karachi", "Gulshan", 3, 50000)
    assert house.status == "Available"
    saved = system.get_house(1)
    assert (saved.city, saved.location, saved.rooms, saved.rent) == ("Karachi", "Gulshan", 3, 50000)


def test_update_rejects_invalid_rooms_and_rent(filled):
    with pytest.raises(ValidationError, match="Rooms must be greater than 0"):
        filled.update_house(1, "Karachi", "Gulshan", 0, 50000)
    with pytest.raises(ValidationError, match="Rent must be greater than 0"):
        filled.update_house(1, "Karachi", "Gulshan", 3, -1)
    # nothing changed
    house = filled.get_house(1)
    assert (house.rooms, house.rent) == (3, 50000)


# ---------- Duplicate prevention ----------

def test_add_rejects_duplicate_house_id(filled):
    with pytest.raises(ValidationError, match="House ID already exists"):
        filled.add_house(1, "Islamabad", "F-7", 2, 70000)
    assert len(filled.get_all_houses()) == 3


def test_add_rejects_duplicate_city_and_location_ignoring_case(filled):
    with pytest.raises(ValidationError, match="already exists at this location"):
        filled.add_house(10, "karachi", "GULSHAN", 2, 30000)
    assert len(filled.get_all_houses()) == 3


def test_same_location_name_in_different_city_is_allowed(filled):
    filled.add_house(10, "Lahore", "Gulshan", 2, 30000)
    assert filled.get_house(10) is not None


def test_update_cannot_create_duplicate_city_and_location(filled):
    with pytest.raises(ValidationError, match="already exists at this location"):
        filled.update_house(2, "Karachi", "Gulshan", 4, 90000)
    assert filled.get_house(2).location == "Clifton"


def test_update_house_keeping_its_own_location_is_allowed(filled):
    updated = filled.update_house(1, "Karachi", "Gulshan", 5, 65000)
    assert (updated.rooms, updated.rent) == (5, 65000)
    assert filled.get_house(1).rent == 65000


def test_update_keeps_status(filled):
    filled.rent_house(1)
    filled.update_house(1, "Karachi", "Gulshan", 5, 65000)
    assert filled.get_house(1).status == "Rented"


# ---------- State transitions ----------

def test_rent_available_house_marks_it_rented(filled):
    house = filled.rent_house(1)
    assert house.status == "Rented"
    assert filled.get_house(1).status == "Rented"


def test_cannot_rent_an_already_rented_house(filled):
    filled.rent_house(1)
    with pytest.raises(StateError, match="already rented"):
        filled.rent_house(1)
    assert filled.get_house(1).status == "Rented"


def test_return_rented_house_marks_it_available(filled):
    filled.rent_house(1)
    house = filled.return_house(1)
    assert house.status == "Available"
    assert filled.get_house(1).status == "Available"


def test_cannot_return_a_house_that_is_already_available(filled):
    with pytest.raises(StateError, match="not currently rented"):
        filled.return_house(1)
    assert filled.get_house(1).status == "Available"


def test_rent_and_return_unknown_house_raise_not_found(filled):
    with pytest.raises(NotFoundError):
        filled.rent_house(999)
    with pytest.raises(NotFoundError):
        filled.return_house(999)


def test_rent_return_rent_again_works(filled):
    filled.rent_house(2)
    filled.return_house(2)
    assert filled.rent_house(2).status == "Rented"


# ---------- Delete ----------

def test_delete_removes_house(filled):
    deleted = filled.delete_house(3)
    assert deleted.id == 3
    assert filled.get_house(3) is None
    assert len(filled.get_all_houses()) == 2


def test_delete_unknown_house_raises_not_found(filled):
    with pytest.raises(NotFoundError):
        filled.delete_house(999)


# ---------- Search ----------

def test_search_by_id_is_exact(filled):
    assert [h.id for h in filled.search_houses("2")] == [2]
    assert filled.search_houses("99") == []


def test_search_by_city_is_partial_and_case_insensitive(filled):
    assert [h.id for h in filled.search_houses("karach")] == [1, 2]
    assert [h.id for h in filled.search_houses("LAHORE")] == [3]


def test_search_by_location(filled):
    assert [h.id for h in filled.search_houses("clifton")] == [2]


def test_search_with_no_match_or_empty_text_returns_empty_list(filled):
    assert filled.search_houses("Paris") == []
    assert filled.search_houses("   ") == []


def test_search_by_field_only_looks_at_that_field(filled):
    assert [h.id for h in filled.search_by_field("city", "lahore")] == [3]
    assert filled.search_by_field("location", "lahore") == []


def test_filter_houses_matches_id_city_or_location(filled):
    assert [h.id for h in filled.filter_houses("gul")] == [1, 3]   # Gulshan, Gulberg
    assert [h.id for h in filled.filter_houses("3")] == [3]
    assert len(filled.filter_houses("")) == 3


def test_search_treats_percent_sign_as_plain_text(filled):
    assert filled.search_houses("%") == []


# ---------- Dashboard numbers ----------

def test_stats_count_available_and_rented(filled):
    assert filled.get_stats() == {"total": 3, "available": 3, "rented": 0}
    filled.rent_house(1)
    filled.rent_house(2)
    assert filled.get_stats() == {"total": 3, "available": 1, "rented": 2}


def test_stats_on_empty_system(system):
    assert system.get_stats() == {"total": 0, "available": 0, "rented": 0}


def test_get_rented_houses_lists_only_rented(filled):
    filled.rent_house(3)
    assert [h.id for h in filled.get_rented_houses()] == [3]


def test_recent_activities_newest_first_and_limited(filled):
    filled.rent_house(1)
    filled.return_house(1)
    activities = filled.get_recent_activities(limit=2)
    assert len(activities) == 2
    assert "Returned" in activities[0]
    assert "Rented" in activities[1]


def test_failed_actions_are_not_logged(filled):
    before = filled.get_recent_activities(limit=50)
    with pytest.raises(StateError):
        filled.return_house(1)
    assert filled.get_recent_activities(limit=50) == before


# ---------- Persistence (the reason for SQLite) ----------

def test_data_survives_restart(tmp_path):
    path = str(tmp_path / "persist.db")
    first = HouseRentingSystem(db_path=path, seed=False)
    first.add_house(1, "Karachi", "Gulshan", 3, 50000)
    first.rent_house(1)

    second = HouseRentingSystem(db_path=path, seed=False)  # "restart"
    house = second.get_house(1)
    assert house is not None and house.status == "Rented"
    assert len(second.get_recent_activities()) == 2


def test_new_database_gets_sample_houses_only_once(tmp_path):
    path = str(tmp_path / "seed.db")
    first = HouseRentingSystem(db_path=path)             # seed=True, new file
    assert len(first.get_all_houses()) == 4

    for house in first.get_all_houses():
        first.delete_house(house.id)

    second = HouseRentingSystem(db_path=path)            # existing file: no re-seed
    assert second.get_all_houses() == []