"""
Whorf Application Tests

Comprehensive test suite for the Whorf real-time video installation app.

Test Coverage:
    - Models: ConversationWord, InstallationSettings
    - Views: live_view, process_frame, add_word, get_text, settings_view
    - Rendering: render_realtime_frame, pil_to_base64
    - URL routing and integration

Run tests with:
    python manage.py test whorf
    python manage.py test whorf.tests.ModelTests
    python manage.py test whorf.tests.ViewTests
    python manage.py test whorf.tests.RenderingTests
"""

from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
import datetime
import json
import base64
import numpy as np
import cv2
from PIL import Image

from .models import ConversationWord, InstallationSettings
from .rendering import render_realtime_frame, pil_to_base64


class ModelTests(TestCase):
    """Test cases for Whorf models"""

    def setUp(self):
        """Set up test data before each test"""
        # Clear any existing data
        ConversationWord.objects.all().delete()
        InstallationSettings.objects.all().delete()

    def test_conversation_word_creation(self):
        """Test creating a ConversationWord"""
        word = ConversationWord.objects.create(word="hello")
        self.assertEqual(word.word, "hello")
        self.assertIsNotNone(word.timestamp)
        self.assertLessEqual(
            (timezone.now() - word.timestamp).total_seconds(),
            1  # Created within last second
        )

    def test_conversation_word_ordering(self):
        """Test that words are ordered by timestamp (newest first)"""
        word1 = ConversationWord.objects.create(word="first")
        word2 = ConversationWord.objects.create(word="second")
        word3 = ConversationWord.objects.create(word="third")

        words = list(ConversationWord.objects.all())
        self.assertEqual(words[0].word, "third")  # Newest first
        self.assertEqual(words[1].word, "second")
        self.assertEqual(words[2].word, "first")

    def test_get_recent_text(self):
        """Test retrieving recent words as text"""
        ConversationWord.objects.create(word="hello")
        ConversationWord.objects.create(word="world")
        ConversationWord.objects.create(word="test")

        text = ConversationWord.get_recent_text()
        # Should return in chronological order (oldest to newest)
        self.assertEqual(text, "hello world test")

    def test_get_recent_text_with_limit(self):
        """Test max_words parameter"""
        for i in range(10):
            ConversationWord.objects.create(word=f"word{i}")

        text = ConversationWord.get_recent_text(max_words=5)
        words = text.split()
        self.assertEqual(len(words), 5)
        # Should get the 5 most recent words in chronological order
        self.assertEqual(words, ["word5", "word6", "word7", "word8", "word9"])

    def test_get_recent_text_with_age_limit(self):
        """Test max_age_seconds parameter"""
        # Create an old word (manually set timestamp)
        old_time = timezone.now() - datetime.timedelta(seconds=700)
        old_word = ConversationWord.objects.create(word="old")
        old_word.timestamp = old_time
        old_word.save()

        # Create recent words
        ConversationWord.objects.create(word="recent1")
        ConversationWord.objects.create(word="recent2")

        # Get words from last 10 minutes (600 seconds)
        text = ConversationWord.get_recent_text(max_age_seconds=600)

        # Should only include recent words
        self.assertNotIn("old", text)
        self.assertIn("recent1", text)
        self.assertIn("recent2", text)

    def test_cleanup_old(self):
        """Test removing old words"""
        # Create an old word
        old_time = timezone.now() - datetime.timedelta(seconds=700)
        old_word = ConversationWord.objects.create(word="old")
        old_word.timestamp = old_time
        old_word.save()

        # Create recent words
        ConversationWord.objects.create(word="recent1")
        ConversationWord.objects.create(word="recent2")

        # Cleanup words older than 600 seconds
        ConversationWord.cleanup_old(max_age_seconds=600)

        # Check that old word is gone, recent words remain
        self.assertEqual(ConversationWord.objects.filter(word="old").count(), 0)
        self.assertEqual(ConversationWord.objects.filter(word="recent1").count(), 1)
        self.assertEqual(ConversationWord.objects.filter(word="recent2").count(), 1)

    def test_installation_settings_creation(self):
        """Test creating InstallationSettings"""
        settings = InstallationSettings.objects.create(name="test")
        self.assertEqual(settings.name, "test")
        self.assertEqual(settings.font_size, 8)  # Default value
        self.assertEqual(settings.pixel_size, 15)
        self.assertEqual(settings.threshold, 240)
        self.assertTrue(settings.is_active)

    def test_installation_settings_get_active(self):
        """Test getting active settings (creates default if needed)"""
        # Should create default settings if none exist
        settings = InstallationSettings.get_active()
        self.assertEqual(settings.name, "default")
        self.assertTrue(settings.is_active)

        # Should return same settings on subsequent calls
        settings2 = InstallationSettings.get_active()
        self.assertEqual(settings.id, settings2.id)

    def test_installation_settings_defaults(self):
        """Test default settings values"""
        settings = InstallationSettings.get_active()
        self.assertEqual(settings.font_size, 8)
        self.assertEqual(settings.pixel_size, 15)
        self.assertEqual(settings.threshold, 240)
        self.assertEqual(settings.contrast_factor, 1.0)
        self.assertEqual(settings.text_alignment, "center")
        self.assertEqual(settings.target_fps, 12)
        self.assertEqual(settings.resolution_scale, 0.5)
        self.assertEqual(settings.max_words, 500)
        self.assertEqual(settings.buffer_age_seconds, 600)
        self.assertTrue(settings.enable_transparency)
        self.assertFalse(settings.enable_dithering)
        self.assertFalse(settings.enable_multipass)


class ViewTests(TestCase):
    """Test cases for Whorf views"""

    def setUp(self):
        """Set up test client and clear data"""
        self.client = Client()
        ConversationWord.objects.all().delete()
        InstallationSettings.objects.all().delete()

    def test_live_view_loads(self):
        """Test that live view renders successfully"""
        response = self.client.get(reverse('whorf:live'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Whorf")
        self.assertContains(response, "processed-video")

    def test_live_view_context(self):
        """Test live view context data"""
        # Add some words
        ConversationWord.objects.create(word="test")
        ConversationWord.objects.create(word="words")

        response = self.client.get(reverse('whorf:live'))
        self.assertIn('settings', response.context)
        self.assertIn('word_count', response.context)
        self.assertEqual(response.context['word_count'], 2)

    def test_add_word_single(self):
        """Test adding a single word via API"""
        response = self.client.post(
            reverse('whorf:add_word'),
            {'word': 'hello'}
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertTrue(data['success'])
        self.assertEqual(data['added'], 1)
        self.assertEqual(ConversationWord.objects.count(), 1)
        self.assertEqual(ConversationWord.objects.first().word, 'hello')

    def test_add_word_multiple(self):
        """Test adding multiple words via API"""
        response = self.client.post(
            reverse('whorf:add_word'),
            {'words': 'hello world test'}
        )
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertTrue(data['success'])
        self.assertEqual(data['added'], 3)
        self.assertEqual(ConversationWord.objects.count(), 3)

    def test_add_word_empty(self):
        """Test adding empty word returns error"""
        response = self.client.post(
            reverse('whorf:add_word'),
            {}
        )
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.content)
        self.assertFalse(data['success'])

    def test_get_text(self):
        """Test retrieving text buffer via API"""
        ConversationWord.objects.create(word="hello")
        ConversationWord.objects.create(word="world")

        response = self.client.get(reverse('whorf:get_text'))
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertTrue(data['success'])
        self.assertEqual(data['text'], 'hello world')
        self.assertEqual(data['word_count'], 2)

    def test_get_text_empty(self):
        """Test retrieving empty text buffer"""
        response = self.client.get(reverse('whorf:get_text'))
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertTrue(data['success'])
        self.assertEqual(data['text'], '')
        self.assertEqual(data['word_count'], 0)

    def test_process_frame_no_data(self):
        """Test process_frame with no frame data"""
        response = self.client.post(reverse('whorf:process_frame'), {})
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.content)
        self.assertFalse(data['success'])

    def test_process_frame_with_data(self):
        """Test process_frame with valid frame data"""
        # Create a simple test image
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        img[40:60, 40:60] = 255  # White square in center

        # Encode as JPEG
        success, buffer = cv2.imencode('.jpg', img)
        self.assertTrue(success)

        # Convert to base64
        img_base64 = base64.b64encode(buffer).decode()
        frame_data = f"data:image/jpeg;base64,{img_base64}"

        # Add some words to the buffer
        ConversationWord.objects.create(word="test")

        # Send to API
        response = self.client.post(
            reverse('whorf:process_frame'),
            {'frame': frame_data}
        )

        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertTrue(data['success'])
        self.assertIn('image', data)
        self.assertIn('word_count', data)
        self.assertIn('fps', data)
        # Check that image is a data URL
        self.assertTrue(data['image'].startswith('data:image/jpeg;base64,'))

    def test_settings_view_get(self):
        """Test settings view GET request"""
        response = self.client.get(reverse('whorf:settings'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Installation Settings")
        self.assertContains(response, "font_size")
        self.assertContains(response, "pixel_size")

    def test_settings_view_post(self):
        """Test settings view POST request"""
        response = self.client.post(
            reverse('whorf:settings'),
            {
                'font_size': 12,
                'pixel_size': 10,
                'threshold': 200,
                'contrast_factor': 1.5,
                'text_alignment': 'left',
                'target_fps': 15,
                'resolution_scale': 0.7,
                'enable_transparency': 'on'
            }
        )

        # Should redirect to live view
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse('whorf:live'))

        # Check that settings were updated
        settings = InstallationSettings.get_active()
        self.assertEqual(settings.font_size, 12)
        self.assertEqual(settings.pixel_size, 10)
        self.assertEqual(settings.threshold, 200)
        self.assertEqual(settings.contrast_factor, 1.5)
        self.assertEqual(settings.text_alignment, 'left')
        self.assertEqual(settings.target_fps, 15)
        self.assertEqual(settings.resolution_scale, 0.7)
        self.assertTrue(settings.enable_transparency)


class RenderingTests(TestCase):
    """Test cases for rendering functions"""

    def setUp(self):
        """Set up test data"""
        ConversationWord.objects.all().delete()
        InstallationSettings.objects.all().delete()

    def test_render_realtime_frame_basic(self):
        """Test basic frame rendering"""
        # Create a simple test image (grayscale gradient)
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        img[25:75, 25:75] = 128  # Gray square in center

        # Get settings
        settings = InstallationSettings.get_active()

        # Render with test text
        result = render_realtime_frame(img, "test", settings)

        # Check result is a PIL Image
        self.assertIsInstance(result, Image.Image)
        self.assertEqual(result.mode, 'RGB')

    def test_render_realtime_frame_empty_text(self):
        """Test rendering with empty text uses default"""
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        settings = InstallationSettings.get_active()

        result = render_realtime_frame(img, "", settings)

        # Should still render (with default "listening..." text)
        self.assertIsInstance(result, Image.Image)

    def test_render_realtime_frame_with_downscaling(self):
        """Test rendering with resolution downscaling"""
        img = np.zeros((200, 200, 3), dtype=np.uint8)
        settings = InstallationSettings.get_active()
        settings.resolution_scale = 0.5

        result = render_realtime_frame(img, "test", settings)

        # Should return image at original resolution (upscaled)
        self.assertEqual(result.width, 200)
        self.assertEqual(result.height, 200)

    def test_render_realtime_frame_with_contrast(self):
        """Test rendering with contrast adjustment"""
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        img[:, :] = 100  # Mid-gray

        settings = InstallationSettings.get_active()
        settings.contrast_factor = 1.5

        result = render_realtime_frame(img, "test", settings)

        # Should still render successfully
        self.assertIsInstance(result, Image.Image)

    def test_render_realtime_frame_transparency(self):
        """Test rendering with transparency enabled"""
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        img[40:60, 40:60] = 100  # Gray square

        settings = InstallationSettings.get_active()
        settings.enable_transparency = True

        result = render_realtime_frame(img, "test", settings)

        # Should render successfully
        self.assertIsInstance(result, Image.Image)

    def test_render_realtime_frame_no_transparency(self):
        """Test rendering with transparency disabled"""
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        settings = InstallationSettings.get_active()
        settings.enable_transparency = False

        result = render_realtime_frame(img, "test", settings)

        # Should still render
        self.assertIsInstance(result, Image.Image)

    def test_pil_to_base64(self):
        """Test PIL Image to base64 conversion"""
        # Create a simple test image
        img = Image.new('RGB', (50, 50), 'white')

        # Convert to base64
        result = pil_to_base64(img)

        # Check format
        self.assertIsInstance(result, str)
        self.assertTrue(result.startswith('data:image/jpeg;base64,'))

        # Check that it's valid base64 after the prefix
        base64_data = result.split(',')[1]
        try:
            decoded = base64.b64decode(base64_data)
            self.assertIsNotNone(decoded)
        except:
            self.fail("Invalid base64 encoding")

    def test_rendering_with_different_alignments(self):
        """Test rendering with different text alignments"""
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        img[40:60, 40:60] = 100

        for alignment in ['left', 'center', 'right']:
            settings = InstallationSettings.get_active()
            settings.text_alignment = alignment

            result = render_realtime_frame(img, "test", settings)

            # Should render successfully for all alignments
            self.assertIsInstance(result, Image.Image)

    def test_edge_detection_feature(self):
        """Test that edge detection properly emphasizes body contours"""
        # Create image with clear edge (simulates body outline)
        img = np.zeros((200, 200, 3), dtype=np.uint8)
        # White object on black background (strong edge)
        img[50:150, 50:150] = 255

        settings = InstallationSettings.get_active()
        settings.contrast_factor = 1.5
        settings.pixel_size = 10

        result = render_realtime_frame(img, "test text for edges", settings)

        # Verify result is valid
        self.assertIsInstance(result, Image.Image)
        self.assertEqual(result.mode, 'RGB')

        # Convert result to numpy for analysis
        result_array = np.array(result)

        # Edge detection should create darker regions along edges
        # Check that result has variation (not all white or all black)
        mean_brightness = np.mean(result_array)
        self.assertGreater(mean_brightness, 0)  # Not all black
        self.assertLess(mean_brightness, 255)   # Not all white

    def test_edge_detection_with_high_contrast(self):
        """Test edge detection works with high contrast settings"""
        # Create gradient image (simulates body tones)
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        for i in range(100):
            img[:, i] = i * 2.5  # Gradient from 0 to 250

        settings = InstallationSettings.get_active()
        settings.contrast_factor = 2.0
        settings.threshold = 200

        result = render_realtime_frame(img, "test", settings)

        # Should still render successfully with high contrast
        self.assertIsInstance(result, Image.Image)

    def test_edge_detection_preserves_text(self):
        """Test that edge detection doesn't break text rendering"""
        # Create simple test image
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        img[40:60, 40:60] = 128  # Gray square

        settings = InstallationSettings.get_active()

        # Render with long text to ensure text cycles properly
        long_text = "This is a test of the edge detection system " * 10
        result = render_realtime_frame(img, long_text, settings)

        # Should render successfully
        self.assertIsInstance(result, Image.Image)

        # Image should have some dark pixels (text rendered)
        result_array = np.array(result)
        min_brightness = np.min(result_array)
        # Should have some dark text pixels (not all white)
        self.assertLess(min_brightness, 250)

    def test_rendering_performance_with_edge_detection(self):
        """Test that rendering with edge detection completes in reasonable time"""
        import time

        # Create realistic test image
        img = np.zeros((640, 480, 3), dtype=np.uint8)
        # Simulate person: darker center region
        img[100:400, 200:440] = 100

        settings = InstallationSettings.get_active()
        settings.pixel_size = 10
        settings.resolution_scale = 0.8

        # Measure rendering time
        start_time = time.time()
        result = render_realtime_frame(img, "test " * 100, settings)
        elapsed = time.time() - start_time

        # Should complete quickly (under 500ms for real-time)
        self.assertLess(elapsed, 0.5)
        self.assertIsInstance(result, Image.Image)


class IntegrationTests(TestCase):
    """End-to-end integration tests"""

    def setUp(self):
        """Set up test client"""
        self.client = Client()
        ConversationWord.objects.all().delete()
        InstallationSettings.objects.all().delete()

    def test_full_workflow(self):
        """Test complete workflow: add words, process frame, get text"""
        # Step 1: Add words
        response = self.client.post(
            reverse('whorf:add_word'),
            {'words': 'hello world'}
        )
        self.assertEqual(response.status_code, 200)

        # Step 2: Get text to verify
        response = self.client.get(reverse('whorf:get_text'))
        data = json.loads(response.content)
        self.assertEqual(data['text'], 'hello world')

        # Step 3: Process a frame
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        img[40:60, 40:60] = 100
        success, buffer = cv2.imencode('.jpg', img)
        img_base64 = base64.b64encode(buffer).decode()

        response = self.client.post(
            reverse('whorf:process_frame'),
            {'frame': f"data:image/jpeg;base64,{img_base64}"}
        )
        data = json.loads(response.content)
        self.assertTrue(data['success'])
        self.assertEqual(data['word_count'], 2)

    def test_url_routing(self):
        """Test that all URLs resolve correctly"""
        urls = [
            'whorf:live',
            'whorf:settings',
            'whorf:process_frame',
            'whorf:add_word',
            'whorf:get_text',
        ]

        for url_name in urls:
            url = reverse(url_name)
            self.assertIsNotNone(url)
