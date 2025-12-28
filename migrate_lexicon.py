#!/usr/bin/env python3
"""
Script to migrate lexicon data from old database to new database
"""
import sqlite3
import sys

# Database paths
SOURCE_DB = '/Users/jedkrieger/Projects/one/corosolus/db.sqlite3'
DEST_DB = '/Users/jedkrieger/Projects/five/constellation/db.sqlite3'

def migrate_lexicon_data():
    """Migrate lexicon subjects and entries from source to destination database"""

    print("Starting lexicon data migration...")

    # Connect to both databases
    source_conn = sqlite3.connect(SOURCE_DB)
    dest_conn = sqlite3.connect(DEST_DB)

    source_cursor = source_conn.cursor()
    dest_cursor = dest_conn.cursor()

    try:
        # Step 1: Migrate Subjects
        print("\n1. Migrating subjects...")
        source_cursor.execute("SELECT id, domain FROM lexicon_subject ORDER BY id")
        subjects = source_cursor.fetchall()

        subject_id_map = {}  # Map old IDs to new IDs

        for old_id, domain in subjects:
            # Check if subject already exists
            dest_cursor.execute("SELECT id FROM lexicon_subject WHERE domain = ?", (domain,))
            existing = dest_cursor.fetchone()

            if existing:
                subject_id_map[old_id] = existing[0]
                print(f"   Subject '{domain}' already exists (ID: {existing[0]})")
            else:
                dest_cursor.execute("INSERT INTO lexicon_subject (domain) VALUES (?)", (domain,))
                new_id = dest_cursor.lastrowid
                subject_id_map[old_id] = new_id
                print(f"   Inserted subject '{domain}' (ID: {new_id})")

        dest_conn.commit()
        print(f"   ✓ Migrated {len(subjects)} subjects")

        # Step 2: Migrate Lexicon entries
        print("\n2. Migrating lexicon entries...")
        source_cursor.execute("""
            SELECT id, word, root, sense, pos, definition, author_id, created, updated
            FROM lexicon_lexicon
            ORDER BY id
        """)
        lexicons = source_cursor.fetchall()

        lexicon_id_map = {}  # Map old IDs to new IDs

        for old_id, word, root, sense, pos, definition, author_id, created, updated in lexicons:
            # Insert lexicon entry
            dest_cursor.execute("""
                INSERT INTO lexicon_lexicon (word, root, sense, pos, definition, author_id, created, updated)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (word, root, sense, pos, definition, author_id, created, updated))

            new_id = dest_cursor.lastrowid
            lexicon_id_map[old_id] = new_id
            print(f"   Inserted '{word}' (sense {sense}) - ID: {new_id}")

        dest_conn.commit()
        print(f"   ✓ Migrated {len(lexicons)} lexicon entries")

        # Step 3: Migrate lexicon-subject relationships
        print("\n3. Migrating lexicon-subject relationships...")
        source_cursor.execute("""
            SELECT lexicon_id, subject_id
            FROM lexicon_lexicon_subject
            ORDER BY lexicon_id, subject_id
        """)
        relationships = source_cursor.fetchall()

        relationship_count = 0
        for old_lexicon_id, old_subject_id in relationships:
            new_lexicon_id = lexicon_id_map.get(old_lexicon_id)
            new_subject_id = subject_id_map.get(old_subject_id)

            if new_lexicon_id and new_subject_id:
                # Check if relationship already exists
                dest_cursor.execute("""
                    SELECT 1 FROM lexicon_lexicon_subject
                    WHERE lexicon_id = ? AND subject_id = ?
                """, (new_lexicon_id, new_subject_id))

                if not dest_cursor.fetchone():
                    dest_cursor.execute("""
                        INSERT INTO lexicon_lexicon_subject (lexicon_id, subject_id)
                        VALUES (?, ?)
                    """, (new_lexicon_id, new_subject_id))
                    relationship_count += 1

        dest_conn.commit()
        print(f"   ✓ Migrated {relationship_count} lexicon-subject relationships")

        # Summary
        print("\n" + "="*60)
        print("Migration completed successfully!")
        print("="*60)
        print(f"Subjects migrated:     {len(subjects)}")
        print(f"Lexicon entries:       {len(lexicons)}")
        print(f"Relationships:         {relationship_count}")
        print("="*60)

        # Verify
        dest_cursor.execute("SELECT COUNT(*) FROM lexicon_subject")
        subject_count = dest_cursor.fetchone()[0]

        dest_cursor.execute("SELECT COUNT(*) FROM lexicon_lexicon")
        lexicon_count = dest_cursor.fetchone()[0]

        dest_cursor.execute("SELECT COUNT(*) FROM lexicon_lexicon_subject")
        rel_count = dest_cursor.fetchone()[0]

        print(f"\nVerification:")
        print(f"Total subjects in destination:      {subject_count}")
        print(f"Total lexicon entries in destination: {lexicon_count}")
        print(f"Total relationships in destination:   {rel_count}")

    except Exception as e:
        print(f"\n❌ Error during migration: {e}")
        dest_conn.rollback()
        sys.exit(1)

    finally:
        source_conn.close()
        dest_conn.close()

if __name__ == '__main__':
    migrate_lexicon_data()
