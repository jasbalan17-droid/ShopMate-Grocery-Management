from sqlalchemy import inspect, text
import os
import secrets
from datetime import date, datetime, timedelta


from dotenv import load_dotenv
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user
)

from werkzeug.security import generate_password_hash, check_password_hash

# ---------------- APP CONFIGURATION ----------------



load_dotenv()

app = Flask(__name__)
database_url = os.environ.get("DATABASE_URL")

if database_url:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://", "postgresql://", 1
        )
else:
    database_url = "sqlite:///shopmate.db"

app.config["SQLALCHEMY_DATABASE_URI"] = database_url

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY",
    "shopmate-development-key"
)

if database_url.startswith("sqlite"):
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "connect_args": {"check_same_thread": False}
    }

db = SQLAlchemy(app)
# ---------------- LOGIN CONFIGURATION ----------------

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access ShopMate."
# ---------------- USER DATABASE ----------------

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# ---------------- PRODUCT DATABASE ----------------

class Product(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)
    
    barcode = db.Column(db.String(50), unique=True, nullable=True)

    category = db.Column(db.String(50))

    price = db.Column(db.Float, nullable=False)

    gst_rate = db.Column(db.Float, nullable=False, default=0)

    stock = db.Column(db.Integer, nullable=False)

    min_stock = db.Column(db.Integer, default=5)

    received_date = db.Column(db.Date, default=date.today)

    expiry_date = db.Column(db.Date, nullable=True)

    @property
    def status(self):

        if not self.expiry_date:
            return "No expiry date"

        days_left = (self.expiry_date - date.today()).days

        if days_left < 0:
            return "Expired"

        elif days_left <= 2:
            return "Sell soon"

        else:
            return "Fresh"

# ---------------- BILL DATABASE ----------------
# ---------------- SUPPLIER MODEL ----------------

class Supplier(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(100))
    address = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.now)

class PurchaseOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(
        db.Integer,
        db.ForeignKey("supplier.id"),
        nullable=False
    )
    order_date = db.Column(db.DateTime, default=datetime.now)
    total_amount = db.Column(db.Float, default=0)
    status = db.Column(db.String(20), default="Pending")

    supplier = db.relationship("Supplier")


class PurchaseOrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_order.id"),
        nullable=False
    )
    product_id = db.Column(
        db.Integer,
        db.ForeignKey("product.id"),
        nullable=False
    )
    quantity = db.Column(db.Integer, nullable=False)
    purchase_price = db.Column(db.Float, nullable=False)

    order = db.relationship(
        "PurchaseOrder",
        backref="items"
    )
    product = db.relationship("Product")


# ---------------- EXPENSE MODEL ----------------

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    expense_date = db.Column(db.Date, default=date.today)
    notes = db.Column(db.String(200))


# ---------------- SALE MODEL ----------------

class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.now)
    total = db.Column(db.Float, nullable=False, default=0)
    customer_name = db.Column(db.String(100), nullable=True)
    customer_phone = db.Column(db.String(15), nullable=True)

    items = db.relationship(
        "SaleItem",
        backref="sale",
        cascade="all, delete-orphan"
    )


class SaleItem(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    sale_id = db.Column(
        db.Integer,
        db.ForeignKey("sale.id"),
        nullable=False
    )

    product_id = db.Column(db.Integer)

    product_name = db.Column(db.String(100), nullable=False)

    unit_price = db.Column(db.Float, nullable=False)

    quantity = db.Column(db.Integer, nullable=False)

    subtotal = db.Column(db.Float, nullable=False)

    gst_rate = db.Column(db.Float, nullable=False, default=0)

    gst_amount = db.Column(db.Float, nullable=False, default=0)
# ---------------- ADMIN ACCOUNT SETUP ----------------

@app.route("/setup", methods=["GET", "POST"])
def setup():

    # Allow setup only when no account exists
    if User.query.first():
        return redirect(url_for("login"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or len(password) < 8:
            flash("Enter a username and password with at least 8 characters.")
            return render_template("setup.html")

        user = User(username=username)
        user.set_password(password)

        db.session.add(user)
        db.session.commit()

        flash("Admin account created! Please log in.")
        return redirect(url_for("login"))

    return render_template("setup.html")
# ---------------- TEMPORARY PASSWORD RESET ----------------

@app.route("/temporary-password-reset", methods=["GET", "POST"])
def temporary_password_reset():

    reset_token = os.environ.get("ADMIN_RESET_TOKEN")

    if not reset_token:
        return "Password reset is not enabled.", 403

    if request.method == "POST":

        entered_token = request.form.get("token", "")

        if not secrets.compare_digest(entered_token, reset_token):
            return "Invalid reset token.", 403

        username = request.form.get("username", "").strip()
        new_password = request.form.get("password", "")

        if len(new_password) < 8:
            return "Password must contain at least 8 characters.", 400

        user = User.query.filter_by(username=username).first()

        if not user:
            usernames = User.query.with_entities(User.username).all()
            return "Usernames in Render:\n" + "\n".join(
                username[0] for username in usernames
            ), 404

        user.set_password(new_password)
        db.session.commit()

        return "Password updated successfully! You can now log in."

    return """
    <h2>ShopMate Admin Password Reset</h2>
    <form method="POST">
        <p>Username:</p>
        <input name="username" required>
        <p>Reset token:</p>
        <input name="token" required>
        <p>New password:</p>
        <input name="password" type="password" minlength="8" required>
        <br><br>
        <button type="submit">Reset Password</button>
    </form>
    """

# ---------------- LOGIN ROUTE ----------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            login_user(user)
            flash("Login successful!")
            return redirect(url_for("dashboard"))

        flash("Invalid username or password.")

    return render_template("login.html")


# ---------------- LOGOUT ROUTE ----------------

@app.route("/logout")
@login_required
def logout():

    logout_user()
    flash("You have logged out successfully.")

    return redirect(url_for("login"))
# ---------------- LOGIN PROTECTION ----------------

@app.before_request
def require_login():

    allowed_pages = [
    "login",
    "setup",
    "static",
    "temporary_password_reset"
    ]

    if request.endpoint not in allowed_pages:
        if not current_user.is_authenticated:
            return redirect(url_for("login"))



# ---------------- DASHBOARD ----------------

@app.route("/")
def home():
    return render_template("home.html")



@app.route("/dashboard")
def dashboard():

    items = Product.query.all()

    total_products = len(items)

    low_stock = [
        p for p in items
        if p.stock <= p.min_stock
    ]

    restock_suggestions = []

    for product in low_stock:
        suggested_quantity = max(
            (product.min_stock * 2) - product.stock,
            product.min_stock
        )

        restock_suggestions.append({
            "product": product,
            "suggested_quantity": suggested_quantity
        })

    expired = [
        p for p in items
        if p.status == "Expired"
    ]

    sell_soon = [
        p for p in items
        if p.status == "Sell soon"
    ]

    return render_template(
        "dashboard.html",
        total_products=total_products,
        low_stock=low_stock,
        restock_suggestions=restock_suggestions,
        expired=expired,
        sell_soon=sell_soon
    )



# ---------------- VIEW PRODUCTS ----------------

@app.route("/products")
def products():

    items = Product.query.order_by(Product.name).all()

    return render_template(
        "products.html",
        products=items
    )

# ---------------- ADD PRODUCT ----------------


@app.route("/products/add", methods=["GET", "POST"])
def add_product():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        barcode = request.form.get("barcode", "").strip() or None
        category = request.form.get("category", "").strip()
        expiry_raw = request.form.get("expiry_date", "").strip()

        try:
            price = float(request.form.get("price", ""))
            gst_rate = float(request.form.get("gst_rate", "0"))
            stock = int(request.form.get("stock", ""))
            min_stock = int(request.form.get("min_stock") or 5)

            expiry = (
                datetime.strptime(expiry_raw, "%Y-%m-%d").date()
                if expiry_raw else None
            )

        except ValueError:
            flash("Please enter valid product details.")
            return render_template("add_product.html")

        if (
            not name or price <= 0 or
            gst_rate < 0 or gst_rate > 100 or
            stock < 0 or min_stock < 0
        ):
            flash("Enter valid product details and GST rate.")
            return render_template("add_product.html")

        if barcode and Product.query.filter_by(barcode=barcode).first():
            flash("This barcode already belongs to another product.")
            return render_template("add_product.html")

        product = Product(
            name=name,
            barcode=barcode,
            category=category,
            price=price,
            gst_rate=gst_rate,
            stock=stock,
            min_stock=min_stock,
            expiry_date=expiry
        )

        db.session.add(product)
        db.session.commit()

        flash("Product added successfully!")
        return redirect(url_for("products"))

    return render_template("add_product.html")


# ---------------- EDIT PRODUCT ----------------


# ---------------- EDIT PRODUCT ----------------


@app.route("/products/edit/<int:product_id>", methods=["GET", "POST"])
def edit_product(product_id):

    product = db.get_or_404(Product, product_id)

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        barcode = request.form.get("barcode", "").strip() or None
        category = request.form.get("category", "").strip()
        expiry_raw = request.form.get("expiry_date", "").strip()

        try:
            price = float(request.form.get("price", ""))
            gst_rate = float(request.form.get("gst_rate", "0"))
            stock = int(request.form.get("stock", ""))
            min_stock = int(request.form.get("min_stock") or 5)

            expiry = (
                datetime.strptime(expiry_raw, "%Y-%m-%d").date()
                if expiry_raw else None
            )

        except ValueError:
            flash("Please enter valid product details.")
            return render_template(
                "edit_product.html",
                product=product
            )

        if (
            not name or price <= 0 or
            gst_rate < 0 or gst_rate > 100 or
            stock < 0 or min_stock < 0
        ):
            flash("Enter valid product details and GST rate.")
            return render_template(
                "edit_product.html",
                product=product
            )

        existing_barcode = Product.query.filter(
            Product.barcode == barcode,
            Product.id != product.id
        ).first() if barcode else None

        if existing_barcode:
            flash("This barcode already belongs to another product.")
            return render_template(
                "edit_product.html",
                product=product
            )

        product.name = name
        product.barcode = barcode
        product.category = category
        product.price = price
        product.gst_rate = gst_rate
        product.stock = stock
        product.min_stock = min_stock
        product.expiry_date = expiry

        db.session.commit()

        flash("Product updated successfully!")
        return redirect(url_for("products"))

    return render_template(
        "edit_product.html",
        product=product
    )




# ---------------- DELETE PRODUCT ----------------

@app.route("/products/delete/<int:product_id>", methods=["POST"])
def delete_product(product_id):

    product = db.get_or_404(Product, product_id)

    db.session.delete(product)

    db.session.commit()

    flash("Product deleted successfully!")

    return redirect(url_for("products"))

# ---------------- BILLING SYSTEM ----------------


@app.route("/billing", methods=["GET", "POST"])
def billing():

    available_products = Product.query.filter(
        Product.stock > 0
    ).order_by(Product.name).all()

    if request.method == "POST":

        product_ids = request.form.getlist("product_id")
        quantities = request.form.getlist("quantity")

        if not product_ids or len(product_ids) != len(quantities):
            flash("Please select products and quantities.")
            return redirect(url_for("billing"))

        # Combine repeated products into one quantity
        order = {}

        try:
            for product_id, quantity in zip(product_ids, quantities):

                if not product_id or not quantity:
                    raise ValueError

                pid = int(product_id)
                qty = int(quantity)

                if qty < 1:
                    raise ValueError

                order[pid] = order.get(pid, 0) + qty

        except ValueError:
            flash("Please enter valid product quantities.")
            return redirect(url_for("billing"))

        # Check stock before creating the bill
        products_to_sell = []

        for pid, qty in order.items():

            product = db.session.get(Product, pid)

            if product is None:
                flash("One of the selected products was not found.")
                return redirect(url_for("billing"))

            if qty > product.stock:
                flash(
                    f"Not enough stock for {product.name}. "
                    f"Available stock: {product.stock}"
                )
                return redirect(url_for("billing"))

            products_to_sell.append((product, qty))

        # Create bill and calculate GST
        try:

            customer_name = request.form.get("customer_name", "").strip()
            customer_phone = request.form.get("customer_phone", "").strip()

            sale = Sale(
                total=0,
                customer_name=customer_name or None,
                customer_phone=customer_phone or None
            )

            db.session.add(sale)
            db.session.flush()

            bill_total = 0

            for product, qty in products_to_sell:

                # Calculate product subtotal
                subtotal = product.price * qty

                # Calculate GST
                gst_rate = product.gst_rate or 0
                gst_amount = subtotal * gst_rate / 100

                # Final amount including GST
                item_total = subtotal + gst_amount

                item = SaleItem(
                    sale_id=sale.id,
                    product_id=product.id,
                    product_name=product.name,
                    unit_price=product.price,
                    quantity=qty,
                    subtotal=subtotal,
                    gst_rate=gst_rate,
                    gst_amount=gst_amount
                )

                db.session.add(item)

                # Reduce stock
                product.stock -= qty

                # Include GST in final bill
                bill_total += item_total

            sale.total = round(bill_total, 2)

            db.session.commit()

            flash("Bill saved successfully!")

            return redirect(
                url_for("receipt", sale_id=sale.id)
            )

        except Exception as e:

            db.session.rollback()

            print("Billing Error:", e)

            flash("Unable to save bill. Please try again.")

            return redirect(url_for("billing"))

    return render_template(
        "billing.html",
        products=available_products
    )

# ---------------- PRINTABLE RECEIPT ----------------

@app.route("/receipt/<int:sale_id>")
def receipt(sale_id):

    sale = db.get_or_404(Sale, sale_id)

    return render_template(
        "receipt.html",
        sale=sale
    )

# ---------------- BILL HISTORY ----------------

@app.route("/bill-history")
def bill_history():

    bills = Sale.query.order_by(
        Sale.created_at.desc()
    ).all()

    return render_template(
        "bill_history.html",
        bills=bills
    )
@app.route("/sales-report")
def sales_report():

    today = date.today()

    today_start = datetime.combine(today, datetime.min.time())
    tomorrow = today_start + timedelta(days=1)

    week_start_date = today - timedelta(days=today.weekday())
    week_start = datetime.combine(week_start_date, datetime.min.time())

    month_start_date = today.replace(day=1)
    month_start = datetime.combine(month_start_date, datetime.min.time())

    if today.month == 12:
        next_month_date = date(today.year + 1, 1, 1)
    else:
        next_month_date = date(today.year, today.month + 1, 1)

    next_month = datetime.combine(next_month_date, datetime.min.time())

    today_bills = Sale.query.filter(
        Sale.created_at >= today_start,
        Sale.created_at < tomorrow
    ).all()

    week_bills = Sale.query.filter(
        Sale.created_at >= week_start,
        Sale.created_at < tomorrow
    ).all()

    month_bills = Sale.query.filter(
        Sale.created_at >= month_start,
        Sale.created_at < next_month
    ).all()

    today_sales = sum(bill.total for bill in today_bills)
    week_sales = sum(bill.total for bill in week_bills)
    month_sales = sum(bill.total for bill in month_bills)

    items_sold = sum(
        item.quantity
        for bill in today_bills
        for item in bill.items
    )

    recent_bills = Sale.query.order_by(
        Sale.created_at.desc()
    ).limit(10).all()

    return render_template(
        "sales_report.html",
        today_sales=today_sales,
        week_sales=week_sales,
        month_sales=month_sales,
        today_bills_count=len(today_bills),
        week_bills_count=len(week_bills),
        month_bills_count=len(month_bills),
        items_sold=items_sold,
        recent_bills=recent_bills
    )

# ---------------- SMART LOW-STOCK PREDICTION ----------------

@app.route("/stock-prediction")
def stock_prediction():

    today = date.today()
    thirty_days_ago = datetime.now() - timedelta(days=30)

    products = Product.query.order_by(Product.name).all()

    predictions = []

    for product in products:

        # Find sales of this product in the last 30 days
        sales_items = (
            SaleItem.query
            .join(Sale, SaleItem.sale_id == Sale.id)
            .filter(
                SaleItem.product_id == product.id,
                Sale.created_at >= thirty_days_ago
            )
            .all()
        )

        total_sold = sum(item.quantity for item in sales_items)

        average_daily_sales = total_sold / 30

        if average_daily_sales > 0:

            days_remaining = product.stock / average_daily_sales

            if days_remaining <= 3:
                prediction_status = "Urgent Restock"

            elif days_remaining <= 7:
                prediction_status = "Restock Soon"

            else:
                prediction_status = "Stock Available"

        else:

            days_remaining = None

            if product.stock <= product.min_stock:
                prediction_status = "Low Stock"

            else:
                prediction_status = "No Sales Data"

        predictions.append({
            "product": product,
            "total_sold": total_sold,
            "average_daily_sales": round(average_daily_sales, 2),
            "days_remaining": (
                round(days_remaining, 1)
                if days_remaining is not None else None
            ),
            "status": prediction_status
        })

    # Show products that need attention first
    priority = {
        "Urgent Restock": 1,
        "Restock Soon": 2,
        "Low Stock": 3,
        "Stock Available": 4,
        "No Sales Data": 5
    }

    predictions.sort(
        key=lambda item: priority[item["status"]]
    )

    return render_template(
        "stock_prediction.html",
        predictions=predictions
    )

    # ---------------- SUPPLIER ROUTES ----------------

@app.route("/suppliers")
def suppliers():
    all_suppliers = Supplier.query.order_by(Supplier.name).all()
    return render_template("suppliers.html", suppliers=all_suppliers)


@app.route("/suppliers/add", methods=["GET", "POST"])
def add_supplier():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        email = request.form.get("email", "").strip()
        address = request.form.get("address", "").strip()

        if not name or not phone:
            flash("Supplier name and phone are required.")
            return redirect(url_for("add_supplier"))

        supplier = Supplier(
            name=name,
            phone=phone,
            email=email or None,
            address=address or None
        )

        db.session.add(supplier)
        db.session.commit()

        flash("Supplier added successfully!")
        return redirect(url_for("suppliers"))

    return render_template("add_supplier.html")

@app.route("/purchase-orders")
def purchase_orders():
    orders = PurchaseOrder.query.order_by(
        PurchaseOrder.order_date.desc()
    ).all()

    suppliers = Supplier.query.order_by(Supplier.name).all()

    products = Product.query.order_by(Product.name).all()

    return render_template(
        "purchase_orders.html",
        orders=orders,
        suppliers=suppliers,
        products=products
    )


@app.route("/purchase-orders/create", methods=["POST"])
def create_purchase_order():

    supplier_id = request.form.get("supplier_id", type=int)
    product_id = request.form.get("product_id", type=int)
    quantity = request.form.get("quantity", type=int)
    purchase_price = request.form.get("purchase_price", type=float)

    if not supplier_id or not product_id:
        flash("Please select a supplier and product.")
        return redirect(url_for("purchase_orders"))

    if quantity is None or quantity <= 0:
        flash("Please enter a valid quantity.")
        return redirect(url_for("purchase_orders"))

    if purchase_price is None or purchase_price <= 0:
        flash("Please enter a valid purchase price.")
        return redirect(url_for("purchase_orders"))

    supplier = db.session.get(Supplier, supplier_id)
    product = db.session.get(Product, product_id)

    if supplier is None or product is None:
        flash("Selected supplier or product was not found.")
        return redirect(url_for("purchase_orders"))

    total = quantity * purchase_price

    order = PurchaseOrder(
        supplier_id=supplier_id,
        total_amount=total,
        status="Pending"
    )

    db.session.add(order)
    db.session.flush()

    order_item = PurchaseOrderItem(
        order_id=order.id,
        product_id=product_id,
        quantity=quantity,
        purchase_price=purchase_price
    )

    db.session.add(order_item)
    db.session.commit()

    flash("Purchase order created successfully!")
    return redirect(url_for("purchase_orders"))


@app.route("/purchase-orders/receive/<int:order_id>", methods=["POST"])
def receive_purchase_order(order_id):

    order = db.session.get(PurchaseOrder, order_id)

    if order is None:
        flash("Purchase order not found.")
        return redirect(url_for("purchase_orders"))

    if order.status == "Received":
        flash("This order has already been received.")
        return redirect(url_for("purchase_orders"))

    for item in order.items:
        item.product.stock += item.quantity
        item.product.received_date = date.today()

    order.status = "Received"

    db.session.commit()

    flash("Order received! Product stock updated successfully.")
    return redirect(url_for("purchase_orders"))

# ---------------- CREATE DATABASE TABLES ----------------


# Create database tables when the application starts
with app.app_context():
    db.create_all()

    # Add GST column to Product table
    columns = {
        column["name"]
        for column in inspect(db.engine).get_columns("product")
    }

    if "gst_rate" not in columns:
        with db.engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE product "
                "ADD COLUMN gst_rate FLOAT NOT NULL DEFAULT 0"
            ))

    # Add GST columns to SaleItem table
    sale_item_columns = {
        column["name"]
        for column in inspect(db.engine).get_columns("sale_item")
    }

    with db.engine.begin() as connection:

        if "gst_rate" not in sale_item_columns:
            connection.execute(text(
                "ALTER TABLE sale_item "
                "ADD COLUMN gst_rate FLOAT NOT NULL DEFAULT 0"
            ))

        if "gst_amount" not in sale_item_columns:
            connection.execute(text(
                "ALTER TABLE sale_item "
                "ADD COLUMN gst_amount FLOAT NOT NULL DEFAULT 0"
            ))


# ---------------- EXPENSE ROUTES ----------------

@app.route("/expenses")
def expenses():
    all_expenses = Expense.query.order_by(
        Expense.expense_date.desc()
    ).all()

    total_expenses = sum(
        expense.amount for expense in all_expenses
    )

    return render_template(
        "expenses.html",
        expenses=all_expenses,
        total_expenses=total_expenses
    )


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        amount = request.form.get("amount", "").strip()
        expense_date = request.form.get("expense_date", "").strip()
        notes = request.form.get("notes", "").strip()

        if not title or not category or not amount:
            flash("Please fill in all required fields.")
            return redirect(url_for("add_expense"))

        try:
            amount = float(amount)
            if amount <= 0:
                raise ValueError
        except ValueError:
            flash("Please enter a valid amount greater than zero.")
            return redirect(url_for("add_expense"))

        selected_date = (
            datetime.strptime(expense_date, "%Y-%m-%d").date()
            if expense_date else date.today()
        )

        expense = Expense(
            title=title,
            category=category,
            amount=amount,
            expense_date=selected_date,
            notes=notes or None
        )

        db.session.add(expense)
        db.session.commit()

        flash("Expense added successfully!")
        return redirect(url_for("expenses"))

    return render_template("add_expense.html")



# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )