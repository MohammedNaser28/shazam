from logic.database.database import RecitationDatabase
from logic.database.storage import FingerprintStorage
import time

# Create database
db = RecitationDatabase("test_database.db")

storage = FingerprintStorage(db)

# Add a recitation
recitation_id = db.add_recitation(
    "001_Al-Fatihah_AL-Afasy.mp3"
)

# Generate sample fingerprints
fingerprints = [
    (123456 + i, i * 0.5)
    for i in range(25000)
]

# Measure insertion time
start = time.perf_counter()

inserted = storage.store_fingerprints(
    recitation_id,
    fingerprints
)

end = time.perf_counter()

print("Inserted:", inserted)
print("Time:", round(end - start, 3), "seconds")

# Test retrieval
result = storage.get_fingerprints(recitation_id)

print("Retrieved:", len(result))
print("First fingerprint:", result[0])

db.close()