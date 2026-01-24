"""
Whorf Real-Time Rendering Engine

This module provides optimized rendering functions for the Whorf live video installation.
It transforms video frames into text-based portraits using captured speech, with a focus
on real-time performance.

Based on the ergot rendering engine but streamlined for speed:
- Resolution downscaling for faster processing
- Simplified pixelation algorithm
- Optional transparency for tonal variation
- Optimized font loading and caching

Key optimizations:
- Process at reduced resolution (configurable scale)
- Skip expensive features (dithering, multipass)
- Simple per-pixel character placement
- Efficient numpy/OpenCV operations

Functions:
    - render_realtime_frame: Main rendering function for video frames
    - numpy_to_pil: Convert OpenCV frame to PIL Image
    - pil_to_base64: Convert PIL Image to base64 for web transmission
"""

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import logging

# Configure logging for debugging
logger = logging.getLogger(__name__)

# Font cache to avoid reloading font on every frame
_font_cache = {}


def _get_cached_font(font_size):
    """
    Get a cached font or load and cache it if not already loaded.

    This dramatically improves performance by avoiding font file I/O on every frame.
    Fonts are cached by size, so different sizes are loaded only once each.

    Args:
        font_size (int): Font size in pixels

    Returns:
        ImageFont: Cached or newly loaded font object
    """
    if font_size not in _font_cache:
        try:
            # Try to load system font (macOS path)
            _font_cache[font_size] = ImageFont.truetype(
                '/System/Library/Fonts/Supplemental/Arial Bold.ttf',
                font_size
            )
        except:
            # Fallback to default font if system font not available
            _font_cache[font_size] = ImageFont.load_default()

    return _font_cache[font_size]


def render_realtime_frame(frame_array, text, settings):
    """
    Render a video frame with text overlay in real-time.

    This is the main rendering function for the Whorf installation. It transforms
    a webcam frame into a text-based portrait using the provided text buffer.

    Processing Pipeline:
    1. Color conversion (BGR → RGB → Grayscale)
    2. Optional resolution downscaling for speed
    3. Contrast adjustment
    4. Edge detection (NEW: emphasizes body contours for better definition)
    5. Pixelation (downsample then render at pixel blocks)
    6. Character placement based on brightness
    7. Optional transparency for tonal variation
    8. Upscale to original resolution if needed

    Performance optimizations:
    - Process at reduced resolution (configured via settings.resolution_scale)
    - Skip bright pixels above threshold (less text to render)
    - Simple single-pass rendering
    - Efficient numpy operations for image processing

    Args:
        frame_array (numpy.ndarray): Video frame from OpenCV (BGR format, shape: H x W x 3)
        text (str): Text buffer to use for rendering (from speech recognition)
        settings (InstallationSettings): Configuration object with rendering parameters

    Returns:
        PIL.Image: Rendered frame as RGB image

    Raises:
        Exception: Returns error image with message if rendering fails

    Example:
        >>> frame = cv2.VideoCapture(0).read()[1]
        >>> text = "hello world this is a test"
        >>> settings = InstallationSettings.get_active()
        >>> rendered = render_realtime_frame(frame, text, settings)
    """
    try:
        # ============================================================
        # STEP 1: Color Conversion - BGR to RGB
        # ============================================================
        # OpenCV uses BGR format, convert to RGB for PIL compatibility
        frame_rgb = cv2.cvtColor(frame_array, cv2.COLOR_BGR2RGB)

        # ============================================================
        # STEP 2: Resolution Downscaling (if enabled)
        # ============================================================
        # Process at reduced resolution for speed, then upscale later
        # Example: 0.5 scale = process at half resolution (4x faster)
        if settings.resolution_scale < 1.0:
            height, width = frame_rgb.shape[:2]
            new_width = int(width * settings.resolution_scale)
            new_height = int(height * settings.resolution_scale)
            frame_rgb = cv2.resize(frame_rgb, (new_width, new_height), interpolation=cv2.INTER_LINEAR)

        # ============================================================
        # STEP 3: Convert to Grayscale
        # ============================================================
        # Text rendering works with brightness values, so convert to grayscale
        gray = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2GRAY)

        # ============================================================
        # STEP 4: Contrast Adjustment
        # ============================================================
        # Apply contrast multiplier to make shapes more distinct
        # 1.0 = original, >1.0 = more contrast, <1.0 = less contrast
        if settings.contrast_factor != 1.0:
            gray = np.clip(gray * settings.contrast_factor, 0, 255).astype(np.uint8)

        # ============================================================
        # STEP 4.5: Edge Detection for Body Definition (NEW FEATURE)
        # ============================================================
        # Apply edge detection to emphasize body contours and shapes
        # This significantly improves recognition of bodies, faces, and limbs
        # by making edges darker, which causes more text to be rendered on them
        #
        # WHY: Human perception relies heavily on edges to recognize shapes.
        # By emphasizing edges with more text, viewers can more easily see
        # bodies, faces, arms, legs, and distinguish people from background.
        #
        # ALGORITHM:
        # 1. Gaussian blur - reduces noise that would create false edges
        # 2. Canny edge detection - finds strong gradients (body contours)
        # 3. Dilation - thickens edges slightly for visibility
        # 4. Combine - darkens the grayscale image along detected edges

        # Step 1: Apply Gaussian blur to reduce noise
        # (3x3) kernel is small enough to preserve edge sharpness
        blurred = cv2.GaussianBlur(gray, (3, 3), 0)

        # Step 2: Detect edges using Canny edge detection
        # Parameters: lower_threshold=50, upper_threshold=150
        # - Picks up strong edges (body outlines, facial features)
        # - Ignores weak edges (texture, noise)
        edges = cv2.Canny(blurred, 50, 150)

        # Step 3: Dilate edges slightly to make them more visible
        # Creates 2x2 structuring element and dilates once
        # Result: edges become 2-3 pixels wide instead of 1 pixel
        kernel = np.ones((2, 2), np.uint8)
        edges = cv2.dilate(edges, kernel, iterations=1)

        # Step 4: Combine edges with original grayscale
        # Make edges much darker so they get more text rendered on them
        edge_emphasis = 0.6  # How much to emphasize edges (0=none, 1=maximum)
                             # 0.6 = darkens edges by 60% of their intensity

        # Convert to float for precise subtraction
        gray = gray.astype(np.float32)

        # Where edges exist (value=255), darken the grayscale by edge_emphasis
        # Example: gray=150, edge=255 → new_gray = 150 - (255 * 0.6) = -3 → clipped to 0
        # This makes edges very dark, ensuring text appears on body contours
        gray = gray - (edges.astype(np.float32) * edge_emphasis)

        # Clip to valid range and convert back to uint8
        gray = np.clip(gray, 0, 255).astype(np.uint8)

        # ============================================================
        # STEP 5: Pixelation - Downsample to Pixel Blocks
        # ============================================================
        # Divide image into blocks of size pixel_size x pixel_size
        # Each block will be represented by one character
        pixel_size = settings.pixel_size
        h, w = gray.shape
        small_h = max(1, h // pixel_size)  # Number of blocks vertically
        small_w = max(1, w // pixel_size)  # Number of blocks horizontally

        # Downsample using area interpolation (averages pixel blocks)
        # This gives us the average brightness for each block
        small = cv2.resize(gray, (small_w, small_h), interpolation=cv2.INTER_AREA)

        # ============================================================
        # STEP 6: Create Output Image
        # ============================================================
        # Create white background image sized to fit all pixel blocks
        output_height = small_h * pixel_size
        output_width = small_w * pixel_size
        output = Image.new('RGB', (output_width, output_height), 'white')

        # Create drawing context (with or without alpha channel)
        draw = ImageDraw.Draw(output, 'RGBA' if settings.enable_transparency else 'RGB')

        # ============================================================
        # STEP 7: Get Cached Font
        # ============================================================
        # Use cached font to avoid expensive disk I/O on every frame
        font = _get_cached_font(settings.font_size)

        # ============================================================
        # STEP 8: Prepare Text Buffer
        # ============================================================
        # Use default text if buffer is empty
        if not text:
            text = "listening..."

        # Initialize text index for cycling through characters
        text_index = 0
        text_len = len(text)

        # ============================================================
        # STEP 9: Render Characters for Each Pixel Block
        # ============================================================
        # Iterate through each block in row-major order
        for row in range(small_h):
            for col in range(small_w):
                # Get average brightness for this block
                brightness = small[row, col]

                # Skip very bright pixels (background)
                # Only render text on darker areas
                if brightness > settings.threshold:
                    continue

                # ============================================================
                # Get Next Character from Text Buffer
                # ============================================================
                # Cycle through text buffer, wrapping around at the end
                if text_index >= text_len:
                    text_index = 0
                char = text[text_index]
                text_index += 1

                # ============================================================
                # Calculate Character Position
                # ============================================================
                # Base position (top-left of pixel block)
                x = col * pixel_size
                y = row * pixel_size

                # Get character dimensions for alignment
                bbox = draw.textbbox((0, 0), char, font=font)
                char_width = bbox[2] - bbox[0]
                char_height = bbox[3] - bbox[1]

                # Adjust position based on text alignment setting
                if settings.text_alignment == 'center':
                    # Center character within pixel block
                    x += (pixel_size - char_width) // 2
                    y += (pixel_size - char_height) // 2
                elif settings.text_alignment == 'right':
                    # Right-align character within pixel block
                    x += pixel_size - char_width
                    y += (pixel_size - char_height) // 2
                else:  # left alignment
                    # Left-align, vertically center
                    y += (pixel_size - char_height) // 2

                # ============================================================
                # Calculate Character Color/Alpha
                # ============================================================
                # Base darkness from brightness (darker pixels = more visible text)
                darkness = 255 - brightness

                if settings.enable_transparency:
                    # Use alpha channel for smooth tonal variation
                    # More transparent on brighter areas, opaque on darker areas
                    alpha = int(darkness)
                    color = (0, 0, 0, alpha)  # Black with variable alpha
                else:
                    # Use grayscale value for tonal variation
                    # Lighter gray on brighter areas, darker on darker areas
                    gray_val = 255 - int(darkness)
                    color = (gray_val, gray_val, gray_val)

                # ============================================================
                # Draw Character
                # ============================================================
                draw.text((x, y), char, font=font, fill=color)

        # ============================================================
        # STEP 10: Upscale to Original Resolution (if needed)
        # ============================================================
        # If we downscaled for processing, upscale back to original size
        if settings.resolution_scale < 1.0:
            orig_height, orig_width = frame_array.shape[:2]
            output = output.resize((orig_width, orig_height), Image.LANCZOS)

        return output

    except Exception as e:
        # ============================================================
        # Error Handling
        # ============================================================
        # Log error with full details
        logger.error(f"Rendering error: {e}")

        # Return a simple error image so the stream doesn't break
        error_img = Image.new('RGB', (640, 480), 'black')
        draw = ImageDraw.Draw(error_img)
        draw.text((20, 20), f"Rendering error: {str(e)}", fill='white')
        return error_img


def numpy_to_pil(frame_array):
    """
    Convert OpenCV/numpy frame to PIL Image.

    Helper function to convert between OpenCV (numpy array) and PIL image formats.
    Handles BGR to RGB color space conversion.

    Args:
        frame_array (numpy.ndarray): OpenCV frame in BGR format (shape: H x W x 3)

    Returns:
        PIL.Image: RGB image

    Example:
        >>> frame = cv2.VideoCapture(0).read()[1]
        >>> pil_img = numpy_to_pil(frame)
    """
    # Convert BGR (OpenCV format) to RGB (PIL format)
    rgb = cv2.cvtColor(frame_array, cv2.COLOR_BGR2RGB)

    # Create PIL Image from numpy array
    return Image.fromarray(rgb)


def pil_to_base64(pil_image):
    """
    Convert PIL Image to base64-encoded data URL for web transmission.

    Encodes a PIL Image as JPEG with quality 85 and wraps it in a data URL
    suitable for embedding in HTML or sending via JSON to the browser.

    Args:
        pil_image (PIL.Image): Image to encode

    Returns:
        str: Base64-encoded data URL (format: "data:image/jpeg;base64,...")

    Example:
        >>> img = Image.new('RGB', (100, 100), 'white')
        >>> data_url = pil_to_base64(img)
        >>> print(data_url[:30])
        "data:image/jpeg;base64,/9j/4A"
    """
    import io
    import base64

    # Create in-memory binary stream
    buffer = io.BytesIO()

    # Save image as JPEG to buffer (quality 85 = good balance of size/quality)
    pil_image.save(buffer, format='JPEG', quality=85)

    # Encode buffer contents as base64 string
    img_str = base64.b64encode(buffer.getvalue()).decode()

    # Return as data URL for direct embedding in HTML/JSON
    return f"data:image/jpeg;base64,{img_str}"
