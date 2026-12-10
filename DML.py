import mysql.connector
from datetime import datetime
from config import db_config, GIFT_CARDS


def add_log(user_id, action, details):
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO Logs (user_id, action, details, log_time) VALUES (%s, %s, %s, %s);",
        (user_id, action, details, datetime.now()),
    )
    conn.commit()
    cur.close()
    conn.close()
    return True


def seed_giftcards():
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    inserted = False
    for card_type, card_price in GIFT_CARDS.items():
        cur.execute("SELECT ID FROM GIFTCARDS WHERE TYPE = %s;", (card_type,))
        if not cur.fetchone():
            cur.execute(
                "INSERT INTO GIFTCARDS (TYPE, PRICE) VALUES (%s, %s);",
                (card_type, card_price),
            )
            inserted = True
    conn.commit()
    cur.close()
    conn.close()
    if inserted:
        add_log(0, "SEED_DATA", "Gift cards table populated successfully.")
    return True


def update_user_login(cid, first_name):
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    now = datetime.now()
    cur.execute(
        "INSERT INTO customer (id, name, points, last_login) VALUES (%s, %s, 0, %s) "
        "ON DUPLICATE KEY UPDATE name = %s, last_login = %s;",
        (cid, first_name, now, first_name, now),
    )
    conn.commit()
    cur.close()
    conn.close()
    add_log(cid, "USER_LOGIN", f"User {first_name} active at {now}")
    return True


def record_purchase(cid, card_id, price, points):
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    cur.execute("UPDATE customer SET points = points + %s WHERE id = %s;", (points, cid))
    cur.execute(
        "INSERT INTO Transactions (user_id, card_id, amount_spent, points_earned, created_at) "
        "VALUES (%s, %s, %s, %s, %s);",
        (cid, card_id, price, points, datetime.now()),
    )
    conn.commit()
    cur.execute("SELECT points FROM customer WHERE id = %s;", (cid,))
    total_points = cur.fetchone()[0]
    cur.close()
    conn.close()
    return total_points


def record_redeem(cid, card_id, points):
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    cur.execute("UPDATE customer SET points = points - %s WHERE id = %s;", (points, cid))
    cur.execute(
        "INSERT INTO Transactions (user_id, card_id, amount_spent, points_earned, created_at) "
        "VALUES (%s, %s, %s, %s, %s);",
        (cid, card_id, 0, -points, datetime.now()),
    )
    conn.commit()
    cur.execute("SELECT points FROM customer WHERE id = %s;", (cid,))
    new_points = cur.fetchone()[0]
    cur.close()
    conn.close()
    return new_points


if __name__ == "__main__":
    pass