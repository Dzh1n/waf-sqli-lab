import os

db_config = {
    "psql": {
        "host": os.getenv("DB_HOST", "localhost"),
        "user": os.getenv("DB_USER", "angie"),
        "pass": os.getenv("DB_PASSWORD", "angie"),
        "database": os.getenv("DB_NAME", "angie")
    }
}
