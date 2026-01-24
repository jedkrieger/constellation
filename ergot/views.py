from django.shortcuts import render, redirect
from.models import Text, Image, GeneratedImage
from.forms import GenerateImageForm, SaveImageForm
import cv2
import numpy as np
from PIL import Image as PILImage, ImageDraw, ImageFont
import os
import logging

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

def generate_text_based_image(image_path, text, font_size, threshold, contrast_factor, pixel_size,
                               line_spacing, text_spacing, letter_spacing, scale_multiplier, text_alignment, grayscale_map, font_style,
                               output_width, output_height, enable_dithering=False, dithering_levels=8,
                               enable_variable_weight=False, font_weight_variation=0.3,
                               enable_transparency=False, transparency_strength=1.0,
                               enable_multipass=False, multipass_layers=2,
                               enable_stroke=False, stroke_threshold=100, stroke_width=1,
                               enable_kerning=False, kerning_strength=3):
    """
    Generate a text-based portrait from an image and text string.

    This is the core function that transforms an input image into a portrait
    made entirely of text characters. The brightness of each pixel determines
    which character is placed and how dark/light it appears.

    The function supports numerous parameters for fine-tuning the output,
    including spacing controls, alignment, grayscale mapping, and advanced
    tonal enhancements like dithering, variable font weights, transparency,
    multi-pass rendering, stroke outlines, and kerning variation.

    Args:
        image_path (str): Filesystem path to source image
        text (str): Text string to use for rendering
        font_size (int): Size of characters in pixels (5-50)
        threshold (int): Brightness cutoff; pixels darker than this get text (0-255)
        contrast_factor (float): Contrast multiplier applied to source image (0.5-2.0)
        pixel_size (int): Size of pixel blocks; larger = more abstract (5-50)
        line_spacing (int): Vertical spacing between rows in pixels (0-10)
        text_spacing (int): Horizontal offset applied when drawing characters (0-10)
        letter_spacing (int): Uniform horizontal spacing between characters (-10 to 20)
        scale_multiplier (float): Final output scaling factor (0.5-3.0)
        text_alignment (str): Horizontal alignment within pixel blocks ('left', 'center', 'right')
        grayscale_map (str): Brightness mapping method ('linear' or 'logarithmic')
        font_style (str): Path to TrueType font file (.ttf)
        output_width (int): Target output width in pixels (None = auto)
        output_height (int): Target output height in pixels (None = auto)
        enable_dithering (bool): Apply Floyd-Steinberg dithering
        dithering_levels (int): Number of quantization levels for dithering (2-16)
        enable_variable_weight (bool): Use different font sizes for different brightnesses
        font_weight_variation (float): Amount of font size variation (0.1-1.0)
        enable_transparency (bool): Use alpha transparency for smoother gradations
        transparency_strength (float): Alpha multiplier (0.3-1.0)
        enable_multipass (bool): Render multiple layers for depth
        multipass_layers (int): Number of rendering passes (2-4)
        enable_stroke (bool): Add outlines to dark characters
        stroke_threshold (int): Brightness below which stroke is applied (0-255)
        stroke_width (int): Thickness of stroke in pixels (1-3)
        enable_kerning (bool): Vary spacing based on brightness
        kerning_strength (int): Maximum spacing adjustment in pixels (1-10)

    Returns:
        str: URL path to the generated image (e.g., '/media/generated_images/portrait_123456.png')

    Processing Pipeline:
        1. Load and preprocess image (grayscale, contrast, resize, pixelate)
        2. Apply optional dithering to grayscale values
        3. Create brightness mask based on threshold
        4. Apply grayscale mapping (linear or logarithmic)
        5. Set up canvas (RGBA if transparency, grayscale otherwise)
        6. Load fonts (primary + optional light/medium for variable weight)
        7. Iterate through pixels and render characters based on brightness
        8. Apply optional scaling to final output
        9. Save to media/generated_images/ and return URL path

    Text Handling:
        - Text automatically repeats if shorter than needed (using modulo operator)
        - Text is truncated if longer than needed
        - Statistics logged about text usage (repetitions or truncation)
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
    # STEP 12: SAVE IMAGE TO DISK
    # ========================================================================

    from django.conf import settings

    # Create generated_images directory if it doesn't exist
    generated_images_dir = os.path.join(settings.MEDIA_ROOT, 'generated_images')
    os.makedirs(generated_images_dir, exist_ok=True)

    # Generate unique filename using Unix timestamp
    # Format: portrait_1234567890.png
    import time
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
                # DEFAULT SYSTEM FONT
                # Arial Bold is available on macOS by default
                # TODO: Add cross-platform font detection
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

    NOTE: This function is currently not fully implemented.
    TODO: Implement proper image file handling and parameter storage.

    Args:
        request (HttpRequest): Django request object
                              Expected POST data includes:
                              - name: User-provided name for the portrait
                              - image_name: Name of source image
                              - text_name: Name of source text
                              - All generation parameters (hidden fields from form)

    Returns:
        HttpResponse: Redirect to generate_image view

    Current Limitations:
        - Hardcoded temp image path instead of actual generated image
        - Doesn't store all advanced enhancement parameters
        - No error handling for missing Image/Text objects
        - No user feedback on success/failure
    """

    if request.method == 'POST':
        form = SaveImageForm(request.POST)

        if form.is_valid():
            # Extract user-provided name
            name = form.cleaned_data['name']

            # Create GeneratedImage record
            # TODO: This implementation has several issues:
            # 1. 'generated_images/temp_image.png' is hardcoded (should use actual generated image)
            # 2. Image.objects.get(name=...) will fail if image was uploaded (not in DB)
            # 3. Text.objects.get(name=...) will fail if text was typed in (not in DB)
            # 4. Only stores basic parameters, not advanced enhancements
            # 5. No error handling for DoesNotExist exceptions
            generated_image = GeneratedImage(
                name=name,
                image='generated_images/temp_image.png',  # FIXME: Use actual image
                original_image=Image.objects.get(name=request.POST['image_name']),  # FIXME: Handle uploads
                text=Text.objects.get(name=request.POST['text_name']),  # FIXME: Handle typed text
                font_size=request.POST['font_size'],
                threshold=request.POST['threshold'],
                contrast_factor=request.POST['contrast_factor'],
                pixel_size=request.POST['pixel_size'],
                line_spacing=request.POST['line_spacing'],
                text_spacing=request.POST['text_spacing'],
                text_alignment=request.POST['text_alignment'],
                grayscale_map=request.POST['grayscale_map']
                # TODO: Add letter_spacing, scale_multiplier, and all advanced parameters
            )
            generated_image.save()

            # Redirect back to generation form
            # TODO: Add success message or redirect to gallery view
            return redirect('generate_image')

    # If not POST or form invalid, redirect to generation form
    # TODO: Preserve error messages
    return redirect('generate_image')