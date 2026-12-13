from logic.database.index import HashTable, FingerprintIndex
import hashlib
import os


print("TEST 1: SHA-256")

table = HashTable()

key = 12345

data = str(key).encode("utf-8")
expected = int.from_bytes(
    hashlib.sha256(data).digest(), "big"
) % table.size

actual = table._hash(key)

print("Expected:", expected)
print("Actual:", actual)

assert actual == expected
print("PASS\n")


print("TEST 2: Insert and Lookup")

index = FingerprintIndex()

fingerprints = [
    (12345, 1.5),
    (67890, 2.0),
    (12345, 3.5),
    (55555, 4.0)
]

index.add_recitation_fingerprints(1, fingerprints)

result = index.lookup(12345)

print("Lookup result:", result)

assert result == [(1, 1.5), (1, 3.5)]

print("PASS\n")


print("TEST 3: Missing Fingerprint")

result = index.lookup(99999)

print("Result:", result)

assert result == []

print("PASS\n")


print("TEST 4: Collision Handling")

collision_table = HashTable(size=2)

collision_table.insert(10, "A")
collision_table.insert(20, "B")
collision_table.insert(30, "C")

assert collision_table.lookup(10) == ["A"]
assert collision_table.lookup(20) == ["B"]
assert collision_table.lookup(30) == ["C"]

print("Stats:", collision_table.stats())
print("PASS\n")


print("TEST 5: Dynamic Resizing")

resize_table = HashTable(size=2)

for i in range(10):
    resize_table.insert(i, i * 10)

print("New size:", resize_table.size)

assert resize_table.size > 2

for i in range(10):
    assert resize_table.lookup(i) == [i * 10]

print("PASS\n")


print("TEST 6: Save and Load")

index.save("test_index.pkl")

new_index = FingerprintIndex()
new_index.load("test_index.pkl")

result = new_index.lookup(12345)

assert result == [(1, 1.5), (1, 3.5)]

print("Loaded result:", result)
print("PASS\n")

os.remove("test_index.pkl")


print("TEST 7: Statistics")

stats = index.get_stats()

print(stats)

assert stats["entries"] == 4

print("PASS\n")


print("ALL TESTS PASSED!")