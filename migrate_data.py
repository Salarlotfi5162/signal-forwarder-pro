import asyncio
import json
import os
import asyncpg
from config import DB_HOST, DB_NAME, DB_USER, DB_PASS

MESSAGE_MAP_FILE = "message_map.json"

async def migrate():
    if not os.path.exists(MESSAGE_MAP_FILE):
        print("No message_map.json found. Skipping migration.")
        return

    print("Connecting to database...")
    try:
        conn = await asyncpg.connect(
            user=DB_USER,
            password=DB_PASS,
            database=DB_NAME,
            host=DB_HOST
        )
    except Exception as e:
        print(f"Failed to connect to database: {e}")
        return

    print("Reading JSON file...")
    try:
        with open(MESSAGE_MAP_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Failed to read JSON file: {e}")
        return

    print(f"Migrating {len(data)} records...")
    count = 0
    for source_id, target_id in data:
        try:
            await conn.execute('''
                INSERT INTO message_map (source_id, target_id)
                VALUES ($1, $2)
                ON CONFLICT (source_id) DO NOTHING
            ''', int(source_id), int(target_id))
            count += 1
        except Exception as e:
            print(f"Error migrating record {source_id}->{target_id}: {e}")

    print(f"Migration complete. {count} records migrated.")
    await conn.close()

if __name__ == "__main__":
    asyncio.run(migrate())
