from django.db import models
from django.utils import timezone

class Text(models.Model):
    name = models.CharField(max_length=255)  # Name of the text
    content = models.TextField()  # Actual text content

    def __str__(self):
        return self.name


class Image(models.Model):
    name = models.CharField(max_length=255)  # Name of the image
    image = models.ImageField(upload_to='uploaded_images/')  # Image stored in media folder

    def __str__(self):
        return self.name


class GeneratedImage(models.Model):
    name = models.CharField(max_length=255)  # Name of the generated image
    image = models.ImageField(upload_to='generated_images/')  # Generated image stored in media folder
    original_image = models.ForeignKey(Image, on_delete=models.CASCADE, null=True, blank=True)  # Reference to original image
    text = models.ForeignKey(Text, on_delete=models.CASCADE, null=True, blank=True)  # Reference to text used
    font_size = models.IntegerField(default=10)  # Font size
    pixel_size = models.IntegerField(default=10)  # Pixel size
    threshold = models.IntegerField(default=240)  # Threshold for non-white pixels
    contrast_factor = models.FloatField(default=1.0)  # Contrast adjustment factor
    line_spacing = models.IntegerField(default=0)  # Vertical spacing between lines
    text_spacing = models.IntegerField(default=0)  # Horizontal spacing between characters
    text_alignment = models.CharField(max_length=20, default='center')  # Text alignment
    grayscale_map = models.CharField(max_length=20, default='linear')  # Grayscale mapping type
    created_at = models.DateTimeField(default=timezone.now)  # When the image was created

    def __str__(self):
        return self.name