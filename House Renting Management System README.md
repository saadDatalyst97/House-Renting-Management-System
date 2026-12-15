# House Renting Management System 🏠

## 📌 Project Overview
A House Renting Management System developed in Python with a dual-interface architecture: it runs as a console application or as a full web application using Flask. Data is stored in a **SQLite database**, so houses and activity history survive restarts. The system lets users manage rental properties, track availability and generate analytical reports.

## 🚀 Key Features & Functionality
- **Dual Interface:** Run via command line (`main.py`) or as a web interface (`app.py`). Both use the same logic and the same database.
- **Property Management:** Add, update, delete, and search houses by ID, City, or Location.
- **Rental Operations:** Rent and return houses; status changes between 'Available' and 'Rented' only through valid transitions.
- **Dashboard & Analytics:** Dashboard showing available vs. rented statistics and recent activity (stored in the database).
- **Automated Reporting:** Generates a dynamic Pie Chart and exports the report as a PDF.

## 🗄️ Database Design
The schema is defined in `schema.sql` and all SQL queries live in `database.py`:
- `houses` table with `CHECK` constraints (rooms > 0, rent > 0, status only `Available` or `Rented`) and a case-insensitive unique index on city + location.
- `activities` table for the dashboard's recent activity.
- Rent and return use a single atomic `UPDATE ... WHERE status = ...`, so a house can never be rented twice.
- The database file (`houses.db`) is created automatically on first run, with 4 sample houses.

## 🧪 Software Quality Assurance (SQA) & Testing Approach
Business rules live in `house_renting.py` (no `input()`/`print()` inside), so they are tested directly with **pytest** on a temporary database (the real `houses.db` is never touched).

**Automated tests (`tests/`)**
- **Input Validation:** rejects zero/negative Rooms and Rent, empty City/Location and non-numeric values (add and update).
- **Duplicate Prevention:** rejects duplicate House IDs and identical City/Location combinations (case-insensitive), including when updating a house.
- **State Transition Testing:** a rented house cannot be rented again; an available house cannot be returned; unknown IDs are handled.
- **Search, Stats & Persistence:** ID/City/Location search, dashboard counts, and data surviving a restart.
- **Web Routes (Flask test client):** add/rent/return/update/delete flows, bad form input, and invalid URLs that must not crash.

**Manual testing**
- **Report Generation:** PDF export checked manually, ensuring the Playwright script hides the sidebar and web UI buttons before rendering the final PDF.

## 🛠️ Tech Stack
- **Backend:** Python, Flask
- **Database:** SQLite (`sqlite3`)
- **Design:** Object-Oriented Programming (House & HouseRentingSystem classes)
- **Frontend:** HTML, CSS
- **Charts & PDF Export:** Matplotlib (Pie Chart), Playwright (PDF)
- **Testing:** pytest

## ▶️ How to Run
```bash
pip install -r requirements.txt
playwright install chromium     # needed only for PDF export

python app.py                   # web app  -> http://127.0.0.1:5000
python main.py                  # console app
python -m pytest                # run all tests
```

## 📂 Project Structure
```text
house-renting-management-system/
│
├── static/                # CSS, Images, and generated charts (pie_chart.png)
├── templates/             # HTML templates (index, dashboard, add_house, etc.)
├── tests/
│   ├── test_house_renting.py   # logic tests (validation, duplicates, rent/return, search)
│   └── test_web.py             # Flask route tests
├── app.py                 # Flask web application, routing, and PDF generation
├── house_renting.py       # Core logic (House & HouseRentingSystem classes) + console menu
├── database.py            # SQLite connection and all SQL queries
├── schema.sql             # Table definitions
├── main.py                # Console-based menu execution file
├── pytest.ini             # pytest settings
├── requirements.txt       # Project dependencies
└── README.md              # Project documentation
```