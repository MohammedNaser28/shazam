from logic.database.database import RecitationDatabase
from logic.database.storage import FingerprintStorage
from logic.database.index import FingerprintIndex

# 1. Connect to database
db = RecitationDatabase("test_database.db")

# 2. Create storage and index
storage = FingerprintStorage(db)
index = FingerprintIndex()

# 3. Get recitation ID
recitations = db.get_all_recitations()
recitation_id = recitations[0][0]

# 4. Retrieve fingerprints from SQLite
fingerprints = storage.get_fingerprints(recitation_id)

print("Fingerprints from Database:", fingerprints)

# 5. Insert fingerprints into Hash Table
index.add_recitation_fingerprints(
    recitation_id,
    fingerprints
)

# 6. Search for a fingerprint
search_hash = 123456
result = index.lookup(search_hash)

print("Search Result:", result)

# 7. Display Hash Table statistics
print("Hash Table Stats:", index.get_stats())

# 8. Display average lookup time
print("Average Lookup Time:", index.avg_lookup_time())

db.close()
# 9. Test Collision Handling

table = index.table

key1 = 10
bucket_index = table._hash(key1)

# Find another key that maps to the same bucket
key2 = key1 + 1

while table._hash(key2) != bucket_index:
    key2 += 1

print("Key 1:", key1)
print("Key 2:", key2)
print("Same Bucket:", table._hash(key1) == table._hash(key2))

# Insert both keys
table.insert(key1, (99, 1.5))
table.insert(key2, (100, 2.5))

# Search for both
print("Lookup Key 1:", table.lookup(key1))
print("Lookup Key 2:", table.lookup(key2))

print("Updated Stats:", table.stats())