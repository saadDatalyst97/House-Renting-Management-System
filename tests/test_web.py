"""Tests for the Flask routes (uses the real templates of the project).

Each test swaps the app's system for one on a temporary database.
"""
import pytest

import app as flask_app
from house_renting import HouseRentingSystem


@pytest.fixture
def system(tmp_path, monkeypatch):
    test_system = HouseRentingSystem(db_path=str(tmp_path / "web.db"), seed=False)
    test_system.add_house(1, "Karachi", "Gulshan", 3, 50000)
    test_system.add_house(2, "Lahore", "Gulberg", 2, 40000)
    monkeypatch.setattr(flask_app, "system", test_system)
    return test_system


@pytest.fixture
def client():
    flask_app.app.config["TESTING"] = True
    return flask_app.app.test_client()


def new_house(**overrides):
    data = {"house_id": "10", "city": "Islamabad", "location": "F-7",
            "rooms": "3", "rent": "80000"}
    data.update(overrides)
    return data


# ---------- add house ----------

def test_add_house_success_redirects_and_saves(client, system):
    response = client.post("/add_house", data=new_house())
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/add_success")
    assert system.get_house(10) is not None


@pytest.mark.parametrize("bad", [
    {"rooms": "0"}, {"rooms": "-2"}, {"rent": "0"}, {"rent": "-100"},
    {"house_id": "1"},                                  # duplicate ID
    {"city": "karachi", "location": "GULSHAN"},         # duplicate city + location
    {"rooms": "abc"}, {"rent": ""}, {"house_id": "x"},  # not numbers
])
def test_add_house_rejects_bad_input_and_saves_nothing(client, system, bad):
    response = client.post("/add_house", data=new_house(**bad))
    assert response.status_code == 200          # form shown again, not a redirect
    assert len(system.get_all_houses()) == 2


# ---------- rent / return ----------

def test_rent_house_flow(client, system):
    response = client.post("/rent_house_details", data={"house_id": "1"})
    assert response.status_code == 302
    assert system.get_house(1).status == "Rented"


def test_rent_already_rented_house_is_rejected(client, system):
    system.rent_house(1)
    response = client.post("/rent_house_details", data={"house_id": "1"})
    assert response.status_code == 200
    assert system.get_house(1).status == "Rented"


def test_return_house_flow(client, system):
    system.rent_house(2)
    response = client.post("/return_house_details", data={"house_id": "2"})
    assert response.status_code == 302
    assert system.get_house(2).status == "Available"


def test_return_available_house_is_rejected(client, system):
    response = client.post("/return_house_details", data={"house_id": "2"})
    assert response.status_code == 200
    assert system.get_house(2).status == "Available"


# ---------- update / delete ----------

def test_update_house_success(client, system):
    response = client.post("/update_house_details", data={
        "house_id": "1", "city": "Karachi", "location": "Gulshan",
        "rooms": "5", "rent": "65000"})
    assert response.status_code == 302
    assert system.get_house(1).rooms == 5


@pytest.mark.parametrize("bad", [{"rooms": "0"}, {"rent": "-1"}, {"rooms": "abc"},
                                 {"city": "Lahore", "location": "Gulberg"}])
def test_update_house_rejects_bad_input(client, system, bad):
    data = {"house_id": "1", "city": "Karachi", "location": "Gulshan",
            "rooms": "5", "rent": "65000"}
    data.update(bad)
    response = client.post("/update_house_details", data=data)
    assert response.status_code == 200
    assert system.get_house(1).rooms == 3          # unchanged


def test_delete_house_flow(client, system):
    response = client.post("/delete_house_details", data={"house_id": "2"})
    assert response.status_code == 302
    assert system.get_house(2) is None


# ---------- pages that must not crash on bad input ----------

@pytest.mark.parametrize("url", [
    "/rent_house_details?search_value=abc",
    "/return_house_details?house_id=",
    "/update_house_details?house_id=abc",
    "/delete_house_details?house_id=abc",
    "/search_house_result",
    "/search_house_result?search_value=karachi",
    "/view_houses?search=gul",
    "/check_house_id?house_id=abc",
    "/dashboard",
    "/view_rented_houses",
])
def test_pages_do_not_crash(client, system, url):
    assert client.get(url).status_code == 200


def test_check_house_id_endpoint(client, system):
    assert client.get("/check_house_id?house_id=1").get_json() == {"exists": True}
    assert client.get("/check_house_id?house_id=99").get_json() == {"exists": False}
    assert client.get("/check_house_id?house_id=abc").get_json() == {"exists": False}