import os
import sys

# Get the directory of the runner.py script
current_dir = os.path.dirname(os.path.abspath(__file__))

# Add the project root (parent directory) to the Python path
project_root = os.path.join(current_dir, '..')
sys.path.append(project_root)

# Now, import the rest of your modules
from importlib import import_module
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from dotenv import load_dotenv

# Load environment variables from a .env file
load_dotenv()

# Configuration
MONGO_URI = os.getenv("MONGO_DB_URI")
DB_NAME = os.getenv("DB_NAME")

try:
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]
    migrations_collection = db['migrations']
except PyMongoError as e:
    print(f"Error connecting to MongoDB: {e}")
    sys.exit(1)


def get_migration_files():
    """Gets all migration files, sorted chronologically."""
    migrations_dir = os.path.dirname(__file__)
    return sorted([f for f in os.listdir(migrations_dir) if f.startswith('v') and f.endswith('.py')])


def upgrade():
    """Applies new migrations that haven't been run yet."""
    applied_migrations = {doc['name'] for doc in migrations_collection.find({})}

    print("Starting database migration (UPGRADE)...")
    for filename in get_migration_files():
        if filename not in applied_migrations:
            print(f"Applying migration: {filename}")
            try:
                # Import the migration module
                module_name = f"migrations.{os.path.splitext(filename)[0]}"
                module = import_module(module_name)

                # Check for the required 'upgrade' function
                if hasattr(module, 'upgrade') and callable(module.upgrade):
                    module.upgrade(db)
                    migrations_collection.insert_one({'name': filename, 'status': 'applied'})
                    print(f"Successfully applied: {filename}")
                else:
                    print(f"Skipping {filename}: 'upgrade' function not found.")
            except Exception as e:
                print(f"Failed to apply migration {filename}: {e}")
                print("Migration process stopped.")
                break
    print("Database migration (UPGRADE) finished.")


def downgrade():
    """Rolls back the last applied migration."""
    last_migration = migrations_collection.find_one({}, sort=[('_id', -1)])
    if last_migration:
        filename = last_migration['name']
        print(f"Starting database migration (DOWNGRADE) for: {filename}")
        try:
            module_name = f"migrations.{os.path.splitext(filename)[0]}"
            module = import_module(module_name)

            # Check for the required 'downgrade' function
            if hasattr(module, 'downgrade') and callable(module.downgrade):
                module.downgrade(db)
                migrations_collection.delete_one({'name': filename})
                print(f"Successfully downgraded: {filename}")
            else:
                print(f"Skipping downgrade for {filename}: 'downgrade' function not found.")
        except Exception as e:
            print(f"Failed to downgrade migration {filename}: {e}")
    else:
        print("No migrations to downgrade.")


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python runner.py [upgrade|downgrade]")
        sys.exit(1)

    command = sys.argv[1]
    if command == 'upgrade':
        upgrade()
    elif command == 'downgrade':
        downgrade()
    else:
        print(f"Invalid command: {command}. Use 'upgrade' or 'downgrade'.")
        sys.exit(1)