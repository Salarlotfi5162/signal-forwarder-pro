import os

# -------------------------------------------------------------------------------- #
# |                          تنظیمات اولیه - خواندن از متغیرهای محیطی              | #
# -------------------------------------------------------------------------------- #

API_ID = int(os.getenv("API_ID", 0))
API_HASH = os.getenv("API_HASH", "")
SESSION_STRING = os.getenv("SESSION_STRING", "")
SESSION_NAME = "my_account" 

SOURCE_CHANNEL_ID = int(os.getenv("SOURCE_CHANNEL_ID", 0))
TARGET_CHANNEL_ID = int(os.getenv("TARGET_CHANNEL_ID", 0))
ENGLISH_CHANNEL_ID = int(os.getenv("ENGLISH_CHANNEL_ID", 0))

POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", 10))

# Database Credentials
DB_HOST = os.getenv("DB_HOST", "postgres")
DB_NAME = os.getenv("DB_NAME", "signal_forwarder_db")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS", "postgres_password")

