from django.conf import settings
from django.db import models
from django.utils import timezone
import uuid

class Line(models.Model):
    phrase = models.CharField(max_length=500)
    meter = models.CharField(max_length=50)
    metrical_feet = models.IntegerField(default=0)
    syllable_count = models.IntegerField(default=0)
    meter_type = models.CharField(max_length=50) # make it a foreign key to a MeterType model later
    rhyme = models.CharField(max_length=50) # make it a foreign key to a RhymeType model later
    unknown_words = models.TextField(blank=True, default='', help_text='Comma-separated list of words not found in CMU Pronouncing Dictionary')
    used=models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    display_counter = models.IntegerField(default=0)
    related_line = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='related_lines')
    upload_batch = models.UUIDField(null=True, blank=True, db_index=True)

    def __str__(self):
        # Return truncated phrase for display in admin
        if len(self.phrase) > 50:
            return f"{self.phrase[:50]}..."
        return self.phrase
    
class Fragment(models.Model):
    segment = models.CharField(max_length=100)
    original_line = models.ForeignKey(Line, on_delete=models.CASCADE, related_name='original_lines')
    new_line = models.ForeignKey(Line, on_delete=models.CASCADE, related_name='new_lines')
    used=models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Fragment {self.id}"

class Verse(models.Model):
    body = models.TextField()
    lines = models.ManyToManyField(Line, related_name='verses')
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Verse {self.id}"
