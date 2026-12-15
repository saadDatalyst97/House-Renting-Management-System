import os

# import flask
from flask import Flask, render_template, request, redirect, send_file

# import matplotlib (Agg = draw charts to files, no GUI window needed)
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# import playwright
from playwright.sync_api import sync_playwright

# import HouseRentingSystem class from house_renting.py
from house_renting import HouseRentingSystem, HouseError, NotFoundError

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
system = HouseRentingSystem()


def parse_int(value):
    """Turn form/query text into an int, or None if it is not a whole number."""
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/dashboard")
def dashboard():

    stats = system.get_stats()

    return render_template(
        "dashboard.html",
        total=stats["total"],
        available=stats["available"],
        rented=stats["rented"],
        activities=system.get_recent_activities(10)
    )


@app.route("/view_houses")
def view_houses():

    search = request.args.get("search", "").strip()

    return render_template(
        "view_houses.html",
        houses=system.filter_houses(search),
        search=search
    )


@app.route("/add_house", methods=["GET", "POST"])
def add_house():

    if request.method == "POST":

        house_id = parse_int(request.form.get("house_id"))
        rooms = parse_int(request.form.get("rooms"))
        rent = parse_int(request.form.get("rent"))

        if None in (house_id, rooms, rent):
            return render_template(
                "add_house.html",
                error="House ID, rooms and rent must be whole numbers."
            )

        # Validation (rooms, rent, duplicates) happens inside system.add_house
        try:
            system.add_house(
                house_id,
                request.form.get("city", ""),
                request.form.get("location", ""),
                rooms,
                rent
            )
        except HouseError as error:
            return render_template("add_house.html", error=str(error))

        # Successful addition
        return redirect("/add_success")

    return render_template("add_house.html")


# CHECKING ID ALREADY EXISTS
@app.route("/check_house_id")
def check_house_id():

    house_id = parse_int(request.args.get("house_id"))

    if house_id is None:
        return {"exists": False}

    return {"exists": system.get_house(house_id) is not None}


@app.route("/add_success", methods=["GET"])
def add_success():
    return render_template("add_success.html")


@app.route("/update_house")
def update_house():
    return render_template("update_house.html")


@app.route("/update_house_details", methods=["GET", "POST"])
def update_house_details():

    if request.method == "GET":

        house_id = parse_int(request.args.get("house_id"))

        if house_id is None:
            return render_template(
                "update_house_details.html",
                house=None,
                error="Please enter a valid House ID."
            )

        house = system.get_house(house_id)

        if house is None:
            return render_template(
                "update_house_details.html",
                house=None,
                error="No house found with the specified ID."
            )

        return render_template(
            "update_house_details.html",
            house=house,
            error=None
        )

    if request.method == "POST":

        house_id = parse_int(request.form.get("house_id"))
        rooms = parse_int(request.form.get("rooms"))
        rent = parse_int(request.form.get("rent"))

        house = system.get_house(house_id) if house_id is not None else None

        if house is None:
            return render_template(
                "update_house_details.html",
                house=None,
                error="No house found with the specified ID."
            )

        if rooms is None or rent is None:
            return render_template(
                "update_house_details.html",
                house=house,
                error="Rooms and rent must be whole numbers."
            )

        try:
            system.update_house(
                house_id,
                request.form.get("city", ""),
                request.form.get("location", ""),
                rooms,
                rent
            )
        except NotFoundError:
            return render_template(
                "update_house_details.html",
                house=None,
                error="No house found with the specified ID."
            )
        except HouseError as error:
            return render_template(
                "update_house_details.html",
                house=house,
                error=str(error)
            )

        return redirect("/update_success")


@app.route("/update_success", methods=["GET"])
def update_success():
    return render_template("update_success.html")


@app.route("/delete_house")
def delete_house():
    return render_template("delete_house.html")


@app.route("/delete_house_details", methods=["GET", "POST"])
def delete_house_details():

    if request.method == "GET":

        house_id = parse_int(request.args.get("house_id"))

        if house_id is None:
            return render_template(
                "delete_house_details.html",
                house=None,
                error="Please enter a valid House ID."
            )

        house = system.get_house(house_id)

        if house is None:
            return render_template(
                "delete_house_details.html",
                house=None,
                error="No house found with the specified ID."
            )

        return render_template(
            "delete_house_details.html",
            house=house,
            error=None
        )

    if request.method == "POST":

        house_id = parse_int(request.form.get("house_id"))

        try:
            if house_id is None:
                raise NotFoundError("No house found with the specified ID.")
            system.delete_house(house_id)
        except HouseError:
            # ID not found
            return render_template(
                "delete_house_details.html",
                house=None,
                error="No house found with the specified ID."
            )

        return redirect("/delete_success")


@app.route("/delete_success")
def delete_success():
    return render_template("delete_success.html")


@app.route("/rent_house")
def rent_house():
    return render_template("rent_house.html")


@app.route("/rent_house_details", methods=["GET", "POST"])
def rent_house_details():

    if request.method == "GET":

        raw_value = request.args.get("search_value", "").strip()
        house_id = parse_int(raw_value)

        if house_id is None:
            return render_template(
                "rent_house_details.html",
                houses=[],
                house_id=raw_value,
                message="Please enter a valid House ID."
            )

        house = system.get_house(house_id)

        if house is not None:
            return render_template(
                "rent_house_details.html",
                houses=[house],
                house_id=house_id
            )

        return render_template(
            "rent_house_details.html",
            houses=[],
            house_id=house_id,
            message=f"House ID {house_id} not found."
        )

    if request.method == "POST":

        raw_value = request.form.get("house_id", "")
        house_id = parse_int(raw_value)

        try:
            if house_id is None:
                raise NotFoundError("Please enter a valid House ID.")
            system.rent_house(house_id)
        except HouseError as error:
            return render_template(
                "rent_house_details.html",
                houses=[],
                house_id=raw_value if house_id is None else house_id,
                message=str(error)
            )

        return redirect("/rent_success")


@app.route("/rent_success", methods=["GET"])
def rent_success():
    return render_template("rent_success.html")


@app.route("/return_house")
def return_house():
    return render_template("return_house.html")


@app.route("/return_house_details", methods=["GET", "POST"])
def return_house_details():

    if request.method == "GET":

        raw_value = request.args.get("house_id", "").strip()
        house_id = parse_int(raw_value)

        if house_id is None:
            return render_template(
                "return_house_details.html",
                houses=[],
                house_id=raw_value,
                message="Please enter a valid House ID."
            )

        house = system.get_house(house_id)

        if house is None:
            return render_template(
                "return_house_details.html",
                houses=[],
                house_id=house_id,
                message="No house found with the specified ID."
            )

        if house.status.lower() == "rented":
            return render_template(
                "return_house_details.html",
                houses=[house],
                house_id=house_id,
                message=""
            )

        return render_template(
            "return_house_details.html",
            houses=[],
            house_id=house_id,
            message=f"House ID {house_id} is not currently rented."
        )

    if request.method == "POST":

        raw_value = request.form.get("house_id", "")
        house_id = parse_int(raw_value)

        try:
            if house_id is None:
                raise NotFoundError("Please enter a valid House ID.")
            system.return_house(house_id)
        except HouseError as error:
            return render_template(
                "return_house_details.html",
                houses=[],
                house_id=raw_value if house_id is None else house_id,
                message=str(error)
            )

        return redirect("/return_success")


@app.route("/return_success")
def return_success():
    return render_template("return_success.html")


@app.route("/view_rented_houses")
def view_rented_houses():

    return render_template(
        "view_rented_houses.html",
        houses=system.get_rented_houses()
    )


@app.route("/search_house")
def search_house():
    return render_template("search_house.html")


@app.route("/search_house_result", methods=["GET"])
def search_house_details():

    search_value = request.args.get("search_value", "").strip()

    # Digits = search by ID, otherwise search by City OR Location
    houses = system.search_houses(search_value)

    return render_template(
        "search_house_result.html",
        houses=houses
    )


@app.route("/generate_report")
def report():

    stats = system.get_stats()

    generate_pie_chart(stats["available"], stats["rented"])

    return render_template(
        "generate_report.html",
        total=stats["total"],
        available=stats["available"],
        rented=stats["rented"]
    )


def generate_pie_chart(available, rented):

    if available == 0 and rented == 0:
        sizes = [1]
        labels = ["No Houses"]
        colors = ["#cccccc"]
    else:
        sizes = [available, rented]
        labels = ["Available Houses", "Rented Houses"]
        colors = ["#F3D8A5", "#E49A53"]

    plt.figure(figsize=(5, 5))

    plt.pie(
        sizes,
        labels=labels,
        colors=colors,
        autopct="%1.1f%%",
        startangle=90,
        wedgeprops={"edgecolor": "white"}
    )

    plt.title("House Renting Breakdown")

    path = os.path.join(BASE_DIR, "static", "pie_chart.png")
    plt.savefig(path, transparent=True, bbox_inches="tight")
    plt.close()


# PDF REPORT
@app.route("/generate_report_pdf")
def generate_report_pdf():

    file_path = os.path.join(BASE_DIR, "static", "house_report.pdf")

    with sync_playwright() as p:

        browser = p.chromium.launch()

        page = browser.new_page(
            viewport={
                "width": 1200,
                "height": 800
            }
        )

        # Generate Report page open karo
        page.goto(
            "http://127.0.0.1:5000/generate_report",
            wait_until="networkidle"
        )

        # PDF button hide karo
        page.locator(".pdf-btn").evaluate(
            "element => element.style.display = 'none'"
        )

        # Sidebar hide karo
        page.locator(".sidebar").evaluate(
            "element => element.style.display = 'none'"
        )

        # PDF create karo
        page.pdf(
            path=file_path,
            format="A4",
            print_background=True,
            margin={
                "top": "0",
                "right": "0",
                "bottom": "0",
                "left": "0"
            }
        )

        browser.close()

    return send_file(
        file_path,
        as_attachment=True,
        download_name="House_Renting_Report.pdf"
    )


if __name__ == "__main__":
    app.run(debug=True)