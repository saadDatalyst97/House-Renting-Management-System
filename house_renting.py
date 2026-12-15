"""Core logic for the House Renting Management System.

The business rules (validation, rent/return state transitions) live in the
plain methods below and raise HouseError subclasses on failure. They never
call input() or print(), so the Flask app (app.py), the console menu and the
pytest tests all share exactly the same logic.
"""
import sqlite3

import database as db


# ---------- errors ----------

class HouseError(Exception):
    """Base class for every expected error in the system."""


class ValidationError(HouseError):
    """Invalid input (bad rooms/rent, duplicate ID or location)."""


class NotFoundError(HouseError):
    """No house exists with the given ID."""


class StateError(HouseError):
    """The status change is not allowed (already rented / not rented)."""


# ---------- house ----------

class House:
    def __init__(self, id, city, location, rooms, rent, status):
        self.id = id
        self.city = city
        self.location = location
        self.rooms = rooms
        self.rent = rent
        self.status = status

    @classmethod
    def from_row(cls, row):
        return cls(row["id"], row["city"], row["location"],
                   row["rooms"], row["rent"], row["status"])

    def __repr__(self):
        return (f"House(id={self.id}, city={self.city!r}, location={self.location!r}, "
                f"rooms={self.rooms}, rent={self.rent}, status={self.status!r})")


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _not_found(house_id):
    return NotFoundError(f"House ID {house_id} not found.")


# ---------- system ----------

class HouseRentingSystem:
    def __init__(self, db_path=None, seed=True):
        self.db_path = db_path or db.DEFAULT_DB_PATH
        created = db.init_db(self.db_path)
        if created and seed:
            with db.connect(self.db_path) as conn:
                for sample in db.SAMPLE_HOUSES:
                    db.insert_house(conn, *sample)

    # ----- validation -----

    @staticmethod
    def _validate_details(city, location, rooms, rent):
        """Check the editable fields and return the cleaned city and location."""
        city = (city or "").strip()
        location = (location or "").strip()
        if not city:
            raise ValidationError("City cannot be empty.")
        if not location:
            raise ValidationError("Location cannot be empty.")
        if not _is_int(rooms):
            raise ValidationError("Rooms must be a whole number.")
        if rooms <= 0:
            raise ValidationError("Rooms must be greater than 0.")
        if not _is_int(rent):
            raise ValidationError("Rent must be a whole number.")
        if rent <= 0:
            raise ValidationError("Rent must be greater than 0.")
        return city, location

    # ----- reading -----

    def get_all_houses(self):
        with db.connect(self.db_path) as conn:
            return [House.from_row(r) for r in db.get_all_houses(conn)]

    def get_house(self, house_id):
        """Return the House, or None if the ID does not exist."""
        with db.connect(self.db_path) as conn:
            row = db.get_house(conn, house_id)
        return House.from_row(row) if row else None

    def get_rented_houses(self):
        with db.connect(self.db_path) as conn:
            return [House.from_row(r) for r in db.get_houses_by_status(conn, "Rented")]

    def search_houses(self, value):
        """Digits -> exact ID match. Anything else -> partial city/location match."""
        value = (value or "").strip()
        if not value:
            return []
        if value.isascii() and value.isdigit():
            house = self.get_house(int(value))
            return [house] if house else []
        with db.connect(self.db_path) as conn:
            return [House.from_row(r) for r in db.search_text(conn, value)]

    def search_by_field(self, field, text):
        """Partial match on 'city' or 'location' only."""
        text = (text or "").strip()
        if not text:
            return []
        with db.connect(self.db_path) as conn:
            return [House.from_row(r) for r in db.search_field(conn, field, text)]

    def filter_houses(self, text):
        """Houses whose ID, city or location contains the text (all if empty)."""
        text = (text or "").strip()
        if not text:
            return self.get_all_houses()
        with db.connect(self.db_path) as conn:
            return [House.from_row(r) for r in db.filter_text(conn, text)]

    def get_stats(self):
        with db.connect(self.db_path) as conn:
            return db.count_by_status(conn)

    def get_recent_activities(self, limit=10):
        with db.connect(self.db_path) as conn:
            return db.get_recent_activities(conn, limit)

    # ----- writing -----

    def add_house(self, house_id, city, location, rooms, rent):
        if not _is_int(house_id) or house_id <= 0:
            raise ValidationError("House ID must be a positive whole number.")
        city, location = self._validate_details(city, location, rooms, rent)

        with db.connect(self.db_path) as conn:
            if db.get_house(conn, house_id):
                raise ValidationError("House ID already exists.")
            if db.city_location_exists(conn, city, location):
                raise ValidationError("A house already exists at this location in this city.")
            try:
                db.insert_house(conn, house_id, city, location, rooms, rent)
            except sqlite3.IntegrityError:
                raise ValidationError("Could not add the house: the data is invalid or duplicate.")
            db.log_activity(conn, f"➕ House #{house_id} Added")
        return House(house_id, city, location, rooms, rent, "Available")

    def update_house(self, house_id, city, location, rooms, rent):
        city, location = self._validate_details(city, location, rooms, rent)

        with db.connect(self.db_path) as conn:
            row = db.get_house(conn, house_id)
            if row is None:
                raise _not_found(house_id)
            if db.city_location_exists(conn, city, location, exclude_id=house_id):
                raise ValidationError("A house already exists at this location in this city.")
            db.update_house(conn, house_id, city, location, rooms, rent)
            db.log_activity(conn, f"✏️ House #{house_id} Updated")
        return House(house_id, city, location, rooms, rent, row["status"])

    def delete_house(self, house_id):
        with db.connect(self.db_path) as conn:
            row = db.get_house(conn, house_id)
            if row is None:
                raise _not_found(house_id)
            db.delete_house(conn, house_id)
            db.log_activity(conn, f"🗑️ House #{house_id} Deleted")
        return House.from_row(row)

    def rent_house(self, house_id):
        return self._change_status(
            house_id,
            required="Available",
            new="Rented",
            blocked_message=f"House ID {house_id} is already rented.",
            activity=f"🏠 House #{house_id} Rented",
        )

    def return_house(self, house_id):
        return self._change_status(
            house_id,
            required="Rented",
            new="Available",
            blocked_message=f"House ID {house_id} is not currently rented.",
            activity=f"↩️ House #{house_id} Returned",
        )

    def _change_status(self, house_id, required, new, blocked_message, activity):
        with db.connect(self.db_path) as conn:
            if db.get_house(conn, house_id) is None:
                raise _not_found(house_id)
            if not db.set_status(conn, house_id, new, required):
                raise StateError(blocked_message)
            db.log_activity(conn, activity)
            row = db.get_house(conn, house_id)
        return House.from_row(row)

    # ----- console interface (thin layer: asks for input, calls the methods above) -----

    @staticmethod
    def _print_header():
        print(f"{'ID':<5}{'City':<15}{'Location':<20}{'Rooms':<10}{'Rent':<10}{'Status':<12}")

    @staticmethod
    def _print_house(house):
        print(f"{house.id:<5}{house.city:<15}{house.location:<20}"
              f"{house.rooms:<10}{house.rent:<10}{house.status:<12}")

    def _print_houses(self, houses):
        self._print_header()
        for house in houses:
            self._print_house(house)

    @staticmethod
    def _ask_int(prompt):
        raw = input(prompt).strip()
        try:
            return int(raw)
        except ValueError:
            print("Please enter a valid whole number.")
            return None

    def menu(self):
        actions = {
            "1": self.cli_view_houses,
            "2": self.cli_search_houses,
            "3": self.cli_rent_house,
            "4": self.cli_add_house,
            "5": self.cli_delete_house,
            "6": self.cli_update_house,
            "7": self.cli_view_rented_houses,
            "8": self.cli_return_house,
            "9": self.cli_house_report,
        }
        while True:
            print("\nHouse Renting System")
            print("1. View Houses")
            print("2. Search Houses")
            print("3. Rent House")
            print("4. Add House")
            print("5. Delete House")
            print("6. Update House")
            print("7. View Rented Houses")
            print("8. Return House")
            print("9. House Report")
            print("10. Exit")

            choice = input("Enter your choice: ").strip()
            if choice == "10":
                print("Exiting the program.")
                break
            action = actions.get(choice)
            if action is None:
                print("Invalid choice! Please try again.")
                continue
            try:
                action()
            except HouseError as error:
                print(error)

    def cli_view_houses(self):
        print("\nView Houses")
        print("=" * 75)
        self._print_houses(self.get_all_houses())
        print("=" * 75)

    def cli_search_houses(self):
        print("=" * 18)
        print("Search Houses")
        print("=" * 18)
        print("1. Search by ID")
        print("2. Search by City")
        print("3. Search by Location")
        choice = input("Enter your choice : ").strip()

        if choice == "1":
            house_id = self._ask_int("Enter House ID : ")
            if house_id is None:
                return
            house = self.get_house(house_id)
            results = [house] if house else []
        elif choice == "2":
            results = self.search_by_field("city", input("Enter City : "))
        elif choice == "3":
            results = self.search_by_field("location", input("Enter Location : "))
        else:
            print("Invalid Choice!")
            return

        if results:
            self._print_houses(results)
        else:
            print("No matching house found.")

    def cli_add_house(self):
        house_id = self._ask_int("Enter House ID : ")
        city = input("Enter City : ")
        location = input("Enter Location : ")
        rooms = self._ask_int("Enter Number of Rooms : ")
        rent = self._ask_int("Enter Rent : ")
        if None in (house_id, rooms, rent):
            return
        house = self.add_house(house_id, city, location, rooms, rent)
        print("\nHouse Added Successfully!")
        print("=" * 18)
        self._print_houses([house])

    def cli_update_house(self):
        house_id = self._ask_int("Enter House ID : ")
        if house_id is None:
            return
        house = self.get_house(house_id)
        if house is None:
            print(f"House ID {house_id} not found.")
            return

        print("\nWhat do you want to update?")
        print("1. City")
        print("2. Location")
        print("3. Rooms")
        print("4. Rent")
        print("(Use Rent House / Return House to change the status.)")
        choice = input("Enter your choice : ").strip()

        city, location, rooms, rent = house.city, house.location, house.rooms, house.rent
        if choice == "1":
            city = input("Enter New City : ")
        elif choice == "2":
            location = input("Enter New Location : ")
        elif choice == "3":
            rooms = self._ask_int("Enter New Number of Rooms : ")
            if rooms is None:
                return
        elif choice == "4":
            rent = self._ask_int("Enter New Rent : ")
            if rent is None:
                return
        else:
            print("Invalid Choice!")
            return

        updated = self.update_house(house_id, city, location, rooms, rent)
        print(f"House {updated.id} Updated successfully.")
        print("=" * 18)
        print("Updated House Details")
        print("=" * 18)
        self._print_houses([updated])

    def cli_delete_house(self):
        house_id = self._ask_int("Enter House ID : ")
        if house_id is None:
            return
        self.delete_house(house_id)
        print(f"House ID {house_id} has been deleted successfully.")

    def cli_rent_house(self):
        house_id = self._ask_int("Enter House ID : ")
        if house_id is None:
            return
        self.rent_house(house_id)
        print(f"House ID {house_id} has been rented successfully.")

    def cli_return_house(self):
        house_id = self._ask_int("Enter House ID to return: ")
        if house_id is None:
            return
        self.return_house(house_id)
        print(f"House ID {house_id} has been returned successfully.")

    def cli_view_rented_houses(self):
        print("=" * 18)
        print("Rented Houses")
        print("=" * 18)
        rented = self.get_rented_houses()
        if rented:
            self._print_houses(rented)
        else:
            print("No houses are currently rented.")

    def cli_house_report(self):
        stats = self.get_stats()
        print("=" * 30)
        print("      HOUSE REPORT")
        print("=" * 30)
        print(f"Total Houses      : {stats['total']}")
        print(f"Available Houses  : {stats['available']}")
        print(f"Rented Houses     : {stats['rented']}")
        print("=" * 30)