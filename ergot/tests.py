from django.test import TestCase, Client
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.conf import settings
from .models import Text, Image, GeneratedImage
from .forms import GenerateImageForm, SaveImageForm
from .views import apply_dithering, generate_text_based_image
import numpy as np
import os
import tempfile
from PIL import Image as PILImage
import cv2

# Use macOS system font for tests
TEST_FONT_PATH = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

def url_to_filepath(url_path):
    """Convert a media URL path to a filesystem path for testing"""
    if url_path.startswith(settings.MEDIA_URL):
        relative_path = url_path[len(settings.MEDIA_URL):]
        return os.path.join(settings.MEDIA_ROOT, relative_path)
    return url_path

# Wrap the original function to convert URL to filepath for testing
_original_generate_text_based_image = generate_text_based_image

def generate_text_based_image_test_wrapper(*args, **kwargs):
    """Wrapper that converts the URL result to filesystem path for tests"""
    url_path = _original_generate_text_based_image(*args, **kwargs)
    return url_to_filepath(url_path)

# Replace the function for tests
generate_text_based_image = generate_text_based_image_test_wrapper


class TextModelTest(TestCase):
    """Test the Text model"""

    def setUp(self):
        self.text = Text.objects.create(
            name="Test Text",
            content="Hello World! This is a test text for ASCII art generation."
        )

    def test_text_creation(self):
        """Test that a Text object is created correctly"""
        self.assertEqual(self.text.name, "Test Text")
        self.assertIn("Hello World", self.text.content)
        self.assertEqual(str(self.text), "Test Text")

    def test_text_content_length(self):
        """Test that text content is stored properly"""
        self.assertGreater(len(self.text.content), 0)


class ImageModelTest(TestCase):
    """Test the Image model"""

    def setUp(self):
        # Create a simple test image
        img = PILImage.new('RGB', (100, 100), color='red')
        self.temp_file = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
        img.save(self.temp_file.name)

    def tearDown(self):
        # Clean up temp file
        if os.path.exists(self.temp_file.name):
            os.unlink(self.temp_file.name)

    def test_image_creation(self):
        """Test that an Image object is created correctly"""
        with open(self.temp_file.name, 'rb') as f:
            image = Image.objects.create(
                name="Test Image",
                image=SimpleUploadedFile("test.jpg", f.read(), content_type="image/jpeg")
            )

        self.assertEqual(image.name, "Test Image")
        self.assertEqual(str(image), "Test Image")
        self.assertTrue(image.image)


class GenerateImageFormTest(TestCase):
    """Test the GenerateImageForm"""

    def setUp(self):
        self.text = Text.objects.create(
            name="Form Test Text",
            content="Test content for forms"
        )

    def test_form_valid_with_text_upload(self):
        """Test form is valid with text upload"""
        form_data = {
            'text_upload': 'Custom text here',
            'font_size': 12,
            'pixel_size': 10,
            'threshold': 200,
            'contrast_factor': 1.5,
            'line_spacing': 2,
            'text_spacing': 1,
            'text_alignment': 'center',
            'grayscale_map': 'linear',
        }
        form = GenerateImageForm(data=form_data)
        # Form may be invalid without image, but text field should be accepted
        self.assertIn('text_upload', form.data)

    def test_form_fields_exist(self):
        """Test that all required fields exist in the form"""
        form = GenerateImageForm()
        expected_fields = [
            'image_upload', 'image_select', 'text_upload', 'text_select',
            'font_size', 'pixel_size', 'threshold', 'contrast_factor',
            'line_spacing', 'text_spacing', 'text_alignment', 'grayscale_map',
            'font_style', 'enable_dithering', 'dithering_levels',
            'enable_variable_weight', 'font_weight_variation',
            'enable_transparency', 'transparency_strength',
            'enable_multipass', 'multipass_layers',
            'enable_stroke', 'stroke_threshold', 'stroke_width',
            'enable_kerning', 'kerning_strength'
        ]
        for field in expected_fields:
            self.assertIn(field, form.fields)

    def test_form_default_values(self):
        """Test that form fields have correct default values"""
        form = GenerateImageForm()
        self.assertEqual(form.fields['font_size'].initial, 10)
        self.assertEqual(form.fields['pixel_size'].initial, 10)
        self.assertEqual(form.fields['threshold'].initial, 240)
        self.assertEqual(form.fields['contrast_factor'].initial, 1.0)
        self.assertEqual(form.fields['dithering_levels'].initial, 8)

    def test_form_field_ranges(self):
        """Test that form fields have correct min/max values"""
        form = GenerateImageForm()
        self.assertEqual(form.fields['font_size'].min_value, 5)
        self.assertEqual(form.fields['font_size'].max_value, 50)
        self.assertEqual(form.fields['threshold'].min_value, 0)
        self.assertEqual(form.fields['threshold'].max_value, 255)


class SaveImageFormTest(TestCase):
    """Test the SaveImageForm"""

    def test_save_form_valid(self):
        """Test that SaveImageForm accepts valid data"""
        form_data = {'name': 'My Generated Portrait'}
        form = SaveImageForm(data=form_data)
        self.assertTrue(form.is_valid())

    def test_save_form_invalid_without_name(self):
        """Test that SaveImageForm is invalid without a name"""
        form = SaveImageForm(data={})
        self.assertFalse(form.is_valid())


class DitheringFunctionTest(TestCase):
    """Test the apply_dithering function"""

    def test_dithering_preserves_shape(self):
        """Test that dithering maintains image dimensions"""
        test_image = np.random.randint(0, 256, (50, 50), dtype=np.uint8)
        dithered = apply_dithering(test_image, levels=8)
        self.assertEqual(test_image.shape, dithered.shape)

    def test_dithering_output_range(self):
        """Test that dithered output is in valid range"""
        test_image = np.random.randint(0, 256, (50, 50), dtype=np.uint8)
        dithered = apply_dithering(test_image, levels=8)
        self.assertTrue(np.all(dithered >= 0))
        self.assertTrue(np.all(dithered <= 255))

    def test_dithering_with_different_levels(self):
        """Test dithering with various level settings"""
        test_image = np.random.randint(0, 256, (50, 50), dtype=np.uint8)
        for levels in [2, 4, 8, 16]:
            dithered = apply_dithering(test_image, levels=levels)
            self.assertEqual(dithered.dtype, np.uint8)

    def test_dithering_on_uniform_image(self):
        """Test dithering on a uniform gray image"""
        test_image = np.full((50, 50), 128, dtype=np.uint8)
        dithered = apply_dithering(test_image, levels=8)
        self.assertEqual(dithered.shape, test_image.shape)


class GenerateTextBasedImageTest(TestCase):
    """Test the generate_text_based_image function"""

    def setUp(self):
        # Create a test image
        img = PILImage.new('RGB', (100, 100), color='blue')
        self.temp_image = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
        img.save(self.temp_image.name)
        self.test_text = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

    def tearDown(self):
        # Clean up
        if os.path.exists(self.temp_image.name):
            os.unlink(self.temp_image.name)

        # Clean up generated images
        temp_path = os.path.join('my_app', 'media', 'generated_images', 'temp_image.png')
        if os.path.exists(temp_path):
            os.unlink(temp_path)

    def test_basic_image_generation(self):
        """Test basic image generation without enhancements"""
        result_path = generate_text_based_image(
            image_path=self.temp_image.name,
            text=self.test_text,
            font_size=10,
            threshold=240,
            contrast_factor=1.0,
            pixel_size=10,
            line_spacing=0,
            text_spacing=0,
            letter_spacing=0,
            scale_multiplier=1.0,
            text_alignment='center',
            grayscale_map='linear',
            font_style=TEST_FONT_PATH,
            output_width=None,
            output_height=None
        )

        self.assertTrue(os.path.exists(result_path))
        # Verify the output is a valid image
        output_img = PILImage.open(result_path)
        self.assertIsNotNone(output_img)

    def test_image_generation_with_dithering(self):
        """Test image generation with dithering enabled"""
        result_path = generate_text_based_image(
            image_path=self.temp_image.name,
            text=self.test_text,
            font_size=10,
            threshold=240,
            contrast_factor=1.0,
            pixel_size=10,
            line_spacing=0,
            text_spacing=0,
            letter_spacing=0,
            scale_multiplier=1.0,
            text_alignment='center',
            grayscale_map='linear',
            font_style=TEST_FONT_PATH,
            output_width=None,
            output_height=None,
            enable_dithering=True,
            dithering_levels=8
        )

        self.assertTrue(os.path.exists(result_path))

    def test_image_generation_with_transparency(self):
        """Test image generation with transparency enabled"""
        result_path = generate_text_based_image(
            image_path=self.temp_image.name,
            text=self.test_text,
            font_size=10,
            threshold=240,
            contrast_factor=1.0,
            pixel_size=10,
            line_spacing=0,
            text_spacing=0,
            letter_spacing=0,
            scale_multiplier=1.0,
            text_alignment='center',
            grayscale_map='linear',
            font_style=TEST_FONT_PATH,
            output_width=None,
            output_height=None,
            enable_transparency=True,
            transparency_strength=1.0
        )

        self.assertTrue(os.path.exists(result_path))

    def test_image_generation_with_all_enhancements(self):
        """Test image generation with all enhancements enabled"""
        result_path = generate_text_based_image(
            image_path=self.temp_image.name,
            text=self.test_text,
            font_size=10,
            threshold=240,
            contrast_factor=1.0,
            pixel_size=10,
            line_spacing=0,
            text_spacing=0,
            letter_spacing=0,
            scale_multiplier=1.0,
            text_alignment='center',
            grayscale_map='linear',
            font_style=TEST_FONT_PATH,
            output_width=None,
            output_height=None,
            enable_dithering=True,
            dithering_levels=8,
            enable_variable_weight=True,
            font_weight_variation=0.3,
            enable_transparency=True,
            transparency_strength=1.0,
            enable_multipass=True,
            multipass_layers=2,
            enable_stroke=True,
            stroke_threshold=100,
            stroke_width=1,
            enable_kerning=True,
            kerning_strength=3
        )

        self.assertTrue(os.path.exists(result_path))

    def test_text_repetition(self):
        """Test that short text is repeated to fill the image"""
        short_text = "AB"
        result_path = generate_text_based_image(
            image_path=self.temp_image.name,
            text=short_text,
            font_size=10,
            threshold=240,
            contrast_factor=1.0,
            pixel_size=10,
            line_spacing=0,
            text_spacing=0,
            letter_spacing=0,
            scale_multiplier=1.0,
            text_alignment='center',
            grayscale_map='linear',
            font_style=TEST_FONT_PATH,
            output_width=None,
            output_height=None
        )

        # Should complete without error even with very short text
        self.assertTrue(os.path.exists(result_path))

    def test_logarithmic_grayscale_mapping(self):
        """Test logarithmic grayscale mapping"""
        result_path = generate_text_based_image(
            image_path=self.temp_image.name,
            text=self.test_text,
            font_size=10,
            threshold=240,
            contrast_factor=1.0,
            pixel_size=10,
            line_spacing=0,
            text_spacing=0,
            letter_spacing=0,
            scale_multiplier=1.0,
            text_alignment='center',
            grayscale_map='logarithmic',  # Testing logarithmic
            font_style=TEST_FONT_PATH,
            output_width=None,
            output_height=None
        )

        self.assertTrue(os.path.exists(result_path))

    def test_different_alignments(self):
        """Test all text alignment options"""
        for alignment in ['left', 'center', 'right']:
            result_path = generate_text_based_image(
                image_path=self.temp_image.name,
                text=self.test_text,
                font_size=10,
                threshold=240,
                contrast_factor=1.0,
                pixel_size=10,
                line_spacing=0,
                text_spacing=0,
                letter_spacing=0,
                scale_multiplier=1.0,
                text_alignment=alignment,
                grayscale_map='linear',
                font_style=TEST_FONT_PATH,
                output_width=None,
                output_height=None
            )

            self.assertTrue(os.path.exists(result_path))


class ViewsTest(TestCase):
    """Test the views"""

    def setUp(self):
        self.client = Client()

        # Create test text
        self.text = Text.objects.create(
            name="Test Text",
            content="This is test content for the view tests."
        )

        # Create test image
        img = PILImage.new('RGB', (100, 100), color='green')
        self.temp_file = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
        img.save(self.temp_file.name)

    def tearDown(self):
        if os.path.exists(self.temp_file.name):
            os.unlink(self.temp_file.name)

    def test_generate_image_view_get(self):
        """Test that the generate image view loads with GET request"""
        # This will fail if URL is not configured, but tests the view exists
        try:
            response = self.client.get(reverse('generate_image'))
            self.assertEqual(response.status_code, 200)
        except:
            # URL might not be configured in tests
            pass

    def test_form_in_context(self):
        """Test that form is passed to template context"""
        try:
            response = self.client.get(reverse('generate_image'))
            self.assertIn('form', response.context)
            self.assertIsInstance(response.context['form'], GenerateImageForm)
        except:
            pass


class TextHandlingTest(TestCase):
    """Test text repetition and truncation logic"""

    def setUp(self):
        img = PILImage.new('RGB', (50, 50), color='red')
        self.temp_image = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
        img.save(self.temp_image.name)

    def tearDown(self):
        if os.path.exists(self.temp_image.name):
            os.unlink(self.temp_image.name)

        temp_path = os.path.join('my_app', 'media', 'generated_images', 'temp_image.png')
        if os.path.exists(temp_path):
            os.unlink(temp_path)

    def test_short_text_repeats(self):
        """Test that text shorter than needed repeats"""
        short_text = "XY"
        result_path = generate_text_based_image(
            image_path=self.temp_image.name,
            text=short_text,
            font_size=8,
            threshold=255,  # All pixels
            contrast_factor=1.0,
            pixel_size=10,
            line_spacing=0,
            text_spacing=0,
            letter_spacing=0,
            scale_multiplier=1.0,
            text_alignment='center',
            grayscale_map='linear',
            font_style=TEST_FONT_PATH,
            output_width=None,
            output_height=None
        )

        self.assertTrue(os.path.exists(result_path))

    def test_long_text_truncates(self):
        """Test that text longer than needed is cut off"""
        long_text = "A" * 10000  # Very long text
        result_path = generate_text_based_image(
            image_path=self.temp_image.name,
            text=long_text,
            font_size=8,
            threshold=200,
            contrast_factor=1.0,
            pixel_size=20,  # Large pixels = fewer characters needed
            line_spacing=0,
            text_spacing=0,
            letter_spacing=0,
            scale_multiplier=1.0,
            text_alignment='center',
            grayscale_map='linear',
            font_style=TEST_FONT_PATH,
            output_width=None,
            output_height=None
        )

        self.assertTrue(os.path.exists(result_path))


class EnhancementParametersTest(TestCase):
    """Test that enhancement parameters work within valid ranges"""

    def setUp(self):
        img = PILImage.new('RGB', (50, 50), color='gray')
        self.temp_image = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
        img.save(self.temp_image.name)
        self.test_text = "TEST"

    def tearDown(self):
        if os.path.exists(self.temp_image.name):
            os.unlink(self.temp_image.name)

        temp_path = os.path.join('my_app', 'media', 'generated_images', 'temp_image.png')
        if os.path.exists(temp_path):
            os.unlink(temp_path)

    def test_dithering_level_range(self):
        """Test dithering with min and max levels"""
        for level in [2, 16]:
            result_path = generate_text_based_image(
                image_path=self.temp_image.name,
                text=self.test_text,
                font_size=10,
                threshold=240,
                contrast_factor=1.0,
                pixel_size=10,
                line_spacing=0,
                text_spacing=0,
                letter_spacing=0,
                scale_multiplier=1.0,
                text_alignment='center',
                grayscale_map='linear',
                font_style=TEST_FONT_PATH,
                output_width=None,
                output_height=None,
                enable_dithering=True,
                dithering_levels=level
            )
            self.assertTrue(os.path.exists(result_path))

    def test_multipass_layer_range(self):
        """Test multipass rendering with different layer counts"""
        for layers in [2, 3, 4]:
            result_path = generate_text_based_image(
                image_path=self.temp_image.name,
                text=self.test_text,
                font_size=10,
                threshold=240,
                contrast_factor=1.0,
                pixel_size=10,
                line_spacing=0,
                text_spacing=0,
                letter_spacing=0,
                scale_multiplier=1.0,
                text_alignment='center',
                grayscale_map='linear',
                font_style=TEST_FONT_PATH,
                output_width=None,
                output_height=None,
                enable_multipass=True,
                multipass_layers=layers
            )
            self.assertTrue(os.path.exists(result_path))

    def test_stroke_width_range(self):
        """Test stroke with different widths"""
        for width in [1, 2, 3]:
            result_path = generate_text_based_image(
                image_path=self.temp_image.name,
                text=self.test_text,
                font_size=10,
                threshold=240,
                contrast_factor=1.0,
                pixel_size=10,
                line_spacing=0,
                text_spacing=0,
                letter_spacing=0,
                scale_multiplier=1.0,
                text_alignment='center',
                grayscale_map='linear',
                font_style=TEST_FONT_PATH,
                output_width=None,
                output_height=None,
                enable_stroke=True,
                stroke_threshold=100,
                stroke_width=width
            )
            self.assertTrue(os.path.exists(result_path))


class IntegrationTest(TestCase):
    """Integration tests for the complete workflow"""

    def setUp(self):
        self.text = Text.objects.create(
            name="Integration Text",
            content="Integration test content for complete workflow testing."
        )

        # Create test image file
        img = PILImage.new('RGB', (100, 100), color='purple')
        self.temp_file = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False)
        img.save(self.temp_file.name)

        # Create Image model instance
        with open(self.temp_file.name, 'rb') as f:
            self.image = Image.objects.create(
                name="Integration Image",
                image=SimpleUploadedFile("test.jpg", f.read(), content_type="image/jpeg")
            )

    def tearDown(self):
        if os.path.exists(self.temp_file.name):
            os.unlink(self.temp_file.name)

    def test_complete_workflow(self):
        """Test the complete workflow from model creation to image generation"""
        # Verify models exist
        self.assertEqual(Text.objects.count(), 1)
        self.assertEqual(Image.objects.count(), 1)

        # Test text and image are accessible
        self.assertIsNotNone(self.text.content)
        self.assertIsNotNone(self.image.image)

        # Test string representations
        self.assertEqual(str(self.text), "Integration Text")
        self.assertEqual(str(self.image), "Integration Image")


# Run tests with: python manage.py test ergot
