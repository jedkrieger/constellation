from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.contrib import messages
from.models import Text, Image, GeneratedImage
from.forms import GenerateImageForm, SaveImageForm
import cv2
import numpy as np
from PIL import Image as PILImage, ImageDraw, ImageFont
import os
import logging
import json
import base64
from io import BytesIO

# ============================================================================
# ERGOT VIEWS
# ============================================================================
# This module contains the core image processing logic and view handlers
# for the Ergot text portrait generator.
#
# Key components:
# - apply_dithering(): Floyd-Steinberg dithering algorithm
# - generate_text_based_image(): Main portrait generation function
# - generate_image_view(): Form handling and parameter collection
# - save_image_view(): Save generated portraits to database
# ============================================================================

logger = logging.getLogger(__name__)


# ============================================================================
# DITHERING ALGORITHM
# ============================================================================

def apply_dithering(image, levels=8):
    """
    Apply Floyd-Steinberg dithering for better tonal gradation.

    Floyd-Steinberg dithering is an error diffusion algorithm that reduces
    banding in quantized images by distributing quantization error to
    neighboring pixels. This creates the illusion of more tonal levels
    than are actually present.

    The algorithm works by:
    1. Quantizing each pixel to the nearest available level
    2. Calculating the quantization error (difference from original)
    3. Distributing 100% of the error to neighboring pixels in a pattern:
       - 7/16 to the right pixel
       - 3/16 to the bottom-left pixel
       - 5/16 to the bottom pixel
       - 1/16 to the bottom-right pixel

    Args:
        image (numpy.ndarray): Grayscale image as 2D array (0-255)
        levels (int): Number of quantization levels (2-16)
                     Lower = more aggressive dithering effect

    Returns:
        numpy.ndarray: Dithered grayscale image (0-255)

    Example:
        If levels=8, the 256 possible values are reduced to 8 levels:
        0, 36, 73, 109, 146, 182, 219, 255
        The dithering pattern creates the illusion of intermediate values.
    """
    height, width = image.shape
    img_float = image.astype(float).copy()  # Work in float for error accumulation

    # Calculate quantization step size
    # For levels=8: step = 256/8 = 32, so values snap to 0, 32, 64, 96...
    step = 256 / levels

    # Process pixels left-to-right, top-to-bottom
    # Stop one row early to avoid index errors when distributing error downward
    for y in range(height - 1):
        # Start at x=1 and stop at width-1 to avoid index errors at edges
        for x in range(1, width - 1):
            old_pixel = img_float[y, x]
            new_pixel = np.round(old_pixel / step) * step  # Quantize to nearest level
            img_float[y, x] = new_pixel
            error = old_pixel - new_pixel  # Calculate quantization error

            # Distribute error to neighbors using Floyd-Steinberg coefficients
            # This creates a dithering pattern that preserves average brightness
            img_float[y, x + 1] += error * 7/16      # Right
            img_float[y + 1, x - 1] += error * 3/16  # Bottom-left
            img_float[y + 1, x] += error * 5/16      # Bottom
            img_float[y + 1, x + 1] += error * 1/16  # Bottom-right

    # Clip values to valid range and convert back to uint8
    return np.clip(img_float, 0, 255).astype(np.uint8)

# ============================================================================
# MAIN PORTRAIT GENERATION FUNCTION
# ============================================================================

def render_text_based_image(image_path, text, font_size, threshold, contrast_factor, pixel_size,
                            line_spacing, text_spacing, letter_spacing, scale_multiplier, text_alignment, grayscale_map, font_style,
                            output_width, output_height, enable_dithering=False, dithering_levels=8,
                            enable_variable_weight=False, font_weight_variation=0.3,
                            enable_transparency=False, transparency_strength=1.0,
                            enable_multipass=False, multipass_layers=2,
                            enable_stroke=False, stroke_threshold=100, stroke_width=1,
                            enable_kerning=False, kerning_strength=3):
    """
    Render a text-based portrait and return the PIL Image object.

    This function contains the core rendering logic shared by both preview and HQ generation.
    It performs all the image processing and character rendering but does NOT save to disk.

    Args:
        Same as generate_text_based_image()

    Returns:
        PIL.Image: The rendered text portrait as a PIL Image object (grayscale)

    Note:
        This function is used by:
        - generate_text_based_image() - renders, saves to disk, returns URL
        - generate_preview_api() - renders, converts to base64, returns for display
    """

    # ========================================================================
    # STEP 1: IMAGE LOADING AND PREPROCESSING
    # ========================================================================

    # Load the source image and convert to grayscale
    # cv2.IMREAD_GRAYSCALE ensures we get a single-channel image (0-255)
    image = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)

    # Adjust contrast by multiplying all pixel values
    # contrast_factor > 1.0 increases contrast, < 1.0 decreases it
    # np.clip ensures values stay in valid 0-255 range
    image = np.clip(image * contrast_factor, 0, 255).astype(np.uint8)

    # Optional: Resize to specific output dimensions
    # Typically not used (output_width/output_height are None)
    # INTER_AREA interpolation is best for downscaling
    if output_width and output_height:
        image = cv2.resize(image, (output_width, output_height), interpolation=cv2.INTER_AREA)

    height, width = image.shape

    # ========================================================================
    # STEP 2: PIXELATION
    # ========================================================================
    # Pixelation creates the "blocks" that each character will occupy
    # This is what gives the portrait its characteristic blocky appearance
    # ========================================================================

    # Downsample to create pixel blocks
    # INTER_LINEAR (bilinear interpolation) smooths when downscaling
    small_image = cv2.resize(image, (width // pixel_size, height // pixel_size), interpolation=cv2.INTER_LINEAR)

    # Upsample back to original size using nearest-neighbor
    # INTER_NEAREST creates the blocky/pixelated effect
    # (Not used in final output, just for visualization/debugging)
    pixelated_image = cv2.resize(small_image, (width, height), interpolation=cv2.INTER_NEAREST)

    # ========================================================================
    # STEP 3: EXTRACT BRIGHTNESS VALUES AND CREATE MASK
    # ========================================================================

    # Get the downsampled grayscale values (one per pixel block)
    # This is our working array: each value represents a character to render
    grayscale_values = cv2.resize(small_image, (width // pixel_size, height // pixel_size))

    # Apply dithering if enabled
    # Dithering reduces banding and creates smoother tonal transitions
    if enable_dithering:
        grayscale_values = apply_dithering(grayscale_values, dithering_levels)

    # Create boolean mask: True where text should be rendered
    # Pixels darker than threshold get text, brighter ones stay blank
    # Lower threshold = more text coverage
    mask = grayscale_values < threshold

    # ========================================================================
    # STEP 4: GRAYSCALE MAPPING
    # ========================================================================
    # Remap brightness values to create different tonal effects
    # ========================================================================

    if grayscale_map == 'logarithmic':
        # Logarithmic mapping emphasizes darker tones
        # np.log1p(x) = log(1+x) avoids log(0) issues
        # Formula: log(1+x) / log(256) * 255
        # Effect: Compresses bright tones, expands dark tones
        grayscale_values = np.log1p(grayscale_values) / np.log1p(255) * 255
    elif grayscale_map == 'linear':
        # Linear mapping: no transformation (identity function)
        # Brightness values remain unchanged
        grayscale_values = grayscale_values

    # ========================================================================
    # STEP 5: CREATE CANVAS
    # ========================================================================
    # Set up the PIL Image that we'll draw text on
    # ========================================================================

    if enable_transparency:
        # RGBA mode: 4 channels (Red, Green, Blue, Alpha)
        # Start with white background (255, 255, 255, 255)
        # Alpha channel allows smooth grayscale gradations
        text_image = PILImage.new('RGBA', (width, height), color=(255, 255, 255, 255))
    else:
        # Grayscale mode: single channel (0-255)
        # Start with white background (255)
        # More efficient but less smooth tonal range
        text_image = PILImage.new('L', (width, height), color=255)

    # Create drawing context for rendering text
    draw = ImageDraw.Draw(text_image)

    # ========================================================================
    # STEP 6: LOAD FONTS
    # ========================================================================

    # Load primary font at specified size
    font = ImageFont.truetype(font_style, font_size)

    # Load alternative font sizes for variable weight feature
    # This creates a "bold/regular/light" effect based on brightness
    font_light = None
    font_medium = None
    if enable_variable_weight:
        try:
            # Calculate smaller font sizes based on variation parameter
            # Example: font_size=10, variation=0.3 → light=7, medium=8.5
            light_size = int(font_size * (1 - font_weight_variation))
            medium_size = int(font_size * (1 - font_weight_variation / 2))
            font_light = ImageFont.truetype(font_style, light_size)
            font_medium = ImageFont.truetype(font_style, medium_size)
        except:
            # Fallback if font loading fails: use primary font for all weights
            font_light = font
            font_medium = font

    # ========================================================================
    # STEP 7: TEXT INDEXING SETUP
    # ========================================================================
    # Prepare for iterating through text characters
    # ========================================================================

    # Text handling: The modulo operator (%) automatically repeats text when needed
    # and naturally cuts off excess text when the image is filled
    # - If text is shorter than required: it repeats from the beginning indefinitely
    # - If text is longer than required: only the needed portion is used
    text_index = 0  # Current position in text string
    total_chars_needed = np.sum(mask)  # Count pixels that need characters

    # ========================================================================
    # STEP 8: CHARACTER RENDERING LOOP
    # ========================================================================
    # Iterate through all pixel blocks and render characters
    # This is where the portrait actually gets created
    # ========================================================================

    for i in range(grayscale_values.shape[0]):  # Rows (y-axis)
        for j in range(grayscale_values.shape[1]):  # Columns (x-axis)
            # Only process pixels that passed the threshold mask
            if mask[i, j]:
                # Get brightness value for this pixel block
                brightness = grayscale_values[i, j]

                # Get next character from text string
                # Modulo operator (%) ensures infinite repetition:
                # If text_index >= len(text), it wraps back to start
                char = text[text_index % len(text)]
                text_index += 1

                # ------------------------------------------------------------
                # CALCULATE BASE POSITION
                # ------------------------------------------------------------

                # Calculate base x, y position for this character
                # x: horizontal position based on column index and pixel_size
                # y: vertical position based on row index, pixel_size, and line_spacing
                x = j * pixel_size
                y = i * (pixel_size + line_spacing)

                # Apply letter spacing (uniform horizontal spacing)
                # Multiplied by column index (j) for cumulative effect
                # Example: j=0 → +0, j=1 → +spacing, j=2 → +2*spacing, etc.
                x += j * letter_spacing

                # ------------------------------------------------------------
                # APPLY TEXT ALIGNMENT
                # ------------------------------------------------------------
                # Adjust x position to align character within its pixel block

                if text_alignment == 'center':
                    # Center the character horizontally in its pixel block
                    x += (pixel_size - font_size) // 2
                elif text_alignment == 'right':
                    # Align character to right edge of pixel block
                    x += pixel_size - font_size
                # else: 'left' alignment (default) - no adjustment needed

                # ------------------------------------------------------------
                # APPLY KERNING VARIATION (if enabled)
                # ------------------------------------------------------------
                # Brightness-based spacing: darker characters get pulled closer
                # Different from letter_spacing which is uniform

                if enable_kerning:
                    # Calculate offset based on brightness
                    # Darker pixels (low brightness) → larger offset
                    # Formula: ((255 - brightness) / 255) gives 0.0 to 1.0
                    # Multiplied by kerning_strength for final pixel offset
                    kerning_offset = int(((255 - brightness) / 255) * kerning_strength)
                    x -= kerning_offset  # Pull darker characters leftward

                # ------------------------------------------------------------
                # SELECT FONT WEIGHT (if variable weight enabled)
                # ------------------------------------------------------------
                # Choose different font size based on brightness

                current_font = font  # Default to primary font
                if enable_variable_weight and font_light and font_medium:
                    # Three brightness ranges for three font weights
                    if brightness < 85:
                        # Dark areas (0-84): use largest/boldest font
                        current_font = font
                    elif brightness < 170:
                        # Mid-tones (85-169): use medium font
                        current_font = font_medium
                    else:
                        # Bright areas (170-255): use smallest/lightest font
                        current_font = font_light

                # ------------------------------------------------------------
                # CALCULATE CHARACTER COLOR/ALPHA
                # ------------------------------------------------------------

                if enable_transparency:
                    # Use alpha channel for smooth gradation
                    # brightness 0 (black) → alpha 0 (transparent)
                    # brightness 255 (white) → alpha 255 (opaque)
                    # Multiplied by transparency_strength for user control
                    alpha = int((brightness / 255) * 255 * transparency_strength)
                    color = (0, 0, 0, alpha)  # Black with variable alpha
                else:
                    # Use grayscale value directly
                    # brightness 0 → color 0 (black)
                    # brightness 255 → color 255 (white)
                    color = int((brightness / 255) * 255)

                # ------------------------------------------------------------
                # DRAW STROKE/OUTLINE (if enabled and dark enough)
                # ------------------------------------------------------------
                # Adds emphasis to dark characters with an outline

                if enable_stroke and brightness < stroke_threshold:
                    # Calculate outline color (slightly lighter than character)
                    if enable_transparency:
                        # For RGBA mode: reduce alpha by 40 for outline
                        outline_alpha = max(0, color[3] - 40)
                        outline_color = (0, 0, 0, outline_alpha)
                    else:
                        # For grayscale mode: reduce brightness by 40
                        outline_color = max(0, color - 40)

                    # Draw outline by rendering character at offset positions
                    # Creates a "halo" effect around the main character
                    for offset_x in range(-stroke_width, stroke_width + 1):
                        for offset_y in range(-stroke_width, stroke_width + 1):
                            # Skip center position (where main character goes)
                            if offset_x != 0 or offset_y != 0:
                                draw.text((x + text_spacing + offset_x, y + offset_y),
                                        char, font=current_font, fill=outline_color)

                # ------------------------------------------------------------
                # RENDER CHARACTER (single-pass or multi-pass)
                # ------------------------------------------------------------

                if enable_multipass and brightness < 200:
                    # MULTI-PASS RENDERING for enhanced depth
                    # Renders character multiple times with offsets

                    # Draw base layer at main position
                    draw.text((x + text_spacing, y), char, font=current_font, fill=color)

                    # Draw additional layers with offset and reduced opacity
                    # Creates a subtle shadow/depth effect
                    for layer in range(1, multipass_layers):
                        layer_offset = layer  # Diagonal offset increases with layer

                        if enable_transparency:
                            # Each layer gets progressively more transparent
                            # 30% of original alpha, divided by layer number
                            layer_alpha = int(alpha * 0.3 / layer)
                            layer_color = (0, 0, 0, layer_alpha)
                        else:
                            # For grayscale: reduce brightness to 50%
                            layer_color = int(color * 0.5)

                        # Draw shadow layer at offset position
                        draw.text((x + text_spacing + layer_offset, y + layer_offset),
                                char, font=current_font, fill=layer_color)
                else:
                    # STANDARD SINGLE-PASS RENDERING
                    # Most common path: just draw the character once
                    draw.text((x + text_spacing, y), char, font=current_font, fill=color)

    # ========================================================================
    # STEP 9: POST-PROCESSING
    # ========================================================================

    # Convert RGBA to grayscale if transparency was used
    # This flattens the alpha channel while preserving the gradations it created
    if enable_transparency:
        # Create white background and composite the RGBA image onto it
        background = PILImage.new('RGB', text_image.size, (255, 255, 255))
        # Use alpha channel (4th channel) as mask for compositing
        background.paste(text_image, mask=text_image.split()[3])
        # Convert RGB to grayscale for final output
        text_image = background.convert('L')

    # ========================================================================
    # STEP 10: LOG TEXT USAGE STATISTICS
    # ========================================================================
    # Helpful for users to understand if their text was repeated or truncated
    # ========================================================================

    text_length = len(text)
    chars_used = text_index  # How many characters we actually used
    repetitions = chars_used / text_length if text_length > 0 else 0

    logger.info(f"Text Usage Statistics:")
    logger.info(f"  - Text provided: {text_length} characters")
    logger.info(f"  - Characters needed: {total_chars_needed}")
    logger.info(f"  - Characters used: {chars_used}")

    if chars_used > text_length:
        # Text was too short and had to repeat
        logger.info(f"  - Text was repeated {repetitions:.2f} times")
        logger.info(f"  - Text cycled through {int(repetitions)} complete times")
    elif chars_used < text_length:
        # Text was too long and got cut off
        unused = text_length - chars_used
        logger.info(f"  - Only {(chars_used/text_length)*100:.1f}% of text was used")
        logger.info(f"  - {unused} characters were not needed and were cut off")
    else:
        # Perfect match (rare!)
        logger.info(f"  - Text length perfectly matched image requirements")

    # ========================================================================
    # STEP 11: APPLY SCALE MULTIPLIER
    # ========================================================================
    # Final output scaling using high-quality resampling
    # Applied AFTER all text rendering to avoid affecting character placement
    # ========================================================================

    if scale_multiplier != 1.0:
        original_size = text_image.size
        new_width = int(original_size[0] * scale_multiplier)
        new_height = int(original_size[1] * scale_multiplier)

        # LANCZOS is highest quality resampling algorithm
        # Best for both upscaling and downscaling
        text_image = text_image.resize((new_width, new_height), PILImage.LANCZOS)

        logger.info(f"Scaled image from {original_size} to {(new_width, new_height)} (multiplier: {scale_multiplier})")

    # ========================================================================
    # RETURN PIL IMAGE OBJECT
    # ========================================================================
    # This allows the caller to either save it or convert it to base64
    # ========================================================================

    return text_image


def generate_text_based_image(image_path, text, font_size, threshold, contrast_factor, pixel_size,
                               line_spacing, text_spacing, letter_spacing, scale_multiplier, text_alignment, grayscale_map, font_style,
                               output_width, output_height, enable_dithering=False, dithering_levels=8,
                               enable_variable_weight=False, font_weight_variation=0.3,
                               enable_transparency=False, transparency_strength=1.0,
                               enable_multipass=False, multipass_layers=2,
                               enable_stroke=False, stroke_threshold=100, stroke_width=1,
                               enable_kerning=False, kerning_strength=3):
    """
    Generate a text-based portrait, save to disk, and return the URL.

    This is a wrapper around render_text_based_image() that:
    1. Calls render_text_based_image() to create the PIL Image
    2. Saves the image to disk with a unique filename
    3. Returns the URL path to the saved image

    Args:
        Same as render_text_based_image()

    Returns:
        str: URL path to the saved image (e.g., '/media/generated_images/portrait_123456.png')
    """
    # Render the image using the core rendering function
    text_image = render_text_based_image(
        image_path, text, font_size, threshold, contrast_factor, pixel_size,
        line_spacing, text_spacing, letter_spacing, scale_multiplier, text_alignment, grayscale_map, font_style,
        output_width, output_height, enable_dithering, dithering_levels,
        enable_variable_weight, font_weight_variation,
        enable_transparency, transparency_strength,
        enable_multipass, multipass_layers,
        enable_stroke, stroke_threshold, stroke_width,
        enable_kerning, kerning_strength
    )

    # ========================================================================
    # SAVE IMAGE TO DISK
    # ========================================================================

    from django.conf import settings
    import time

    # Create generated_images directory if it doesn't exist
    generated_images_dir = os.path.join(settings.MEDIA_ROOT, 'generated_images')
    os.makedirs(generated_images_dir, exist_ok=True)

    # Generate unique filename using Unix timestamp
    # Format: portrait_1234567890.png
    filename = f'portrait_{int(time.time())}.png'
    file_path = os.path.join(generated_images_dir, filename)

    # Save as PNG (lossless, good for text-based images)
    text_image.save(file_path)

    # ========================================================================
    # RETURN URL PATH (not filesystem path)
    # ========================================================================
    # Templates need URL paths like '/media/generated_images/portrait_123.png'
    # Not filesystem paths like '/var/www/media/generated_images/portrait_123.png'
    # ========================================================================

    return os.path.join(settings.MEDIA_URL, 'generated_images', filename)


# ============================================================================
# VIEW HANDLERS
# ============================================================================


def generate_image_view(request):
    """
    Main view for generating text portraits.

    Handles both GET and POST requests:
    - GET: Display form (blank or pre-filled for modify mode)
    - POST: Process form, generate portrait, display result

    This view orchestrates the entire portrait generation workflow:
    1. Collect and validate all user inputs
    2. Handle file uploads (image, text, font)
    3. Extract all parameters from form
    4. Call generate_text_based_image() to create portrait
    5. Render result page with generated image and parameters

    Special Features:
    - Supports "modify mode" where users can adjust parameters and regenerate
    - Session storage for image path during modify workflow
    - Comprehensive validation of required inputs
    - Error handling with user-friendly messages

    Args:
        request (HttpRequest): Django request object

    Returns:
        HttpResponse: Rendered template (form or result page)
    """

    if request.method == 'POST':
        # ====================================================================
        # POST REQUEST: Generate portrait from form submission
        # ====================================================================

        form = GenerateImageForm(request.POST, request.FILES)

        if form.is_valid():
            # ----------------------------------------------------------------
            # STEP 1: Handle Image Input
            # ----------------------------------------------------------------
            # Three possible sources: upload, database selection, or session
            # Priority: upload > database > session

            if form.cleaned_data['image_upload']:
                # NEW IMAGE UPLOAD
                # Save uploaded file to temporary location
                uploaded_file = form.cleaned_data['image_upload']
                temp_upload_dir = os.path.join('media', 'temp_uploads')
                os.makedirs(temp_upload_dir, exist_ok=True)
                temp_image_path = os.path.join(temp_upload_dir, uploaded_file.name)

                # Write file in chunks to handle large uploads efficiently
                with open(temp_image_path, 'wb+') as destination:
                    for chunk in uploaded_file.chunks():
                        destination.write(chunk)

                image = temp_image_path

            elif form.cleaned_data['image_select']:
                # DATABASE SELECTION
                # Use .path to get filesystem path from ImageField
                image = form.cleaned_data['image_select'].image.path

            elif 'previous_image_path' in request.session:
                # MODIFY MODE
                # Re-use image from previous generation
                # Image path stored in session during GET request with modify=true
                image = request.session['previous_image_path']

            else:
                # NO IMAGE PROVIDED
                image = None

            # Validate that we have an image
            if not image:
                form.add_error(None, "Please provide an image either by uploading or selecting from the database.")
                return render(request, 'ergot/generate_image.html', {'form': form})

            # ----------------------------------------------------------------
            # STEP 2: Handle Text Input
            # ----------------------------------------------------------------
            # Two possible sources: textarea input or database selection
            # Note: text_upload is a CharField with Textarea widget, NOT a file upload

            if form.cleaned_data['text_upload']:
                # TEXTAREA INPUT
                text = form.cleaned_data['text_upload']
            elif form.cleaned_data['text_select']:
                # DATABASE SELECTION
                # Access .content field of Text model
                text = form.cleaned_data['text_select'].content
            else:
                # NO TEXT PROVIDED
                text = ""

            # Validate that we have non-empty text
            if not text or len(text.strip()) == 0:
                form.add_error(None, "Please provide text either by uploading or selecting from the database.")
                return render(request, 'ergot/generate_image.html', {'form': form})

            # ----------------------------------------------------------------
            # STEP 3: Extract Basic Parameters
            # ----------------------------------------------------------------

            font_size = form.cleaned_data['font_size']
            threshold = form.cleaned_data['threshold']
            contrast_factor = form.cleaned_data['contrast_factor']
            pixel_size = form.cleaned_data['pixel_size']
            line_spacing = form.cleaned_data['line_spacing']
            text_spacing = form.cleaned_data['text_spacing']
            letter_spacing = form.cleaned_data['letter_spacing']
            scale_multiplier = form.cleaned_data['scale_multiplier']
            text_alignment = form.cleaned_data['text_alignment']
            grayscale_map = form.cleaned_data['grayscale_map']

            # ----------------------------------------------------------------
            # STEP 4: Handle Font File
            # ----------------------------------------------------------------
            # User can upload custom .ttf font or use system default

            if form.cleaned_data['font_style']:
                # CUSTOM FONT UPLOAD
                uploaded_font = form.cleaned_data['font_style']
                temp_font_dir = os.path.join('media', 'temp_fonts')
                os.makedirs(temp_font_dir, exist_ok=True)
                temp_font_path = os.path.join(temp_font_dir, uploaded_font.name)

                # Save font file to temp location
                with open(temp_font_path, 'wb+') as destination:
                    for chunk in uploaded_font.chunks():
                        destination.write(chunk)

                font_style = temp_font_path
            else:
                # DEFAULT SYSTEM FONT - Cross-platform detection
                import platform
                system = platform.system()

                if system == 'Darwin':  # macOS
                    font_style = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
                elif system == 'Windows':
                    font_style = "C:/Windows/Fonts/arialbd.ttf"  # Arial Bold
                elif system == 'Linux':
                    # Try common Linux font paths
                    linux_fonts = [
                        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
                    ]
                    font_style = None
                    for font_path in linux_fonts:
                        if os.path.exists(font_path):
                            font_style = font_path
                            break
                    if not font_style:
                        # Fallback to first available
                        font_style = linux_fonts[0]
                else:
                    # Unknown system - try macOS path as fallback
                    font_style = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

            # ----------------------------------------------------------------
            # STEP 5: Extract Advanced Enhancement Parameters
            # ----------------------------------------------------------------
            # Use .get() with defaults in case fields are missing

            # Dithering parameters
            enable_dithering = form.cleaned_data.get('enable_dithering', False)
            dithering_levels = form.cleaned_data.get('dithering_levels', 8)

            # Variable font weight parameters
            enable_variable_weight = form.cleaned_data.get('enable_variable_weight', False)
            font_weight_variation = form.cleaned_data.get('font_weight_variation', 0.3)

            # Transparency parameters
            enable_transparency = form.cleaned_data.get('enable_transparency', False)
            transparency_strength = form.cleaned_data.get('transparency_strength', 1.0)

            # Multi-pass rendering parameters
            enable_multipass = form.cleaned_data.get('enable_multipass', False)
            multipass_layers = form.cleaned_data.get('multipass_layers', 2)

            # Stroke/outline parameters
            enable_stroke = form.cleaned_data.get('enable_stroke', False)
            stroke_threshold = form.cleaned_data.get('stroke_threshold', 100)
            stroke_width = form.cleaned_data.get('stroke_width', 1)

            # Kerning variation parameters
            enable_kerning = form.cleaned_data.get('enable_kerning', False)
            kerning_strength = form.cleaned_data.get('kerning_strength', 3)

            # ----------------------------------------------------------------
            # STEP 6: Generate the Portrait
            # ----------------------------------------------------------------
            # Call the main image processing function with all parameters

            generated_image_path = generate_text_based_image(
                image, text, font_size, threshold, contrast_factor, pixel_size,
                line_spacing, text_spacing, letter_spacing, scale_multiplier, text_alignment, grayscale_map, font_style,
                None, None,  # output_width, output_height (not currently used)
                enable_dithering, dithering_levels,
                enable_variable_weight, font_weight_variation,
                enable_transparency, transparency_strength,
                enable_multipass, multipass_layers,
                enable_stroke, stroke_threshold, stroke_width,
                enable_kerning, kerning_strength
            )

            # ----------------------------------------------------------------
            # STEP 7: Render Result Page
            # ----------------------------------------------------------------
            # Pass all parameters to template for display and modify functionality
            # Template needs parameters for:
            # 1. Displaying parameter summary
            # 2. Hidden fields in "modify" form
            # 3. Hidden fields in "save" form

            return render(request, 'ergot/display_image.html', {
                # Generated image URL
                'generated_image_path': generated_image_path,
                # Form for saving portrait
                'form': SaveImageForm(),
                # Source inputs (for re-use in modify mode)
                'image': image,
                'text': text,
                # Basic parameters
                'font_size': font_size,
                'threshold': threshold,
                'contrast_factor': contrast_factor,
                'pixel_size': pixel_size,
                'line_spacing': line_spacing,
                'text_spacing': text_spacing,
                'letter_spacing': letter_spacing,
                'scale_multiplier': scale_multiplier,
                'text_alignment': text_alignment,
                'grayscale_map': grayscale_map,
                # Advanced enhancement parameters
                'enable_dithering': enable_dithering,
                'dithering_levels': dithering_levels,
                'enable_variable_weight': enable_variable_weight,
                'font_weight_variation': font_weight_variation,
                'enable_transparency': enable_transparency,
                'transparency_strength': transparency_strength,
                'enable_multipass': enable_multipass,
                'multipass_layers': multipass_layers,
                'enable_stroke': enable_stroke,
                'stroke_threshold': stroke_threshold,
                'stroke_width': stroke_width,
                'enable_kerning': enable_kerning,
                'kerning_strength': kerning_strength
            })

    else:
        # ====================================================================
        # GET REQUEST: Display form
        # ====================================================================

        # Check if user is modifying previous parameters
        # This happens when user clicks "Modify Parameters & Regenerate" button
        # on the result page
        if request.GET.get('modify') == 'true':
            # ----------------------------------------------------------------
            # MODIFY MODE: Pre-fill form with previous parameters
            # ----------------------------------------------------------------
            # All parameters passed as GET query string from result page
            # Boolean conversion: 'True' string → True, anything else → False

            initial_data = {
                # Text content
                'text_upload': request.GET.get('text_upload', ''),
                # Basic parameters
                'font_size': request.GET.get('font_size', 10),
                'pixel_size': request.GET.get('pixel_size', 10),
                'threshold': request.GET.get('threshold', 240),
                'contrast_factor': request.GET.get('contrast_factor', 1.0),
                'line_spacing': request.GET.get('line_spacing', 0),
                'text_spacing': request.GET.get('text_spacing', 0),
                'letter_spacing': request.GET.get('letter_spacing', 0),
                'scale_multiplier': request.GET.get('scale_multiplier', 1.0),
                'text_alignment': request.GET.get('text_alignment', 'center'),
                'grayscale_map': request.GET.get('grayscale_map', 'linear'),
                # Advanced parameters (with boolean conversion)
                'enable_dithering': request.GET.get('enable_dithering', 'False') == 'True',
                'dithering_levels': request.GET.get('dithering_levels', 8),
                'enable_variable_weight': request.GET.get('enable_variable_weight', 'False') == 'True',
                'font_weight_variation': request.GET.get('font_weight_variation', 0.3),
                'enable_transparency': request.GET.get('enable_transparency', 'False') == 'True',
                'transparency_strength': request.GET.get('transparency_strength', 1.0),
                'enable_multipass': request.GET.get('enable_multipass', 'False') == 'True',
                'multipass_layers': request.GET.get('multipass_layers', 2),
                'enable_stroke': request.GET.get('enable_stroke', 'False') == 'True',
                'stroke_threshold': request.GET.get('stroke_threshold', 100),
                'stroke_width': request.GET.get('stroke_width', 1),
                'enable_kerning': request.GET.get('enable_kerning', 'False') == 'True',
                'kerning_strength': request.GET.get('kerning_strength', 3),
            }

            # Create form with initial data from previous generation
            form = GenerateImageForm(initial=initial_data)

            # Store image path in session for re-use
            # Can't pass image file via GET, so we use session storage
            # This allows POST handler to access the same image
            image_path = request.GET.get('image_path')
            if image_path:
                request.session['previous_image_path'] = image_path

            # Render form with context indicating modify mode
            # Template shows info message about reusing previous image/text
            context = {
                'form': form,
                'reusing_previous': True,  # Triggers info message in template
                'previous_image_path': request.session.get('previous_image_path', '')
            }
            return render(request, 'ergot/generate_image.html', context)

        else:
            # ----------------------------------------------------------------
            # NEW GENERATION: Blank form with default values
            # ----------------------------------------------------------------
            form = GenerateImageForm()

    # Return blank form (default GET request)
    return render(request,'ergot/generate_image.html', {'form': form})

def save_image_view(request):
    """
    Save a generated portrait to the database.

    This view handles saving generated portraits so users can retrieve them later.
    It stores the portrait along with all generation parameters for future reference
    and potential regeneration.

    NOTE: This function saves generated images from the legacy form-based interface.
    For the dynamic interface, use the HQ generation API which saves automatically.

    Args:
        request (HttpRequest): Django request object containing:
                              - name: User-provided name for the portrait
                              - generated_image_path: Path to the generated image (from session)
                              - image_id: ID of source image (optional)
                              - text_id: ID of source text (optional)
                              - All generation parameters

    Returns:
        HttpResponse: Redirect with success/error message
    """

    if request.method == 'POST':
        form = SaveImageForm(request.POST)

        if form.is_valid():
            try:
                name = form.cleaned_data['name']

                # Get the generated image path from session or POST
                generated_image_path = request.session.get('last_generated_image')
                if not generated_image_path:
                    generated_image_path = request.POST.get('generated_image_path')

                if not generated_image_path:
                    messages.error(request, 'No generated image found. Please generate an image first.')
                    return redirect('ergot:generate_image')

                # Get source image and text (may be None if uploaded/typed)
                source_image = None
                source_text = None

                image_id = request.POST.get('image_id')
                if image_id:
                    try:
                        source_image = Image.objects.get(id=image_id)
                    except Image.DoesNotExist:
                        pass

                text_id = request.POST.get('text_id')
                if text_id:
                    try:
                        source_text = Text.objects.get(id=text_id)
                    except Text.DoesNotExist:
                        pass

                # Extract all parameters with safe defaults
                font_size = int(request.POST.get('font_size', 10))
                pixel_size = int(request.POST.get('pixel_size', 10))
                threshold = int(request.POST.get('threshold', 240))
                contrast_factor = float(request.POST.get('contrast_factor', 1.0))
                line_spacing = int(request.POST.get('line_spacing', 0))
                text_spacing = int(request.POST.get('text_spacing', 0))
                text_alignment = request.POST.get('text_alignment', 'center')
                grayscale_map = request.POST.get('grayscale_map', 'linear')

                # Create GeneratedImage record
                generated_image = GeneratedImage(
                    name=name,
                    image=generated_image_path,
                    original_image=source_image,
                    text=source_text,
                    font_size=font_size,
                    pixel_size=pixel_size,
                    threshold=threshold,
                    contrast_factor=contrast_factor,
                    line_spacing=line_spacing,
                    text_spacing=text_spacing,
                    text_alignment=text_alignment,
                    grayscale_map=grayscale_map
                )
                generated_image.save()

                messages.success(request, f'Image "{name}" saved successfully!')
                return redirect('ergot:generate_image')

            except Exception as e:
                logger.error(f"Error saving image: {e}")
                messages.error(request, f'Error saving image: {str(e)}')
                return redirect('ergot:generate_image')

    # If not POST or form invalid
    if form.errors:
        for error in form.errors.values():
            messages.error(request, error)

    return redirect('ergot:generate_image')


# ============================================================================
# DYNAMIC PREVIEW API
# ============================================================================

def generate_fast_preview(image_path, text, font_size, threshold, contrast_factor, pixel_size,
                          line_spacing, text_spacing, letter_spacing, scale_multiplier,
                          text_alignment, grayscale_map, font_style):
    """
    Generate a fast, low-quality preview for real-time feedback.

    This is an optimized version of generate_text_based_image that:
    - Uses smaller resolution (50% of original)
    - Skips advanced enhancements (dithering, multipass, etc.)
    - Uses faster processing methods
    - Returns base64-encoded image for immediate display

    Args:
        Same as generate_text_based_image, but only basic parameters

    Returns:
        str: Base64-encoded PNG image data (data:image/png;base64,...)
    """
    # Load and preprocess image (downscaled for speed)
    image = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    image = np.clip(image * contrast_factor, 0, 255).astype(np.uint8)

    # Downscale to 50% for faster processing
    height, width = image.shape
    preview_width = width // 2
    preview_height = height // 2
    image = cv2.resize(image, (preview_width, preview_height), interpolation=cv2.INTER_AREA)

    height, width = image.shape

    # Pixelation
    small_image = cv2.resize(image, (width // pixel_size, height // pixel_size),
                            interpolation=cv2.INTER_LINEAR)
    grayscale_values = cv2.resize(small_image, (width // pixel_size, height // pixel_size))

    # Create mask
    mask = grayscale_values < threshold

    # Apply grayscale mapping
    if grayscale_map == 'logarithmic':
        grayscale_values = np.log1p(grayscale_values) / np.log1p(255) * 255

    # Create canvas (always grayscale for speed)
    text_image = PILImage.new('L', (width, height), color=255)
    draw = ImageDraw.Draw(text_image)

    # Load font
    try:
        font = ImageFont.truetype(font_style, font_size)
    except:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", font_size)

    # Render text
    text_index = 0
    for i in range(grayscale_values.shape[0]):
        for j in range(grayscale_values.shape[1]):
            if mask[i, j]:
                brightness = grayscale_values[i, j]
                char = text[text_index % len(text)]
                text_index += 1

                # Calculate position
                x = j * pixel_size
                y = i * (pixel_size + line_spacing)
                x += j * letter_spacing

                # Apply alignment
                if text_alignment == 'center':
                    x += (pixel_size - font_size) // 2
                elif text_alignment == 'right':
                    x += pixel_size - font_size

                # Calculate color
                color = int((brightness / 255) * 255)

                # Draw character
                draw.text((x + text_spacing, y), char, font=font, fill=color)

    # Apply scale multiplier if needed
    if scale_multiplier != 1.0:
        new_width = int(width * scale_multiplier)
        new_height = int(height * scale_multiplier)
        text_image = text_image.resize((new_width, new_height), PILImage.LANCZOS)

    # Convert to base64
    buffer = BytesIO()
    text_image.save(buffer, format='PNG')
    img_str = base64.b64encode(buffer.getvalue()).decode()

    return f"data:image/png;base64,{img_str}"


@require_http_methods(["POST"])
def generate_preview_api(request):
    """
    API endpoint for dynamic preview generation.

    Accepts JSON parameters and returns a fast preview as base64-encoded image.
    This endpoint is optimized for real-time updates from the frontend.

    Request body (JSON):
        - image_path: Path to source image
        - text: Text content
        - All rendering parameters

    Returns:
        JsonResponse with:
        - success: Boolean
        - image_data: Base64-encoded image or error message
        - generation_time: Time taken to generate (for debugging)
    """
    import time
    start_time = time.time()

    try:
        # Parse JSON request body
        params = json.loads(request.body)

        # Extract parameters with defaults
        image_path = params.get('image_path')
        text = params.get('text', '')

        # Validate required fields
        if not image_path:
            return JsonResponse({
                'success': False,
                'error': 'No image path provided'
            }, status=400)

        if not text or len(text.strip()) == 0:
            return JsonResponse({
                'success': False,
                'error': 'No text provided'
            }, status=400)

        # Extract all parameters with defaults matching form defaults
        font_size = int(params.get('font_size', 10))
        pixel_size = int(params.get('pixel_size', 10))
        threshold = int(params.get('threshold', 240))
        contrast_factor = float(params.get('contrast_factor', 1.0))
        line_spacing = int(params.get('line_spacing', 0))
        text_spacing = int(params.get('text_spacing', 0))
        letter_spacing = int(params.get('letter_spacing', 0))
        scale_multiplier = float(params.get('scale_multiplier', 1.0))
        text_alignment = params.get('text_alignment', 'center')
        grayscale_map = params.get('grayscale_map', 'linear')
        font_style = params.get('font_style', '/System/Library/Fonts/Supplemental/Arial Bold.ttf')

        # Check if full quality preview is requested
        use_advanced = params.get('use_advanced_features', False)

        if use_advanced:
            # Extract advanced parameters
            enable_dithering = params.get('enable_dithering', False)
            dithering_levels = int(params.get('dithering_levels', 8))
            enable_variable_weight = params.get('enable_variable_weight', False)
            font_weight_variation = float(params.get('font_weight_variation', 0.3))
            enable_transparency = params.get('enable_transparency', False)
            transparency_strength = float(params.get('transparency_strength', 1.0))
            enable_multipass = params.get('enable_multipass', False)
            multipass_layers = int(params.get('multipass_layers', 2))
            enable_stroke = params.get('enable_stroke', False)
            stroke_threshold = int(params.get('stroke_threshold', 100))
            stroke_width = int(params.get('stroke_width', 1))
            enable_kerning = params.get('enable_kerning', False)
            kerning_strength = int(params.get('kerning_strength', 3))

            # Debug logging
            logger.info(f"Full Quality Preview - Advanced features received: dithering={enable_dithering}, "
                       f"variable_weight={enable_variable_weight}, transparency={enable_transparency}, "
                       f"multipass={enable_multipass}, stroke={enable_stroke}, kerning={enable_kerning}")

            # Get image dimensions
            img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                return JsonResponse({
                    'success': False,
                    'error': 'Could not load image'
                }, status=400)

            height, width = img.shape
            output_width = int(width * scale_multiplier)
            output_height = int(height * scale_multiplier)

            # Generate full quality preview with advanced features using the core rendering function
            # This returns a PIL Image object (not a URL), which we can convert to base64
            result_image = render_text_based_image(
                image_path=image_path,
                text=text,
                font_size=font_size,
                threshold=threshold,
                contrast_factor=contrast_factor,
                pixel_size=pixel_size,
                line_spacing=line_spacing,
                text_spacing=text_spacing,
                letter_spacing=letter_spacing,
                scale_multiplier=scale_multiplier,
                text_alignment=text_alignment,
                grayscale_map=grayscale_map,
                font_style=font_style,
                output_width=output_width,
                output_height=output_height,
                enable_dithering=enable_dithering,
                dithering_levels=dithering_levels,
                enable_variable_weight=enable_variable_weight,
                font_weight_variation=font_weight_variation,
                enable_transparency=enable_transparency,
                transparency_strength=transparency_strength,
                enable_multipass=enable_multipass,
                multipass_layers=multipass_layers,
                enable_stroke=enable_stroke,
                stroke_threshold=stroke_threshold,
                stroke_width=stroke_width,
                enable_kerning=enable_kerning,
                kerning_strength=kerning_strength
            )

            # Convert PIL image to base64 for immediate display in browser
            buffer = BytesIO()
            result_image.save(buffer, format='PNG')
            img_str = base64.b64encode(buffer.getvalue()).decode()
            image_data = f"data:image/png;base64,{img_str}"
        else:
            # Generate fast preview - also use render_text_based_image but without advanced features
            # This ensures the preview matches the final output, just without enhancements
            logger.info("Fast Preview Mode - Generating with basic parameters only")

            # Get image dimensions
            img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
            if img is None:
                return JsonResponse({
                    'success': False,
                    'error': 'Could not load image'
                }, status=400)

            height, width = img.shape
            output_width = int(width * scale_multiplier)
            output_height = int(height * scale_multiplier)

            # Render with basic parameters only (all advanced features disabled)
            result_image = render_text_based_image(
                image_path=image_path,
                text=text,
                font_size=font_size,
                threshold=threshold,
                contrast_factor=contrast_factor,
                pixel_size=pixel_size,
                line_spacing=line_spacing,
                text_spacing=text_spacing,
                letter_spacing=letter_spacing,
                scale_multiplier=scale_multiplier,
                text_alignment=text_alignment,
                grayscale_map=grayscale_map,
                font_style=font_style,
                output_width=output_width,
                output_height=output_height,
                enable_dithering=False,
                dithering_levels=8,
                enable_variable_weight=False,
                font_weight_variation=0.3,
                enable_transparency=False,
                transparency_strength=1.0,
                enable_multipass=False,
                multipass_layers=2,
                enable_stroke=False,
                stroke_threshold=100,
                stroke_width=1,
                enable_kerning=False,
                kerning_strength=3
            )

            # Convert PIL image to base64
            buffer = BytesIO()
            result_image.save(buffer, format='PNG')
            img_str = base64.b64encode(buffer.getvalue()).decode()
            image_data = f"data:image/png;base64,{img_str}"

        generation_time = time.time() - start_time

        return JsonResponse({
            'success': True,
            'image_data': image_data,
            'generation_time': f"{generation_time:.2f}s"
        })

    except Exception as e:
        logger.error(f"Preview generation error: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@require_http_methods(["POST"])
def generate_hq_api(request):
    """
    API endpoint for high-quality image generation.

    Accepts JSON parameters and generates a full-quality image with all
    advanced features enabled. Saves the image to disk and returns a
    download URL.

    Request body (JSON):
        - image_path: Path to source image
        - text: Text content
        - All rendering parameters (basic + advanced)

    Returns:
        JsonResponse with:
        - success: Boolean
        - download_url: URL for downloading the image
        - image_url: URL for viewing the image
        - filename: Generated filename
    """
    import time
    import uuid
    from django.conf import settings
    import os

    start_time = time.time()

    try:
        # Parse JSON request body
        params = json.loads(request.body)

        # Extract parameters with defaults
        image_path = params.get('image_path')
        text = params.get('text', '')
        custom_name = params.get('custom_name', '').strip()

        # Validate required fields
        if not image_path:
            return JsonResponse({
                'success': False,
                'error': 'No image path provided'
            }, status=400)

        if not text or len(text.strip()) == 0:
            return JsonResponse({
                'success': False,
                'error': 'No text provided'
            }, status=400)

        # Extract all basic parameters
        font_size = int(params.get('font_size', 10))
        pixel_size = int(params.get('pixel_size', 10))
        threshold = int(params.get('threshold', 240))
        contrast_factor = float(params.get('contrast_factor', 1.0))
        line_spacing = int(params.get('line_spacing', 0))
        text_spacing = int(params.get('text_spacing', 0))
        letter_spacing = int(params.get('letter_spacing', 0))
        scale_multiplier = float(params.get('scale_multiplier', 1.0))
        text_alignment = params.get('text_alignment', 'center')
        grayscale_map = params.get('grayscale_map', 'linear')
        font_style = params.get('font_style', '/System/Library/Fonts/Supplemental/Arial Bold.ttf')

        # Extract advanced parameters
        enable_dithering = params.get('enable_dithering', False)
        dithering_levels = int(params.get('dithering_levels', 8))
        enable_variable_weight = params.get('enable_variable_weight', False)
        font_weight_variation = float(params.get('font_weight_variation', 0.3))
        enable_transparency = params.get('enable_transparency', False)
        transparency_strength = float(params.get('transparency_strength', 1.0))
        enable_multipass = params.get('enable_multipass', False)
        multipass_layers = int(params.get('multipass_layers', 2))
        enable_stroke = params.get('enable_stroke', False)
        stroke_threshold = int(params.get('stroke_threshold', 100))
        stroke_width = int(params.get('stroke_width', 1))
        enable_kerning = params.get('enable_kerning', False)
        kerning_strength = int(params.get('kerning_strength', 3))

        # Get image dimensions for output size
        img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            return JsonResponse({
                'success': False,
                'error': 'Could not load image'
            }, status=400)

        height, width = img.shape
        output_width = int(width * scale_multiplier)
        output_height = int(height * scale_multiplier)

        # Generate high-quality image with all features
        result_image = generate_text_based_image(
            image_path=image_path,
            text=text,
            font_size=font_size,
            threshold=threshold,
            contrast_factor=contrast_factor,
            pixel_size=pixel_size,
            line_spacing=line_spacing,
            text_spacing=text_spacing,
            letter_spacing=letter_spacing,
            scale_multiplier=scale_multiplier,
            text_alignment=text_alignment,
            grayscale_map=grayscale_map,
            font_style=font_style,
            output_width=output_width,
            output_height=output_height,
            enable_dithering=enable_dithering,
            dithering_levels=dithering_levels,
            enable_variable_weight=enable_variable_weight,
            font_weight_variation=font_weight_variation,
            enable_transparency=enable_transparency,
            transparency_strength=transparency_strength,
            enable_multipass=enable_multipass,
            multipass_layers=multipass_layers,
            enable_stroke=enable_stroke,
            stroke_threshold=stroke_threshold,
            stroke_width=stroke_width,
            enable_kerning=enable_kerning,
            kerning_strength=kerning_strength
        )

        # Save image to disk
        if custom_name:
            # Sanitize custom name for filesystem
            safe_name = "".join(c for c in custom_name if c.isalnum() or c in (' ', '-', '_')).strip()
            safe_name = safe_name.replace(' ', '_')
            filename = f"{safe_name}_{uuid.uuid4().hex[:6]}.png"
        else:
            filename = f"hq_generated_{uuid.uuid4().hex[:8]}.png"

        save_path = os.path.join(settings.MEDIA_ROOT, 'generated_images', filename)

        # Ensure directory exists
        os.makedirs(os.path.dirname(save_path), exist_ok=True)

        # Save the image
        result_image.save(save_path)

        # Generate URLs
        download_url = f"{settings.MEDIA_URL}generated_images/{filename}"
        image_url = download_url

        generation_time = time.time() - start_time

        return JsonResponse({
            'success': True,
            'download_url': download_url,
            'image_url': image_url,
            'filename': filename,
            'generation_time': f"{generation_time:.2f}s"
        })

    except Exception as e:
        logger.error(f"HQ generation error: {e}")
        import traceback
        traceback.print_exc()
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@require_http_methods(["POST"])
def generate_and_view(request):
    """
    Generate high-quality image and redirect to results page.

    This endpoint handles form POST (not JSON), generates the image,
    saves all parameters to session, and redirects to the results page.
    """
    import time
    import uuid
    from django.conf import settings
    import os
    from django.shortcuts import redirect

    logger.info("=== GENERATE AND VIEW ENDPOINT CALLED ===")
    start_time = time.time()

    try:
        # Parse JSON request body
        params = json.loads(request.body)
        logger.info(f"Parameters received: custom_name='{params.get('custom_name')}', image_path='{params.get('image_path')[:50]}...'")

        # Extract and validate required fields
        image_path = params.get('image_path')
        text = params.get('text', '')
        custom_name = params.get('custom_name', '').strip()
        logger.info(f"After strip: custom_name='{custom_name}'")

        if not image_path:
            messages.error(request, 'No image path provided')
            return JsonResponse({'success': False, 'error': 'No image path provided'}, status=400)

        if not text:
            messages.error(request, 'No text provided')
            return JsonResponse({'success': False, 'error': 'No text provided'}, status=400)

        if not custom_name:
            messages.error(request, 'Please provide a name for the image')
            return JsonResponse({'success': False, 'error': 'Name is required'}, status=400)

        # Extract all parameters
        font_size = int(params.get('font_size', 10))
        pixel_size = int(params.get('pixel_size', 10))
        threshold = int(params.get('threshold', 240))
        contrast_factor = float(params.get('contrast_factor', 1.0))
        line_spacing = int(params.get('line_spacing', 0))
        text_spacing = int(params.get('text_spacing', 0))
        letter_spacing = int(params.get('letter_spacing', 0))
        scale_multiplier = float(params.get('scale_multiplier', 1.0))
        text_alignment = params.get('text_alignment', 'center')
        grayscale_map = params.get('grayscale_map', 'linear')
        font_style = params.get('font_style', '/System/Library/Fonts/Supplemental/Arial Bold.ttf')

        # Advanced parameters
        enable_dithering = params.get('enable_dithering', False)
        dithering_levels = int(params.get('dithering_levels', 8))
        enable_variable_weight = params.get('enable_variable_weight', False)
        font_weight_variation = float(params.get('font_weight_variation', 0.3))
        enable_transparency = params.get('enable_transparency', False)
        transparency_strength = float(params.get('transparency_strength', 1.0))
        enable_multipass = params.get('enable_multipass', False)
        multipass_layers = int(params.get('multipass_layers', 2))
        enable_stroke = params.get('enable_stroke', False)
        stroke_threshold = int(params.get('stroke_threshold', 100))
        stroke_width = int(params.get('stroke_width', 1))
        enable_kerning = params.get('enable_kerning', False)
        kerning_strength = int(params.get('kerning_strength', 3))

        # Get image dimensions
        img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
        if img is None:
            messages.error(request, 'Could not load image')
            return JsonResponse({'success': False, 'error': 'Could not load image'}, status=400)

        height, width = img.shape
        output_width = int(width * scale_multiplier)
        output_height = int(height * scale_multiplier)

        # Generate high-quality image (this auto-saves with timestamp name)
        auto_generated_url = generate_text_based_image(
            image_path=image_path,
            text=text,
            font_size=font_size,
            threshold=threshold,
            contrast_factor=contrast_factor,
            pixel_size=pixel_size,
            line_spacing=line_spacing,
            text_spacing=text_spacing,
            letter_spacing=letter_spacing,
            scale_multiplier=scale_multiplier,
            text_alignment=text_alignment,
            grayscale_map=grayscale_map,
            font_style=font_style,
            output_width=output_width,
            output_height=output_height,
            enable_dithering=enable_dithering,
            dithering_levels=dithering_levels,
            enable_variable_weight=enable_variable_weight,
            font_weight_variation=font_weight_variation,
            enable_transparency=enable_transparency,
            transparency_strength=transparency_strength,
            enable_multipass=enable_multipass,
            multipass_layers=multipass_layers,
            enable_stroke=enable_stroke,
            stroke_threshold=stroke_threshold,
            stroke_width=stroke_width,
            enable_kerning=enable_kerning,
            kerning_strength=kerning_strength
        )

        # The function returns a URL like '/media/generated_images/portrait_123456.png'
        # This is the temporary file - we'll rename it when user clicks "Save" on results page
        temp_filename = auto_generated_url.split('/')[-1]
        temp_filepath = os.path.join(settings.MEDIA_ROOT, 'generated_images', temp_filename)
        temp_image_url = auto_generated_url

        logger.info(f"Generated temporary file: {temp_filename}")
        logger.info(f"Will save with custom name '{custom_name}' when user clicks Save button")

        generation_time = time.time() - start_time

        # Save all parameters to session for "Modify" functionality and for saving later
        request.session['last_generation'] = {
            'image_path': image_path,
            'text': text,
            'custom_name': custom_name,
            'font_size': font_size,
            'pixel_size': pixel_size,
            'threshold': threshold,
            'contrast_factor': contrast_factor,
            'line_spacing': line_spacing,
            'text_spacing': text_spacing,
            'letter_spacing': letter_spacing,
            'scale_multiplier': scale_multiplier,
            'text_alignment': text_alignment,
            'grayscale_map': grayscale_map,
            'enable_dithering': enable_dithering,
            'dithering_levels': dithering_levels,
            'enable_variable_weight': enable_variable_weight,
            'font_weight_variation': font_weight_variation,
            'enable_transparency': enable_transparency,
            'transparency_strength': transparency_strength,
            'enable_multipass': enable_multipass,
            'multipass_layers': multipass_layers,
            'enable_stroke': enable_stroke,
            'stroke_threshold': stroke_threshold,
            'stroke_width': stroke_width,
            'enable_kerning': enable_kerning,
            'kerning_strength': kerning_strength,
            'generation_time': f"{generation_time:.2f}s",
            'temp_filename': temp_filename,
            'temp_image_url': temp_image_url,
            'is_saved': False  # Track whether user has saved this image
        }

        # Return success with redirect URL
        logger.info(f"✅ Generation complete in {generation_time:.2f}s, returning redirect to /ergot/results/")
        logger.info(f"Session data saved: {list(request.session.get('last_generation', {}).keys())}")
        return JsonResponse({
            'success': True,
            'redirect_url': '/ergot/results/',
            'generation_time': f"{generation_time:.2f}s"
        })

    except Exception as e:
        logger.error(f"Generate and view error: {e}")
        import traceback
        traceback.print_exc()
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


def dynamic_generate_view(request):
    """
    View for the dynamic generation interface.

    Displays an interactive control panel with real-time preview updates.
    Users can adjust parameters with sliders and see results immediately.

    If load_params=true is in query string, loads parameters from session
    (used when user clicks "Modify" from results page).
    """
    # Get available images and texts for selection
    images = Image.objects.all()
    texts = Text.objects.all()

    # Check if there's a selected image/text from GET parameters
    selected_image = None
    selected_text = None
    saved_params = None

    # Check if we should load parameters from session (Modify button)
    load_params = request.GET.get('load_params') == 'true'

    if load_params:
        # Load saved parameters from session
        saved_params = request.session.get('last_generation')
        if saved_params:
            # Try to find the image by path
            image_path = saved_params.get('image_path')
            if image_path:
                # Find image with matching path
                try:
                    selected_image = Image.objects.filter(image__icontains=image_path.split('/')[-1]).first()
                except:
                    pass

    # Otherwise check for direct image/text selection
    if not load_params:
        image_id = request.GET.get('image_id')
        text_id = request.GET.get('text_id')

        if image_id:
            try:
                selected_image = Image.objects.get(id=image_id)
            except Image.DoesNotExist:
                pass

        if text_id:
            try:
                selected_text = Text.objects.get(id=text_id)
            except Text.DoesNotExist:
                pass

    context = {
        'images': images,
        'texts': texts,
        'selected_image': selected_image,
        'selected_text': selected_text,
        'saved_params': saved_params,  # Pass saved parameters to template
    }

    return render(request, 'ergot/dynamic_generate.html', context)


# ============================================================================
# UPLOAD AND MANAGEMENT VIEWS
# ============================================================================

def upload_image_view(request):
    """
    View for uploading images to the database.

    Allows users to upload images that can be used as source material
    for text portrait generation without going through the admin interface.
    """
    if request.method == 'POST':
        name = request.POST.get('name')
        image_file = request.FILES.get('image')

        if not name or not image_file:
            error = "Please provide both a name and an image file."
            return render(request, 'ergot/upload_image.html', {'error': error})

        # Create and save the image
        image = Image(name=name, image=image_file)
        image.save()

        # Redirect to management page with success message
        from django.contrib import messages
        messages.success(request, f'Image "{name}" uploaded successfully!')
        return redirect('ergot:manage_images')

    return render(request, 'ergot/upload_image.html')


def upload_text_view(request):
    """
    View for uploading/creating text entries in the database.

    Allows users to save text content that can be used for text portrait
    generation without going through the admin interface.
    """
    if request.method == 'POST':
        name = request.POST.get('name')
        content = request.POST.get('content')

        if not name or not content:
            error = "Please provide both a name and text content."
            return render(request, 'ergot/upload_text.html', {'error': error})

        # Create and save the text
        text = Text(name=name, content=content)
        text.save()

        # Redirect to management page with success message
        from django.contrib import messages
        messages.success(request, f'Text "{name}" saved successfully!')
        return redirect('ergot:manage_texts')

    return render(request, 'ergot/upload_text.html')


def manage_images_view(request):
    """
    View for managing uploaded images.

    Displays all uploaded images with options to view, use in generation,
    or delete them.
    """
    images = Image.objects.all().order_by('-id')
    return render(request, 'ergot/manage_images.html', {'images': images})


def manage_texts_view(request):
    """
    View for managing saved texts.

    Displays all saved texts with options to view, edit, use in generation,
    or delete them.
    """
    texts = Text.objects.all().order_by('-id')
    return render(request, 'ergot/manage_texts.html', {'texts': texts})


def delete_image_view(request, image_id):
    """
    View for deleting an image from the database.

    Requires POST method for safety.
    """
    if request.method == 'POST':
        try:
            image = Image.objects.get(id=image_id)
            image_name = image.name
            # Delete the image file from disk
            if image.image:
                image.image.delete()
            # Delete the database record
            image.delete()

            from django.contrib import messages
            messages.success(request, f'Image "{image_name}" deleted successfully!')
        except Image.DoesNotExist:
            from django.contrib import messages
            messages.error(request, 'Image not found.')

    return redirect('ergot:manage_images')


def delete_text_view(request, text_id):
    """
    View for deleting a text from the database.

    Requires POST method for safety.
    """
    if request.method == 'POST':
        try:
            text = Text.objects.get(id=text_id)
            text_name = text.name
            text.delete()

            from django.contrib import messages
            messages.success(request, f'Text "{text_name}" deleted successfully!')
        except Text.DoesNotExist:
            from django.contrib import messages
            messages.error(request, 'Text not found.')

    return redirect('ergot:manage_texts')


def gallery_view(request):
    """
    View for displaying all saved generated images in a gallery.

    Shows thumbnails of all generated images with their names,
    generation time, and options to view full size or delete.
    """
    generated_images = GeneratedImage.objects.all().order_by('-id')
    return render(request, 'ergot/gallery.html', {'generated_images': generated_images})


def results_view(request):
    """
    Display the generated high-quality image with controls.

    Shows the final result with options to:
    - Download the image
    - Save the image (with custom name)
    - Modify the settings (return to dynamic page with parameters)
    - Navigate to other pages
    """
    # Get generation data from session
    generation_data = request.session.get('last_generation')

    if not generation_data:
        messages.warning(request, 'No generated image found. Please generate an image first.')
        return redirect('ergot:dynamic_generate')

    context = {
        'generation_data': generation_data,
        'images': Image.objects.all(),
        'texts': Text.objects.all()
    }

    return render(request, 'ergot/results.html', context)


@require_http_methods(["POST"])
def save_generated_image(request):
    """
    Save the generated image with custom name.

    This is called from the results page when user clicks the "Save Image" button.
    Renames the temporary file to the custom name chosen by the user.
    """
    import os
    import uuid
    from django.conf import settings

    logger.info("=== SAVE GENERATED IMAGE ENDPOINT CALLED ===")

    try:
        # Get generation data from session
        generation_data = request.session.get('last_generation')

        if not generation_data:
            return JsonResponse({
                'success': False,
                'error': 'No generation data found in session'
            }, status=400)

        # Check if already saved
        if generation_data.get('is_saved', False):
            logger.info("Image already saved, returning existing filename")
            return JsonResponse({
                'success': True,
                'message': 'Image already saved',
                'filename': generation_data.get('saved_filename'),
                'image_url': generation_data.get('saved_image_url'),
                'already_saved': True
            })

        # Get temp file info
        temp_filename = generation_data.get('temp_filename')

        # Get custom name from request body (user can edit it on results page)
        try:
            body = json.loads(request.body)
            custom_name = body.get('custom_name', '').strip()
            logger.info(f"Custom name from request: '{custom_name}'")
        except:
            # Fallback to session if no body provided
            custom_name = generation_data.get('custom_name', '').strip()
            logger.info(f"Custom name from session: '{custom_name}'")

        if not temp_filename:
            return JsonResponse({
                'success': False,
                'error': 'Missing temp filename'
            }, status=400)

        if not custom_name:
            return JsonResponse({
                'success': False,
                'error': 'Please provide a name for the image'
            }, status=400)

        # Build file paths
        temp_filepath = os.path.join(settings.MEDIA_ROOT, 'generated_images', temp_filename)

        # Verify temp file exists
        if not os.path.exists(temp_filepath):
            logger.error(f"Temp file not found: {temp_filepath}")
            return JsonResponse({
                'success': False,
                'error': 'Generated image file not found'
            }, status=404)

        # Create custom filename
        safe_name = "".join(c for c in custom_name if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_name = safe_name.replace(' ', '_')
        saved_filename = f"{safe_name}_{uuid.uuid4().hex[:6]}.png"
        saved_filepath = os.path.join(settings.MEDIA_ROOT, 'generated_images', saved_filename)

        # Rename temp file to custom name
        logger.info(f"Renaming {temp_filename} to {saved_filename}")
        os.rename(temp_filepath, saved_filepath)

        # Generate URL for saved file
        saved_image_url = f"{settings.MEDIA_URL}generated_images/{saved_filename}"

        # Create database record for the generated image
        generated_image = GeneratedImage.objects.create(
            name=custom_name,
            image=f"generated_images/{saved_filename}",  # Relative path for ImageField
            original_image=None,  # Could be enhanced later to track source image
            text=None,  # Could be enhanced later to track source text
            font_size=generation_data.get('font_size', 10),
            pixel_size=generation_data.get('pixel_size', 10),
            threshold=generation_data.get('threshold', 240),
            contrast_factor=generation_data.get('contrast_factor', 1.0),
            line_spacing=generation_data.get('line_spacing', 0),
            text_spacing=generation_data.get('text_spacing', 0),
            text_alignment=generation_data.get('text_alignment', 'center'),
            grayscale_map=generation_data.get('grayscale_map', 'linear')
        )
        logger.info(f"✅ Created database record for GeneratedImage: {generated_image.id}")

        # Update session to mark as saved
        generation_data['is_saved'] = True
        generation_data['saved_filename'] = saved_filename
        generation_data['saved_image_url'] = saved_image_url
        request.session['last_generation'] = generation_data
        request.session.modified = True

        logger.info(f"✅ Image saved successfully as {saved_filename}")

        return JsonResponse({
            'success': True,
            'message': f'Image saved as {saved_filename}',
            'filename': saved_filename,
            'image_url': saved_image_url
        })

    except Exception as e:
        logger.error(f"Save image error: {e}")
        import traceback
        traceback.print_exc()
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)