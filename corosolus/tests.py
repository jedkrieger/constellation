import unittest
from io import BytesIO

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