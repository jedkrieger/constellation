#!/usr/bin/env python3
import os
import django

# Set up Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'constellation.settings')
django.setup()

from lexicon.models import Lexicon, Subject

print("="*60)
print("Lexicon Data Verification")
print("="*60)

# Count entries
lexicon_count = Lexicon.objects.count()
subject_count = Subject.objects.count()

print(f"\nTotal Lexicon entries: {lexicon_count}")
print(f"Total Subjects: {subject_count}")

# List subjects
print("\n--- Subjects ---")
for subject in Subject.objects.all().order_by('domain'):
    entry_count = subject.lexicons.count()
    print(f"  - {subject.domain} ({entry_count} entries)")

# Show sample entries
print("\n--- Sample Lexicon Entries ---")
for lex in Lexicon.objects.all().order_by('word')[:10]:
    subjects_str = ", ".join([s.domain for s in lex.subject.all()])
    print(f"\n{lex.word} (sense {lex.sense})")
    print(f"  Definition: {lex.definition[:100]}...")
    if subjects_str:
        print(f"  Subjects: {subjects_str}")

print("\n" + "="*60)
print("✓ Verification complete!")
print("="*60)
