"""
Whorf Application Models

This module defines the database models for the Whorf real-time video installation.
Whorf captures live video and speech, using spoken words to create text-based portraits.

Models:
    - ConversationWord: Stores individual words from captured speech in a rolling buffer
    - InstallationSettings: Configuration parameters for rendering and performance
"""

from django.db import models
from django.utils import timezone
import datetime


class ConversationWord(models.Model):
    """
    Stores individual words from captured speech for the rolling buffer.

    This model maintains a time-based buffer of spoken words that are used
    to render the live video feed. Words are automatically cleaned up after
    a configurable age (default 10 minutes) to prevent database bloat.

    Attributes:
        word (str): Individual word captured from speech recognition (max 100 chars)
        timestamp (datetime): When the word was captured, defaults to current time

    Meta:
        ordering: Most recent words first (descending timestamp)
        indexes: Optimized for timestamp-based queries

    Example:
        >>> ConversationWord.objects.create(word="hello")
        >>> recent = ConversationWord.get_recent_text(max_words=100)
        >>> ConversationWord.cleanup_old(max_age_seconds=600)
    """

    # The individual word captured from speech recognition
    word = models.CharField(max_length=100)

    # Timestamp when the word was captured - used for rolling buffer and cleanup
    timestamp = models.DateTimeField(default=timezone.now)

    class Meta:
        # Order by most recent first for efficient retrieval
        ordering = ['-timestamp']
        # Index on timestamp for fast queries filtering by time range
        indexes = [
            models.Index(fields=['-timestamp']),
        ]

    def __str__(self):
        """String representation showing word and timestamp"""
        return f"{self.word} ({self.timestamp})"

    @classmethod
    def get_recent_text(cls, max_words=500, max_age_seconds=600):
        """
        Get recent words as a single string for rendering.

        Retrieves words within the specified time window and word limit,
        joining them into a single string suitable for text rendering.
        Words are returned in chronological order (oldest to newest).

        Args:
            max_words (int): Maximum number of words to retrieve (default: 500)
            max_age_seconds (int): Maximum age of words in seconds (default: 600 = 10 minutes)

        Returns:
            str: Space-separated string of recent words in chronological order

        Example:
            >>> text = ConversationWord.get_recent_text(max_words=100, max_age_seconds=300)
            >>> print(text)
            "hello world this is a test"
        """
        # Calculate the cutoff time - only get words newer than this
        cutoff_time = timezone.now() - datetime.timedelta(seconds=max_age_seconds)

        # Query words within time window, limited by max_words
        # Results come in reverse chronological order due to Meta.ordering
        words = cls.objects.filter(timestamp__gte=cutoff_time)[:max_words]

        # Reverse to get chronological order (oldest to newest) and join with spaces
        return ' '.join([w.word for w in reversed(words)])

    @classmethod
    def cleanup_old(cls, max_age_seconds=600):
        """
        Remove words older than the specified age to prevent database bloat.

        This should be called periodically (e.g., after adding new words)
        to maintain a rolling buffer and keep the database size manageable.

        Args:
            max_age_seconds (int): Delete words older than this (default: 600 = 10 minutes)

        Returns:
            None

        Example:
            >>> ConversationWord.cleanup_old(max_age_seconds=300)  # Clean up words older than 5 minutes
        """
        # Calculate the cutoff time
        cutoff_time = timezone.now() - datetime.timedelta(seconds=max_age_seconds)

        # Delete all words older than the cutoff
        cls.objects.filter(timestamp__lt=cutoff_time).delete()


class InstallationSettings(models.Model):
    """
    Configuration settings for the live video installation.

    This model stores all rendering and performance parameters for the Whorf installation.
    Settings can be adjusted via the web interface to balance quality vs. performance.

    The settings are organized into categories:
    - Rendering: Visual appearance (font size, pixel size, contrast, etc.)
    - Performance: Speed and resource usage (FPS, resolution scaling)
    - Text Buffer: How many words to use and for how long
    - Feature Flags: Enable/disable expensive rendering features

    Attributes:
        name (str): Unique identifier for this settings profile (default: 'default')

        Rendering Settings:
            font_size (int): Size of rendered text in pixels (default: 8)
            pixel_size (int): Size of pixelation blocks (default: 15, larger = faster)
            threshold (int): Brightness threshold 0-255 (default: 240, higher = more text coverage)
            contrast_factor (float): Contrast multiplier (default: 1.0, >1.0 = more contrast)
            text_alignment (str): Text alignment within pixel blocks (default: 'center')

        Performance Settings:
            target_fps (int): Target frames per second (default: 12)
            resolution_scale (float): Processing resolution multiplier (default: 0.5 = half resolution)

        Text Buffer Settings:
            max_words (int): Maximum words in buffer (default: 500)
            buffer_age_seconds (int): Maximum age of words in seconds (default: 600 = 10 minutes)

        Feature Flags:
            enable_transparency (bool): Use transparency for tonal variation (default: True)
            enable_dithering (bool): Apply dithering (expensive, default: False)
            enable_multipass (bool): Use multipass rendering (expensive, default: False)

        Metadata:
            is_active (bool): Whether this settings profile is active
            created_at (datetime): When settings were created
            updated_at (datetime): When settings were last modified

    Example:
        >>> settings = InstallationSettings.get_active()
        >>> settings.contrast_factor = 1.4  # Increase contrast
        >>> settings.pixel_size = 10  # Smaller blocks for more detail
        >>> settings.save()
    """

    # Unique name for this settings profile
    name = models.CharField(max_length=200, unique=True, default='default')

    # ============================================================
    # RENDERING SETTINGS (optimized for real-time performance)
    # ============================================================

    # Font size in pixels for rendered text
    # Smaller = more detail, larger = more readable text
    font_size = models.IntegerField(default=8)

    # Size of pixelation blocks - controls level of abstraction
    # Smaller = more detail but slower, larger = faster but more abstract
    pixel_size = models.IntegerField(default=15)

    # Brightness threshold (0-255) - pixels darker than this get text
    # Lower = only darkest pixels get text, higher = more coverage
    threshold = models.IntegerField(default=240)

    # Contrast adjustment factor applied to image before rendering
    # 1.0 = original contrast, >1.0 = more contrast, <1.0 = less contrast
    contrast_factor = models.FloatField(default=1.0)

    # Text alignment within pixel blocks: 'left', 'center', or 'right'
    text_alignment = models.CharField(max_length=20, default='center')

    # ============================================================
    # PERFORMANCE SETTINGS
    # ============================================================

    # Target frames per second for video processing
    # Higher = smoother but more CPU intensive
    target_fps = models.IntegerField(default=12)

    # Resolution scale for processing (0.1 to 1.0)
    # Process at reduced resolution then upscale for speed
    # 0.5 = process at half resolution (4x faster)
    resolution_scale = models.FloatField(default=0.5)

    # ============================================================
    # TEXT BUFFER SETTINGS
    # ============================================================

    # Maximum number of words to keep in the rolling buffer
    max_words = models.IntegerField(default=500)

    # Maximum age of words in buffer (in seconds)
    # Words older than this are automatically cleaned up
    buffer_age_seconds = models.IntegerField(default=600)  # 10 minutes

    # ============================================================
    # FEATURE FLAGS (expensive features disabled by default)
    # ============================================================

    # Enable transparency for smooth tonal gradation
    # Adds alpha channel to text rendering for better quality
    enable_transparency = models.BooleanField(default=True)

    # Enable dithering for smoother gradients (expensive, disabled for real-time)
    enable_dithering = models.BooleanField(default=False)

    # Enable multipass rendering for better quality (expensive, disabled for real-time)
    enable_multipass = models.BooleanField(default=False)

    # Invert threshold logic for different lighting conditions
    # False (default): Text renders on bright pixels (bright body/dark background)
    # True: Text renders on dark pixels (dark body/bright background)
    invert_threshold = models.BooleanField(default=False)

    # ============================================================
    # METADATA
    # ============================================================

    # Whether this settings profile is currently active
    is_active = models.BooleanField(default=True)

    # Timestamp when settings were created
    created_at = models.DateTimeField(auto_now_add=True)

    # Timestamp when settings were last updated
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Installation Settings"

    def __str__(self):
        """String representation showing settings name"""
        return f"Settings: {self.name}"

    @classmethod
    def get_active(cls):
        """
        Get the active settings profile, creating default if needed.

        This is the primary way to retrieve settings for rendering.
        If no settings exist, a default profile is created automatically.

        Returns:
            InstallationSettings: The active settings profile

        Example:
            >>> settings = InstallationSettings.get_active()
            >>> print(settings.font_size)
            8
        """
        # Get or create the 'default' settings profile
        settings, created = cls.objects.get_or_create(
            name='default',
            defaults={'is_active': True}
        )
        return settings
