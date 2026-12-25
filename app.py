import sqlite3
from flask import Flask, render_template, redirect, url_for, request, flash

app = Flask(__name__)
app.secret_key = "smart-payment-tracker"

DATABASE = "payments.db"

businesses = {
    "dry-fruits": {
        "name": "Dry Fruit Shop",
        "description": "Track daily sales and customer payments."
    },
    "garments": {
        "name": "Garments Business",
        "description": "Manage sales, customer credit and supplier dues."
    },
    "school": {
        "name": "School",
        "description": "Manage student fees and pending payments."
    }
}


def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    connection = get_db()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_type TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            amount REAL NOT NULL,
            paid_amount REAL DEFAULT 0,
            payment_method TEXT,
            transaction_date TEXT
        )
    """)

    connection.commit()
    connection.close()


@app.route("/")
def dashboard():
    return render_template("dashboard.html")


@app.route("/business/<business_type>")
def business_dashboard(business_type):
    business = businesses.get(business_type)

    if not business:
        return redirect(url_for("dashboard"))

    search = request.args.get("search", "").strip()
    connection = get_db()

    transactions = connection.execute("""
        SELECT * FROM transactions
        WHERE business_type = ?
        AND customer_name LIKE ?
        ORDER BY id DESC
    """, (business_type, f"%{search}%")).fetchall()

    totals = connection.execute("""
        SELECT
            COALESCE(SUM(paid_amount), 0) AS received,
            COALESCE(SUM(amount - paid_amount), 0) AS pending,
            COUNT(*) AS count
        FROM transactions
        WHERE business_type = ?
    """, (business_type,)).fetchone()

    connection.close()

    return render_template(
        "business.html",
        business=business,
        business_type=business_type,
        transactions=transactions,
        totals=totals,
        search=search
    )


@app.route("/pending/<business_type>")
def pending_payments(business_type):
    if business_type not in businesses:
        return redirect(url_for("dashboard"))

    connection = get_db()

    pending_records = connection.execute("""
        SELECT *,
        (amount - paid_amount) AS pending_amount
        FROM transactions
        WHERE business_type = ?
        AND amount > paid_amount
        ORDER BY transaction_date ASC
    """, (business_type,)).fetchall()

    connection.close()

    return render_template(
        "pending.html",
        business=businesses[business_type],
        business_type=business_type,
        pending_records=pending_records
    )


@app.route("/add-payment/<business_type>", methods=["POST"])
def add_payment(business_type):
    if business_type not in businesses:
        return redirect(url_for("dashboard"))

    customer_name = request.form.get("customer_name", "").strip()
    amount = request.form.get("amount", type=float)
    paid_amount = request.form.get("paid_amount", type=float)
    payment_method = request.form.get("payment_method")
    transaction_date = request.form.get("transaction_date")

    if (
        not customer_name
        or amount is None
        or paid_amount is None
        or amount <= 0
        or paid_amount < 0
        or paid_amount > amount
        or not transaction_date
        or payment_method not in ["Cash", "UPI", "Online"]
    ):
        flash("Please enter valid payment details.")
        return redirect(url_for(
            "business_dashboard",
            business_type=business_type
        ))

    connection = get_db()

    connection.execute("""
        INSERT INTO transactions
        (business_type, customer_name, amount, paid_amount,
         payment_method, transaction_date)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        business_type,
        customer_name,
        amount,
        paid_amount,
        payment_method,
        transaction_date
    ))

    connection.commit()
    connection.close()

    flash("Payment record added successfully!")

    return redirect(url_for(
        "business_dashboard",
        business_type=business_type
    ))


@app.route("/record-payment/<business_type>/<int:transaction_id>",
           methods=["POST"])
def record_payment(business_type, transaction_id):
    if business_type not in businesses:
        return redirect(url_for("dashboard"))

    additional_payment = request.form.get(
        "additional_payment", type=float
    )
    payment_method = request.form.get("payment_method")
    payment_date = request.form.get("payment_date")

    connection = get_db()

    transaction = connection.execute("""
        SELECT * FROM transactions
        WHERE id = ? AND business_type = ?
    """, (transaction_id, business_type)).fetchone()

    if not transaction:
        connection.close()
        flash("Payment record not found.")
        return redirect(url_for(
            "business_dashboard",
            business_type=business_type
        ))

    pending = transaction["amount"] - transaction["paid_amount"]

    if (
        additional_payment is None
        or additional_payment <= 0
        or additional_payment > pending
        or payment_method not in ["Cash", "UPI", "Online"]
        or not payment_date
    ):
        connection.close()
        flash("Enter a valid additional payment.")
        return redirect(url_for(
            "business_dashboard",
            business_type=business_type
        ))

    connection.execute("""
        UPDATE transactions
        SET paid_amount = paid_amount + ?,
            payment_method = ?,
            transaction_date = ?
        WHERE id = ?
    """, (
        additional_payment,
        payment_method,
        payment_date,
        transaction_id
    ))

    connection.commit()
    connection.close()

    flash("Additional payment recorded successfully!")

    return redirect(url_for(
        "business_dashboard",
        business_type=business_type
    ))


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)