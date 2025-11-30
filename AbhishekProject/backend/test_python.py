import os
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

mongo_url = os.getenv("MONGODB_URL")
db_name = os.getenv("DATABASE_NAME")

print("MongoDB URL:", mongo_url)
print("Database Name:", db_name)

try:
    client = MongoClient(mongo_url, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    print("✅ Connected successfully!")
    db = client[db_name]
    print("Using database:", db.name)
except Exception as e:
    print("❌ Database connection error:", e)
