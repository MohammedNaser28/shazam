from logic.database.database import RecitationDatabase
from logic.database.storage import FingerprintStorage

# Create database
db = RecitationDatabase("test_database.db")

# Add a recitation
recitation_id = db.add_recitation(
    "001_Al-Fatihah_AL-Afasy.mp3"
)

# Create storage
storage = FingerprintStorage(db)

# Sample fingerprints from Audio Processing
fingerprints = [
    (123456, 2.5),
    (789012, 3.0),
    (345678, 4.2)
]

# Store fingerprints
storage.delete_fingerprints(recitation_id)

count = storage.store_fingerprints(
    recitation_id,
    fingerprints
)

print("Stored:", count)

# Retrieve fingerprints
result = storage.get_fingerprints(recitation_id)

print("Retrieved:", result)

db.close()