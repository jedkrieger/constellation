#!/usr/bin/env python3
"""
Script to compare lines in goat.txt with lines in the corosolus Line database table.
"""
import os
import django

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'constellation.settings')
django.setup()

from corosolus.models import Line

# Read all lines from goat.txt
goat_file_path = 'corosolus/goat.txt'
print(f"Reading lines from {goat_file_path}...")

with open(goat_file_path, 'r', encoding='utf-8') as f:
    goat_lines = [line.strip() for line in f if line.strip()]

print(f"Found {len(goat_lines)} lines in goat.txt")

# Get all phrases from the database
print("\nQuerying database for all Line phrases...")
db_phrases = set(Line.objects.values_list('phrase', flat=True))
print(f"Found {len(db_phrases)} unique phrases in database")

# Convert goat lines to a set for comparison
goat_lines_set = set(goat_lines)

# Find lines in goat.txt that are NOT in the database
lines_not_in_db = goat_lines_set - db_phrases

# Find lines in database that are NOT in goat.txt
lines_not_in_file = db_phrases - goat_lines_set

print("\n" + "="*80)
print("COMPARISON RESULTS")
print("="*80)

print(f"\nTotal unique lines in goat.txt: {len(goat_lines_set)}")
print(f"Total unique lines in database: {len(db_phrases)}")
print(f"\nLines in goat.txt but NOT in database: {len(lines_not_in_db)}")
print(f"Lines in database but NOT in goat.txt: {len(lines_not_in_file)}")

if lines_not_in_db:
    print("\n" + "-"*80)
    print("LINES IN goat.txt NOT IN DATABASE:")
    print("-"*80)
    for i, line in enumerate(sorted(lines_not_in_db)[:50], 1):  # Show first 50
        print(f"{i}. {line}")

    if len(lines_not_in_db) > 50:
        print(f"\n... and {len(lines_not_in_db) - 50} more lines")
else:
    print("\n✓ All lines from goat.txt are in the database!")

if lines_not_in_file:
    print("\n" + "-"*80)
    print("LINES IN DATABASE NOT IN goat.txt:")
    print("-"*80)
    for i, line in enumerate(sorted(lines_not_in_file)[:20], 1):  # Show first 20
        print(f"{i}. {line}")

    if len(lines_not_in_file) > 20:
        print(f"\n... and {len(lines_not_in_file) - 20} more lines")

# Check for duplicate lines in goat.txt
print("\n" + "-"*80)
print("DUPLICATE CHECK")
print("-"*80)
if len(goat_lines) != len(goat_lines_set):
    duplicates = len(goat_lines) - len(goat_lines_set)
    print(f"⚠ Found {duplicates} duplicate lines in goat.txt")

    # Find which lines are duplicated
    from collections import Counter
    line_counts = Counter(goat_lines)
    duplicate_lines = {line: count for line, count in line_counts.items() if count > 1}

    print(f"\nDuplicated lines (showing first 20):")
    for i, (line, count) in enumerate(sorted(duplicate_lines.items(), key=lambda x: -x[1])[:20], 1):
        print(f"{i}. [{count}x] {line}")
else:
    print("✓ No duplicate lines found in goat.txt")

print("\n" + "="*80)
