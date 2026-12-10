import sys

from tinydb import TinyDB


def initialize_database():
    db = TinyDB("db.json")
    db.table("suppliers")
    db.close()
    print("Base de datos inicializada correctamente")


if __name__ == "__main__":
    try:
        initialize_database()
    except Exception as e:
        print(f"Error al inicializar la base de datos: {e}", file=sys.stderr)
        sys.exit(1)
