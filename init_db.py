"""
init_db.py
==========
Creates a small sample SQLite database (company.db) so the SQL Agent
has something real to query: customers, products, orders, order_items.

Run once before starting the app:
    python init_db.py
"""

import sqlite3

DB_PATH = "company.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    customer_id INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    city        TEXT NOT NULL,
    signup_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    product_id INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    category   TEXT NOT NULL,
    price      REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    order_date  TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE IF NOT EXISTS order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id      INTEGER NOT NULL,
    product_id    INTEGER NOT NULL,
    quantity      INTEGER NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);
"""

CUSTOMERS = [
    (1, "Aarav Sharma", "Hyderabad", "2024-01-15"),
    (2, "Priya Nair", "Bengaluru", "2024-02-03"),
    (3, "Rohan Gupta", "Hyderabad", "2024-02-20"),
    (4, "Sneha Reddy", "Chennai", "2024-03-11"),
    (5, "Karan Mehta", "Mumbai", "2024-04-02"),
]

PRODUCTS = [
    (1, "Wireless Mouse", "Electronics", 599.0),
    (2, "Mechanical Keyboard", "Electronics", 2999.0),
    (3, "Notebook Set", "Stationery", 199.0),
    (4, "Desk Lamp", "Home", 899.0),
    (5, "USB-C Hub", "Electronics", 1299.0),
]

ORDERS = [
    (1, 1, "2024-05-01"),
    (2, 2, "2024-05-03"),
    (3, 1, "2024-05-10"),
    (4, 3, "2024-05-12"),
    (5, 4, "2024-05-15"),
    (6, 5, "2024-05-18"),
]

ORDER_ITEMS = [
    (1, 1, 1, 2),
    (2, 1, 2, 1),
    (3, 2, 3, 5),
    (4, 3, 5, 1),
    (5, 4, 4, 1),
    (6, 5, 2, 1),
    (7, 5, 1, 1),
    (8, 6, 3, 10),
]


def main():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.executescript(SCHEMA)

    cur.executemany(
        "INSERT OR IGNORE INTO customers VALUES (?, ?, ?, ?)", CUSTOMERS
    )
    cur.executemany(
        "INSERT OR IGNORE INTO products VALUES (?, ?, ?, ?)", PRODUCTS
    )
    cur.executemany(
        "INSERT OR IGNORE INTO orders VALUES (?, ?, ?)", ORDERS
    )
    cur.executemany(
        "INSERT OR IGNORE INTO order_items VALUES (?, ?, ?, ?)", ORDER_ITEMS
    )

    conn.commit()
    conn.close()
    print(f"Sample database created at {DB_PATH}")


if __name__ == "__main__":
    main()
