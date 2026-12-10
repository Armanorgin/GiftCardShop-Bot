import mysql.connector
from config import db_config


def create_database(db_name):
    conn = mysql.connector.connection.MySQLConnection(
        user=db_config['user'],
        password=db_config['password'],
        host=db_config['host'],
    )
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}`;")
    cur.close()
    conn.close()


def create_table_customer():
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS customer (
            `id`         BIGINT UNSIGNED NOT NULL PRIMARY KEY,
            `name`       VARCHAR(100) NOT NULL,
            `EMAIL`      VARCHAR(200) UNIQUE,
            `ADDRESS`    VARCHAR(200) DEFAULT 'TEHRAN',
            `points`     INT UNSIGNED DEFAULT 0,
            `last_login` DATETIME
        );
    """)
    cur.close()
    conn.close()


def create_table_giftcards():
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS GIFTCARDS (
            `ID`         INT UNSIGNED NOT NULL PRIMARY KEY AUTO_INCREMENT,
            `TYPE`       VARCHAR(100) NOT NULL UNIQUE,
            `PRICE`      INT UNSIGNED NOT NULL
        );
    """)
    cur.close()
    conn.close()


def create_table_transactions():
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS Transactions (
            `transaction_id`    INT UNSIGNED NOT NULL PRIMARY KEY AUTO_INCREMENT,
            `user_id`           BIGINT UNSIGNED NOT NULL,
            `card_id`           INT UNSIGNED NOT NULL,
            `amount_spent`      DECIMAL(10, 2),
            `points_earned`     INT,
            `created_at`        DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES customer(id),
            FOREIGN KEY (card_id) REFERENCES GIFTCARDS(ID)
        );
    """)
    cur.close()
    conn.close()


def create_table_logs():
    conn = mysql.connector.connection.MySQLConnection(**db_config)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS Logs (
            `log_id`      INT UNSIGNED NOT NULL PRIMARY KEY AUTO_INCREMENT,
            `user_id`     BIGINT UNSIGNED,
            `action`      VARCHAR(100),
            `details`     TEXT,
            `log_time`    DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cur.close()
    conn.close()


def setup_database():
    create_database(db_config['database'])
    create_table_customer()
    create_table_giftcards()
    create_table_transactions()
    create_table_logs()


if __name__ == "__main__":
    setup_database()