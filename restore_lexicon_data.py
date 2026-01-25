#!/usr/bin/env python3
"""
Script to extract lexicon app data from commit 405dcef and import it into current database.
"""
import os
import subprocess
import sqlite3
import tempfile

print("="*80)
print("LEXICON DATA RESTORATION FROM COMMIT 405dcef")
print("="*80)

# Step 1: Extract the old database file from git
print("\n[1/5] Extracting database from commit 405dcef...")
temp_dir = tempfile.mkdtemp()
old_db_path = os.path.join(temp_dir, "old_db.sqlite3")

# Use git show to extract the blob
result = subprocess.run(
    ["git", "show", "405dcef:db.sqlite3"],
    stdout=open(old_db_path, 'wb'),
    stderr=subprocess.PIPE,
    cwd="/Users/jedkrieger/Projects/five/constellation"
)

if result.returncode != 0:
    print(f"ERROR: Failed to extract database from git")
    print(result.stderr.decode())
    exit(1)

print(f"✓ Old database extracted to: {old_db_path}")

# Step 2: Connect to both databases
print("\n[2/5] Connecting to databases...")
current_db_path = "/Users/jedkrieger/Projects/five/constellation/db.sqlite3"

old_conn = sqlite3.connect(old_db_path)
old_cursor = old_conn.cursor()

current_conn = sqlite3.connect(current_db_path)
current_cursor = current_conn.cursor()

print("✓ Connected to both databases")

# Step 3: Check what lexicon data exists in old database
print("\n[3/5] Analyzing lexicon data in old database...")

# Check lexicon_subject table
old_cursor.execute("SELECT COUNT(*) FROM lexicon_subject")
subject_count = old_cursor.fetchone()[0]
print(f"  - lexicon_subject: {subject_count} records")

# Check lexicon_lexicon table
old_cursor.execute("SELECT COUNT(*) FROM lexicon_lexicon")
lexicon_count = old_cursor.fetchone()[0]
print(f"  - lexicon_lexicon: {lexicon_count} records")

# Check lexicon_lexicon_subject (many-to-many) table
old_cursor.execute("SELECT COUNT(*) FROM lexicon_lexicon_subject")
m2m_count = old_cursor.fetchone()[0]
print(f"  - lexicon_lexicon_subject (M2M): {m2m_count} records")

if subject_count == 0 and lexicon_count == 0:
    print("\n⚠ No lexicon data found in old database. Nothing to restore.")
    old_conn.close()
    current_conn.close()
    exit(0)

# Step 4: Clear current lexicon data (if any)
print("\n[4/5] Clearing current lexicon data...")
current_cursor.execute("DELETE FROM lexicon_lexicon_subject")
current_cursor.execute("DELETE FROM lexicon_lexicon")
current_cursor.execute("DELETE FROM lexicon_subject")
current_conn.commit()
print("✓ Current lexicon data cleared")

# Step 5: Copy data from old database to current database
print("\n[5/5] Copying lexicon data to current database...")

# Copy lexicon_subject
print("  - Copying lexicon_subject...")
old_cursor.execute("SELECT * FROM lexicon_subject")
subjects = old_cursor.fetchall()
if subjects:
    # Get column info
    old_cursor.execute("PRAGMA table_info(lexicon_subject)")
    columns = [col[1] for col in old_cursor.fetchall()]
    placeholders = ','.join(['?' for _ in columns])

    current_cursor.executemany(
        f"INSERT INTO lexicon_subject ({','.join(columns)}) VALUES ({placeholders})",
        subjects
    )
    print(f"    ✓ Copied {len(subjects)} subjects")

# Copy lexicon_lexicon
print("  - Copying lexicon_lexicon...")
old_cursor.execute("SELECT * FROM lexicon_lexicon")
lexicons = old_cursor.fetchall()
if lexicons:
    # Get column info
    old_cursor.execute("PRAGMA table_info(lexicon_lexicon)")
    columns = [col[1] for col in old_cursor.fetchall()]
    placeholders = ','.join(['?' for _ in columns])

    current_cursor.executemany(
        f"INSERT INTO lexicon_lexicon ({','.join(columns)}) VALUES ({placeholders})",
        lexicons
    )
    print(f"    ✓ Copied {len(lexicons)} lexicon entries")

# Copy lexicon_lexicon_subject (many-to-many relationships)
print("  - Copying lexicon_lexicon_subject (M2M relationships)...")
old_cursor.execute("SELECT * FROM lexicon_lexicon_subject")
m2m_relations = old_cursor.fetchall()
if m2m_relations:
    # Get column info
    old_cursor.execute("PRAGMA table_info(lexicon_lexicon_subject)")
    columns = [col[1] for col in old_cursor.fetchall()]
    placeholders = ','.join(['?' for _ in columns])

    current_cursor.executemany(
        f"INSERT INTO lexicon_lexicon_subject ({','.join(columns)}) VALUES ({placeholders})",
        m2m_relations
    )
    print(f"    ✓ Copied {len(m2m_relations)} M2M relationships")

# Commit changes
current_conn.commit()

# Step 6: Verify the restoration
print("\n" + "="*80)
print("VERIFICATION")
print("="*80)

current_cursor.execute("SELECT COUNT(*) FROM lexicon_subject")
new_subject_count = current_cursor.fetchone()[0]
print(f"✓ lexicon_subject: {new_subject_count} records")

current_cursor.execute("SELECT COUNT(*) FROM lexicon_lexicon")
new_lexicon_count = current_cursor.fetchone()[0]
print(f"✓ lexicon_lexicon: {new_lexicon_count} records")

current_cursor.execute("SELECT COUNT(*) FROM lexicon_lexicon_subject")
new_m2m_count = current_cursor.fetchone()[0]
print(f"✓ lexicon_lexicon_subject: {new_m2m_count} records")

# Close connections
old_conn.close()
current_conn.close()

# Clean up temp file
os.remove(old_db_path)

print("\n" + "="*80)
print("✓ LEXICON DATA RESTORATION COMPLETE!")
print("="*80)
print(f"\nRestored:")
print(f"  - {new_subject_count} subjects")
print(f"  - {new_lexicon_count} lexicon entries")
print(f"  - {new_m2m_count} subject-lexicon relationships")
