import unittest
from io import BytesIO
import json

from django.test import TestCase, Client
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from .models import Line
from .utils import get_poetic_analysis


class LineModelTest(TestCase):
    """Test the Line model"""

    def test_create_line(self):
        """Test creating a Line object"""
        line = Line.objects.create(
            phrase="Shall I compare thee to a summer's day?",
            meter="0101010101",
            metrical_feet=5,
            syllable_count=10,
            meter_type="iambic",
            rhyme="EY1"
        )
        self.assertEqual(line.phrase, "Shall I compare thee to a summer's day?")
        self.assertEqual(line.meter_type, "iambic")
        self.assertEqual(line.syllable_count, 10)
        self.assertFalse(line.used)
        self.assertEqual(line.display_counter, 0)

    def test_line_defaults(self):
        """Test Line model default values"""
        line = Line.objects.create(
            phrase="Test line",
            meter="01",
            metrical_feet=1,
            syllable_count=2,
            meter_type="iambic",
            rhyme="TEST"
        )
        self.assertFalse(line.used)
        self.assertEqual(line.display_counter, 0)
        self.assertIsNotNone(line.created)
        self.assertIsNotNone(line.updated)


class UploadLinesViewTest(TestCase):
    """Test the upload_lines_view"""

    def setUp(self):
        """Set up test client"""
        self.client = Client()
        self.url = reverse('corosolus:upload_lines')

    def test_upload_view_get(self):
        """Test GET request to upload view"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Upload Lines of Verse')
        self.assertContains(response, 'Upload File')

    def test_upload_file_success(self):
        """Test successful file upload"""
        # Create a test file
        test_content = "Shall I compare thee to a summer's day?\nThou art more lovely and more temperate."
        test_file = SimpleUploadedFile(
            "test_lines.txt",
            test_content.encode('utf-8'),
            content_type="text/plain"
        )

        # Upload the file
        response = self.client.post(self.url, {'file': test_file})

        # Check redirect
        self.assertEqual(response.status_code, 302)

        # Check lines were created
        self.assertEqual(Line.objects.count(), 2)

        # Check first line
        line1 = Line.objects.first()
        self.assertEqual(line1.phrase, "Shall I compare thee to a summer's day?")
        self.assertGreater(line1.syllable_count, 0)

    def test_upload_empty_file(self):
        """Test uploading an empty file"""
        test_file = SimpleUploadedFile(
            "empty.txt",
            b"",
            content_type="text/plain"
        )

        response = self.client.post(self.url, {'file': test_file})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Line.objects.count(), 0)

    def test_upload_file_with_blank_lines(self):
        """Test file with blank lines (should skip them)"""
        test_content = "First line\n\n\nSecond line\n\n"
        test_file = SimpleUploadedFile(
            "test.txt",
            test_content.encode('utf-8'),
            content_type="text/plain"
        )

        response = self.client.post(self.url, {'file': test_file})
        self.assertEqual(response.status_code, 302)
        # Should only create 2 lines (blank lines skipped)
        self.assertEqual(Line.objects.count(), 2)

    def test_recent_lines_display(self):
        """Test that recent lines are displayed"""
        # Create some test lines
        for i in range(15):
            Line.objects.create(
                phrase=f"Test line {i}",
                meter="01",
                metrical_feet=1,
                syllable_count=2,
                meter_type="iambic",
                rhyme="TEST"
            )

        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

        # Should only display 10 most recent
        recent_lines = response.context['recent_lines']
        self.assertEqual(len(recent_lines), 10)

    def test_upload_batch_tracking(self):
        """Test that lines from the same upload get the same batch ID"""
        test_content = "First line\nSecond line\nThird line"
        test_file = SimpleUploadedFile(
            "test.txt",
            test_content.encode('utf-8'),
            content_type="text/plain"
        )

        response = self.client.post(self.url, {'file': test_file})
        self.assertEqual(response.status_code, 302)

        # Get all lines
        lines = Line.objects.all()
        self.assertEqual(lines.count(), 3)

        # All lines should have the same upload_batch
        batch_ids = [line.upload_batch for line in lines]
        self.assertEqual(len(set(batch_ids)), 1)
        self.assertIsNotNone(batch_ids[0])

    def test_display_last_upload_batch(self):
        """Test that only lines from the last upload batch are displayed"""
        import uuid

        # Create first batch of lines
        batch1 = uuid.uuid4()
        for i in range(3):
            Line.objects.create(
                phrase=f"Batch 1 line {i}",
                meter="01",
                metrical_feet=1,
                syllable_count=2,
                meter_type="iambic",
                rhyme="TEST",
                upload_batch=batch1
            )

        # Create second batch of lines (more recent)
        batch2 = uuid.uuid4()
        for i in range(5):
            Line.objects.create(
                phrase=f"Batch 2 line {i}",
                meter="01",
                metrical_feet=1,
                syllable_count=2,
                meter_type="iambic",
                rhyme="TEST",
                upload_batch=batch2
            )

        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)

        # Should only display lines from batch 2
        recent_lines = response.context['recent_lines']
        self.assertEqual(len(recent_lines), 5)
        for line in recent_lines:
            self.assertTrue(line.phrase.startswith("Batch 2"))

    def test_pagination(self):
        """Test pagination for large uploads"""
        import uuid

        # Create a large batch of lines (more than 25)
        batch = uuid.uuid4()
        for i in range(30):
            Line.objects.create(
                phrase=f"Line {i}",
                meter="01",
                metrical_feet=1,
                syllable_count=2,
                meter_type="iambic",
                rhyme="TEST",
                upload_batch=batch
            )

        # Get first page
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIn('page_obj', response.context)

        page_obj = response.context['page_obj']
        self.assertEqual(len(page_obj), 25)  # First page should have 25 items
        self.assertTrue(page_obj.has_next())
        self.assertFalse(page_obj.has_previous())

        # Get second page
        response = self.client.get(self.url + '?page=2')
        page_obj = response.context['page_obj']
        self.assertEqual(len(page_obj), 5)  # Second page should have 5 items
        self.assertFalse(page_obj.has_next())
        self.assertTrue(page_obj.has_previous())

    def test_duplicate_detection(self):
        """Test that duplicate lines are detected and skipped"""
        # Create an existing line in the database
        Line.objects.create(
            phrase="Shall I compare thee to a summer's day?",
            meter="0101010101",
            metrical_feet=5,
            syllable_count=10,
            meter_type="iambic",
            rhyme="EY1"
        )

        # Upload a file containing the same line plus a new line
        test_content = "Shall I compare thee to a summer's day?\nThou art more lovely and more temperate."
        test_file = SimpleUploadedFile(
            "test.txt",
            test_content.encode('utf-8'),
            content_type="text/plain"
        )

        response = self.client.post(self.url, {'file': test_file})
        self.assertEqual(response.status_code, 302)

        # Should only have 2 lines total (1 existing + 1 new, duplicate skipped)
        self.assertEqual(Line.objects.count(), 2)

        # Verify the new line was added
        self.assertTrue(Line.objects.filter(phrase__startswith="Thou art").exists())

    def test_duplicate_detection_message(self):
        """Test that duplicate detection displays appropriate message"""
        # Create existing lines
        Line.objects.create(
            phrase="First line",
            meter="01",
            metrical_feet=1,
            syllable_count=2,
            meter_type="iambic",
            rhyme="TEST"
        )
        Line.objects.create(
            phrase="Second line",
            meter="01",
            metrical_feet=1,
            syllable_count=2,
            meter_type="iambic",
            rhyme="TEST"
        )

        # Upload file with 2 duplicates and 1 new line
        test_content = "First line\nSecond line\nThird line"
        test_file = SimpleUploadedFile(
            "test.txt",
            test_content.encode('utf-8'),
            content_type="text/plain"
        )

        response = self.client.post(self.url, {'file': test_file}, follow=True)

        # Check that the duplicate message appears
        messages = list(response.context['messages'])
        duplicate_messages = [m for m in messages if 'duplicate' in m.message.lower()]
        self.assertEqual(len(duplicate_messages), 1)
        self.assertIn('2', duplicate_messages[0].message)  # Should mention 2 duplicates

    def test_all_duplicates_skipped(self):
        """Test that uploading only duplicates results in no new lines"""
        # Create existing lines
        Line.objects.create(
            phrase="Line one",
            meter="01",
            metrical_feet=1,
            syllable_count=2,
            meter_type="iambic",
            rhyme="TEST"
        )
        Line.objects.create(
            phrase="Line two",
            meter="01",
            metrical_feet=1,
            syllable_count=2,
            meter_type="iambic",
            rhyme="TEST"
        )

        initial_count = Line.objects.count()

        # Upload file with only duplicates
        test_content = "Line one\nLine two"
        test_file = SimpleUploadedFile(
            "test.txt",
            test_content.encode('utf-8'),
            content_type="text/plain"
        )

        response = self.client.post(self.url, {'file': test_file})
        self.assertEqual(response.status_code, 302)

        # Count should remain the same
        self.assertEqual(Line.objects.count(), initial_count)

    def test_long_line_truncation(self):
        """Test that lines longer than 500 characters are truncated"""
        # Create a line that's exactly 500 characters
        long_line = "A" * 500
        test_file = SimpleUploadedFile(
            "test.txt",
            long_line.encode('utf-8'),
            content_type="text/plain"
        )

        response = self.client.post(self.url, {'file': test_file})
        self.assertEqual(response.status_code, 302)

        # Line should be saved with exactly 500 characters
        line = Line.objects.first()
        self.assertEqual(len(line.phrase), 500)

        # Upload a line that's longer than 500 characters
        Line.objects.all().delete()
        very_long_line = "B" * 550
        test_file = SimpleUploadedFile(
            "test.txt",
            very_long_line.encode('utf-8'),
            content_type="text/plain"
        )

        response = self.client.post(self.url, {'file': test_file})
        self.assertEqual(response.status_code, 302)

        # Line should be truncated to 500 characters
        line = Line.objects.first()
        self.assertEqual(len(line.phrase), 500)


class EditLineViewTest(TestCase):
    """Test the edit_line API endpoint"""

    def setUp(self):
        """Set up test client and create a test line"""
        self.client = Client()
        self.line = Line.objects.create(
            phrase="Original line text",
            meter="0101",
            metrical_feet=2,
            syllable_count=4,
            meter_type="iambic",
            rhyme="TEST"
        )
        self.url = reverse('corosolus:edit_line', args=[self.line.id])

    def test_edit_line_success(self):
        """Test successfully editing a line"""
        new_phrase = "Shall I compare thee to a summer's day?"

        response = self.client.post(self.url, {'phrase': new_phrase})
        self.assertEqual(response.status_code, 200)

        # Parse JSON response
        data = json.loads(response.content)
        self.assertTrue(data['success'])
        self.assertEqual(data['phrase'], new_phrase)

        # Check that analysis was updated
        self.assertIn('meter_type', data)
        self.assertIn('syllable_count', data)
        self.assertIn('metrical_feet', data)

        # Verify database was updated
        self.line.refresh_from_db()
        self.assertEqual(self.line.phrase, new_phrase)
        self.assertGreater(self.line.syllable_count, 0)

    def test_edit_line_empty_phrase(self):
        """Test editing with empty phrase returns error"""
        response = self.client.post(self.url, {'phrase': ''})
        self.assertEqual(response.status_code, 400)

        data = json.loads(response.content)
        self.assertFalse(data['success'])
        self.assertIn('error', data)

    def test_edit_line_not_found(self):
        """Test editing non-existent line"""
        url = reverse('corosolus:edit_line', args=[99999])
        response = self.client.post(url, {'phrase': 'New text'})
        self.assertEqual(response.status_code, 404)

        data = json.loads(response.content)
        self.assertFalse(data['success'])

    def test_edit_line_get_method(self):
        """Test that GET method is not allowed"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)

        data = json.loads(response.content)
        self.assertFalse(data['success'])

    def test_edit_line_reanalyzes_metrics(self):
        """Test that editing re-analyzes poetic metrics"""
        # Original line has 4 syllables
        self.assertEqual(self.line.syllable_count, 4)

        # Edit to a line with different syllable count
        new_phrase = "Shall I compare thee to a summer's day?"  # 10 syllables
        response = self.client.post(self.url, {'phrase': new_phrase})

        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)

        # Syllable count should be updated
        self.assertEqual(data['syllable_count'], 10)

        # Verify in database
        self.line.refresh_from_db()
        self.assertEqual(self.line.syllable_count, 10)


class FragmentationTest(TestCase):
    """Test the automatic fragmentation at 1000 displays"""

    def setUp(self):
        """Create test data"""
        self.client = Client()
        # Create a line with known properties
        self.line = Line.objects.create(
            phrase="Shall I compare thee to a summer's day?",
            meter="0101010101",
            metrical_feet=5,
            syllable_count=10,
            meter_type="iambic",
            rhyme="EY1"
        )

    def test_fragment_created_at_1000_displays(self):
        """Test that a fragment is created when line reaches 1000 displays"""
        from .models import Fragment

        # Set display counter to 999
        self.line.display_counter = 999
        self.line.save()

        # Verify no fragments exist yet
        self.assertEqual(Fragment.objects.count(), 0)
        initial_line_count = Line.objects.count()

        # Trigger display (which will increment to 1000)
        response = self.client.get(reverse('corosolus:get_random_line'))
        self.assertEqual(response.status_code, 200)

        # Verify fragment was created
        self.assertEqual(Fragment.objects.count(), 1)

        # Verify new line was created
        self.assertEqual(Line.objects.count(), initial_line_count + 1)

        # Get the fragment
        fragment = Fragment.objects.first()
        self.assertEqual(fragment.original_line, self.line)
        self.assertIsNotNone(fragment.new_line)
        self.assertNotEqual(fragment.new_line, self.line)

        # Verify new line has related_line set to original
        new_line = fragment.new_line
        self.assertEqual(new_line.related_line, self.line)

        # Verify fragment text is shorter than original
        self.assertLess(len(fragment.segment), len(self.line.phrase))
        self.assertLessEqual(new_line.syllable_count, self.line.syllable_count // 2)

    def test_no_fragment_before_1000_displays(self):
        """Test that no fragment is created before 1000 displays"""
        from .models import Fragment

        # Set display counter to 998
        self.line.display_counter = 998
        self.line.save()

        # Trigger display (which will increment to 999)
        response = self.client.get(reverse('corosolus:get_random_line'))
        self.assertEqual(response.status_code, 200)

        # Verify no fragment was created
        self.assertEqual(Fragment.objects.count(), 0)

    def test_fragment_only_created_once(self):
        """Test that fragment is only created at exactly 1000 displays, not after"""
        from .models import Fragment

        # Set to 1001 (past the threshold)
        self.line.display_counter = 1001
        self.line.save()

        # Trigger display
        response = self.client.get(reverse('corosolus:get_random_line'))
        self.assertEqual(response.status_code, 200)

        # No fragment should be created
        self.assertEqual(Fragment.objects.count(), 0)


class TestPoeticAnalysis(unittest.TestCase):
    def setUp(self):
        """
        Set up example lines for testing.
        """
        self.line1 = "Shall I compare thee to a summer's day?"
        self.line2 = "Thou art more lovely and more temperate."
        self.line3 = "The forest burns with a fiery glow."
        self.line4 = "Galloping steeds in the night do flow."
        self.line5 = "A single word."  # Edge case: Short line
        self.line6 = "Supercalifragilisticexpialidocious!"  # Edge case: Long, complex word

    def test_meter_and_rhyme(self):
        """
        Test meter and rhyme identification for known examples.
        """
        analysis1 = get_poetic_analysis(self.line1)
        analysis2 = get_poetic_analysis(self.line2)

        # Line 1: Iambic pentameter
        self.assertEqual(analysis1['meter'], "0101010101")  # Expected stress pattern
        self.assertEqual(analysis1['meter_type'], "iambic")
        self.assertEqual(analysis1['rhyme'], "EY1")  # Rhyme sound
        self.assertEqual(analysis1['syllable_count'], 10)
        self.assertEqual(analysis1['metrical_feet'], 5)

        # Line 2: Iambic pentameter
        self.assertEqual(analysis2['meter'], "0101010101")  # Expected stress pattern
        self.assertEqual(analysis2['meter_type'], "iambic")
        self.assertEqual(analysis2['rhyme'], "EY0T")
        self.assertEqual(analysis2['syllable_count'], 10)
        self.assertEqual(analysis2['metrical_feet'], 5)

    def test_trochaic_and_unknown_meter(self):
        """
        Test trochaic meter and unknown meter identification.
        """
        analysis3 = get_poetic_analysis(self.line3)
        analysis4 = get_poetic_analysis(self.line4)

        # Line 3: Trochaic
        self.assertEqual(analysis3['meter'], "101010")
        self.assertEqual(analysis3['meter_type'], "trochaic")
        self.assertEqual(analysis3['rhyme'], "OW1")
        self.assertEqual(analysis3['syllable_count'], 6)
        self.assertEqual(analysis3['metrical_feet'], 3)

        # Line 4: Unknown meter
        self.assertEqual(analysis4['meter'], "100100101")
        self.assertEqual(analysis4['meter_type'], "unknown")
        self.assertEqual(analysis4['rhyme'], "OW1")
        self.assertEqual(analysis4['syllable_count'], 9)
        self.assertEqual(analysis4['metrical_feet'], 4)

    def test_edge_cases(self):
        """
        Test edge cases such as short lines and complex words.
        """
        analysis5 = get_poetic_analysis(self.line5)
        analysis6 = get_poetic_analysis(self.line6)

        # Line 5: Short line
        self.assertTrue(analysis5['meter'])  # Ensure meter is not empty
        self.assertTrue(analysis5['rhyme'])  # Ensure rhyme is captured
        self.assertGreater(analysis5['syllable_count'], 0)  # At least 1 syllable
        self.assertGreaterEqual(analysis5['metrical_feet'], 0)  # Feet >= 0

        # Line 6: Complex word
        self.assertTrue(analysis6['meter'])  # Ensure meter is not empty
        self.assertTrue(analysis6['rhyme'])  # Ensure rhyme is captured
        self.assertGreater(analysis6['syllable_count'], 0)  # At least 1 syllable
        self.assertGreaterEqual(analysis6['metrical_feet'], 0)  # Feet >= 0

    def test_unknown_word_handling(self):
        """
        Test handling of unknown or non-dictionary words.
        """
        unknown_line = "Blargle wizzle to the moon."
        analysis = get_poetic_analysis(unknown_line)

        # Ensure the script doesn't crash and still returns valid outputs
        self.assertTrue(analysis['meter'])  # Ensure meter is not empty
        self.assertTrue(analysis['rhyme'])  # Ensure rhyme is captured
        self.assertGreaterEqual(analysis['syllable_count'], 0)  # Syllables >= 0
        self.assertGreaterEqual(analysis['metrical_feet'], 0)  # Feet >= 0

    def test_empty_line(self):
        """
        Test handling of an empty line.
        """
        empty_line = ""
        analysis = get_poetic_analysis(empty_line)

        # Ensure outputs are empty or zero
        self.assertEqual(analysis['meter'], "")
        self.assertEqual(analysis['meter_type'], "unknown")
        self.assertEqual(analysis['rhyme'], "")
        self.assertEqual(analysis['syllable_count'], 0)
        self.assertEqual(analysis['metrical_feet'], 0)


# Run the tests
if __name__ == '__main__':
    unittest.main()