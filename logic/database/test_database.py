from logic.database.database import RecitationDatabase
import os

for f in os.listdir("logic/Quran"):
    if f.endswith(".mp3"):
        print(repr(f))
db = RecitationDatabase()

# Load Quran files
db.load_recitations_from_folder("logic/Quran")

# Display all recitations
recitations = db.get_all_recitations()

for recitation in recitations:
    print(recitation)

db.close()