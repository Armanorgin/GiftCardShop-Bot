import mysql.connector
from config import db_config, HISTORY_LIMIT


def get_user_points(cid):
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    cur.execute("SELECT points FROM customer WHERE id = %s;", (cid,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return row[0] if row else 0


def get_card_id(card_type):
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    cur.execute("SELECT ID FROM GIFTCARDS WHERE TYPE = %s;", (card_type,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    return row[0] if row else None


def get_user_history(cid, limit=HISTORY_LIMIT):
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    cur.execute("""
        SELECT GIFTCARDS.TYPE, Transactions.amount_spent, Transactions.points_earned, Transactions.created_at
        FROM Transactions
        JOIN GIFTCARDS ON Transactions.card_id = GIFTCARDS.ID
        WHERE Transactions.user_id = %s
        ORDER BY Transactions.transaction_id DESC
        LIMIT %s;
    """, (cid, limit))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


if __name__ == "__main__":
    pass