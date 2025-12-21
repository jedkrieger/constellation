from django.shortcuts import render, redirect
from.models import Text, Image, GeneratedImage
from.forms import GenerateImageForm, SaveImageForm
import cv2
import numpy as np
from PIL import Image as PILImage, ImageDraw, ImageFont
import os
import logging

logger = logging.getLogger(__name__)

def apply_dithering(image, levels=8):
    """Apply Floyd-Steinberg dithering for better tonal gradation"""
    height, width = image.shape
    img_float = image.astype(float).copy()

    # Quantization step
    step = 256 / levels

    for y in range(height - 1):
        for x in range(1, width - 1):
            old_pixel = img_float[y, x]
            new_pixel = np.round(old_pixel / step) * step
            img_float[y, x] = new_pixel
            error = old_pixel - new_pixel

            # Distribute error to neighbors (Floyd-Steinberg)
            img_float[y, x + 1] += error * 7/16
            img_float[y + 1, x - 1] += error * 3/16
            img_float[y + 1, x] += error * 5/16
            img_float[y + 1, x + 1] += error * 1/16

    return np.clip(img_float, 0, 255).astype(np.uint8)

def generate_text_based_image(image_path, text, font_size, threshold, contrast_factor, pixel_size,
                               line_spacing, text_spacing, text_alignment, grayscale_map, font_style,
                               output_width, output_height, enable_dithering=False, dithering_levels=8,
                               enable_variable_weight=False, font_weight_variation=0.3,
                               enable_transparency=False, transparency_strength=1.0,
                               enable_multipass=False, multipass_layers=2,
                               enable_stroke=False, stroke_threshold=100, stroke_width=1,
                               enable_kerning=False, kerning_strength=3):
    """
    Generate text-based portrait with advanced tonal enhancement options
    """
    # Load the image and convert to grayscale
    image = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)

    # Adjust contrast
    image = np.clip(image * contrast_factor, 0, 255).astype(np.uint8)

    # Resize image to match output dimensions if specified
    if output_width and output_height:
        image = cv2.resize(image, (output_width, output_height), interpolation=cv2.INTER_AREA)

    height, width = image.shape

    # Pixelate the image
    small_image = cv2.resize(image, (width // pixel_size, height // pixel_size), interpolation=cv2.INTER_LINEAR)
    pixelated_image = cv2.resize(small_image, (width, height), interpolation=cv2.INTER_NEAREST)

    # Extract grayscale values and create mask
    grayscale_values = cv2.resize(small_image, (width // pixel_size, height // pixel_size))

    # Apply dithering if enabled
    if enable_dithering:
        grayscale_values = apply_dithering(grayscale_values, dithering_levels)

    mask = grayscale_values < threshold

    # Map grayscale values based on user-defined mapping
    if grayscale_map == 'logarithmic':
        grayscale_values = np.log1p(grayscale_values) / np.log1p(255) * 255
    elif grayscale_map == 'linear':
        grayscale_values = grayscale_values

    # Create text-based portrait with transparency support if enabled
    if enable_transparency:
        text_image = PILImage.new('RGBA', (width, height), color=(255, 255, 255, 255))
    else:
        text_image = PILImage.new('L', (width, height), color=255)

    draw = ImageDraw.Draw(text_image)

    # Load primary font
    font = ImageFont.truetype(font_style, font_size)

    # Load alternative fonts for variable weight if enabled
    font_light = None
    font_medium = None
    if enable_variable_weight:
        try:
            # Try to load lighter/medium weight variants
            light_size = int(font_size * (1 - font_weight_variation))
            medium_size = int(font_size * (1 - font_weight_variation / 2))
            font_light = ImageFont.truetype(font_style, light_size)
            font_medium = ImageFont.truetype(font_style, medium_size)
        except:
            # Fallback to size variation if different weights aren't available
            font_light = font
            font_medium = font

    # Text handling: The modulo operator (%) automatically repeats text when needed
    # and naturally cuts off excess text when the image is filled
    # - If text is shorter than required: it repeats from the beginning indefinitely
    # - If text is longer than required: only the needed portion is used
    text_index = 0
    total_chars_needed = np.sum(mask)  # Count pixels that need characters

    for i in range(grayscale_values.shape[0]):
        for j in range(grayscale_values.shape[1]):
            if mask[i, j]:
                brightness = grayscale_values[i, j]
                char = text[text_index % len(text)]  # Modulo ensures infinite repetition
                text_index += 1

                # Determine text alignment
                x = j * pixel_size
                y = i * (pixel_size + line_spacing)
                if text_alignment == 'center':
                    x += (pixel_size - font_size) // 2
                elif text_alignment == 'right':
                    x += pixel_size - font_size

                # Apply kerning variation if enabled
                if enable_kerning:
                    kerning_offset = int(((255 - brightness) / 255) * kerning_strength)
                    x -= kerning_offset

                # Select font based on brightness for variable weight
                current_font = font
                if enable_variable_weight and font_light and font_medium:
                    if brightness < 85:
                        current_font = font  # Bold/largest for dark areas
                    elif brightness < 170:
                        current_font = font_medium
                    else:
                        current_font = font_light  # Light/smallest for bright areas

                # Calculate color/alpha
                if enable_transparency:
                    alpha = int((brightness / 255) * 255 * transparency_strength)
                    color = (0, 0, 0, alpha)
                else:
                    color = int((brightness / 255) * 255)

                # Draw stroke/outline for dark characters if enabled
                if enable_stroke and brightness < stroke_threshold:
                    outline_color = max(0, color if not enable_transparency else color[3] - 40)
                    if enable_transparency:
                        outline_color = (0, 0, 0, outline_color)

                    # Draw outline by offsetting
                    for offset_x in range(-stroke_width, stroke_width + 1):
                        for offset_y in range(-stroke_width, stroke_width + 1):
                            if offset_x != 0 or offset_y != 0:
                                draw.text((x + text_spacing + offset_x, y + offset_y),
                                        char, font=current_font, fill=outline_color)

                # Multi-pass rendering if enabled
                if enable_multipass and brightness < 200:
                    # Base layer
                    draw.text((x + text_spacing, y), char, font=current_font, fill=color)

                    # Additional layers for depth
                    for layer in range(1, multipass_layers):
                        layer_offset = layer
                        if enable_transparency:
                            layer_alpha = int(alpha * 0.3 / layer)
                            layer_color = (0, 0, 0, layer_alpha)
                        else:
                            layer_color = int(color * 0.5)

                        draw.text((x + text_spacing + layer_offset, y + layer_offset),
                                char, font=current_font, fill=layer_color)
                else:
                    # Standard single-pass rendering
                    draw.text((x + text_spacing, y), char, font=current_font, fill=color)

    # Convert RGBA to grayscale if transparency was used
    if enable_transparency:
        # Composite on white background
        background = PILImage.new('RGB', text_image.size, (255, 255, 255))
        background.paste(text_image, mask=text_image.split()[3])  # Use alpha as mask
        text_image = background.convert('L')

    # Log text usage statistics
    text_length = len(text)
    chars_used = text_index
    repetitions = chars_used / text_length if text_length > 0 else 0

    logger.info(f"Text Usage Statistics:")
    logger.info(f"  - Text provided: {text_length} characters")
    logger.info(f"  - Characters needed: {total_chars_needed}")
    logger.info(f"  - Characters used: {chars_used}")

    if chars_used > text_length:
        logger.info(f"  - Text was repeated {repetitions:.2f} times")
        logger.info(f"  - Text cycled through {int(repetitions)} complete times")
    elif chars_used < text_length:
        unused = text_length - chars_used
        logger.info(f"  - Only {(chars_used/text_length)*100:.1f}% of text was used")
        logger.info(f"  - {unused} characters were not needed and were cut off")
    else:
        logger.info(f"  - Text length perfectly matched image requirements")

    # Save the generated image to the app-specific media folder
    app_media_path = os.path.join('my_app', 'media', 'generated_images')
    os.makedirs(app_media_path, exist_ok=True)  # Ensure the directory exists
    temp_path = os.path.join(app_media_path, 'temp_image.png')
    text_image.save(temp_path)
    return temp_path

def generate_image_view(request):
    if request.method == 'POST':
        form = GenerateImageForm(request.POST, request.FILES)
        if form.is_valid():
            # Handle image selection or upload
            image = form.cleaned_data['image_upload'] or form.cleaned_data['image_select'].image.path

            # Handle text selection or upload
            text = form.cleaned_data['text_upload'] or form.cleaned_data['text_select'].content

            # Get basic parameters
            font_size = form.cleaned_data['font_size']
            threshold = form.cleaned_data['threshold']
            contrast_factor = form.cleaned_data['contrast_factor']
            pixel_size = form.cleaned_data['pixel_size']
            line_spacing = form.cleaned_data['line_spacing']
            text_spacing = form.cleaned_data['text_spacing']
            text_alignment = form.cleaned_data['text_alignment']
            grayscale_map = form.cleaned_data['grayscale_map']
            font_style = form.cleaned_data['font_style'].file.name if form.cleaned_data['font_style'] else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

            # Get advanced enhancement parameters
            enable_dithering = form.cleaned_data.get('enable_dithering', False)
            dithering_levels = form.cleaned_data.get('dithering_levels', 8)

            enable_variable_weight = form.cleaned_data.get('enable_variable_weight', False)
            font_weight_variation = form.cleaned_data.get('font_weight_variation', 0.3)

            enable_transparency = form.cleaned_data.get('enable_transparency', False)
            transparency_strength = form.cleaned_data.get('transparency_strength', 1.0)

            enable_multipass = form.cleaned_data.get('enable_multipass', False)
            multipass_layers = form.cleaned_data.get('multipass_layers', 2)

            enable_stroke = form.cleaned_data.get('enable_stroke', False)
            stroke_threshold = form.cleaned_data.get('stroke_threshold', 100)
            stroke_width = form.cleaned_data.get('stroke_width', 1)

            enable_kerning = form.cleaned_data.get('enable_kerning', False)
            kerning_strength = form.cleaned_data.get('kerning_strength', 3)

            # Generate image with all parameters
            generated_image_path = generate_text_based_image(
                image, text, font_size, threshold, contrast_factor, pixel_size,
                line_spacing, text_spacing, text_alignment, grayscale_map, font_style,
                None, None,  # output_width, output_height
                enable_dithering, dithering_levels,
                enable_variable_weight, font_weight_variation,
                enable_transparency, transparency_strength,
                enable_multipass, multipass_layers,
                enable_stroke, stroke_threshold, stroke_width,
                enable_kerning, kerning_strength
            )

            # Render the result
            return render(request, 'display_image.html', {
                'generated_image_path': generated_image_path,
                'form': SaveImageForm(),
                'image': image,
                'text': text,
                'font_size': font_size,
                'threshold': threshold,
                'contrast_factor': contrast_factor,
                'pixel_size': pixel_size,
                'line_spacing': line_spacing,
                'text_spacing': text_spacing,
                'text_alignment': text_alignment,
                'grayscale_map': grayscale_map,
                # Add advanced parameters to context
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
        # Check if user is modifying previous parameters (coming from result page)
        if request.GET.get('modify') == 'true':
            # Pre-fill form with previous values from URL parameters
            initial_data = {
                'font_size': request.GET.get('font_size', 10),
                'pixel_size': request.GET.get('pixel_size', 10),
                'threshold': request.GET.get('threshold', 240),
                'contrast_factor': request.GET.get('contrast_factor', 1.0),
                'line_spacing': request.GET.get('line_spacing', 0),
                'text_spacing': request.GET.get('text_spacing', 0),
                'text_alignment': request.GET.get('text_alignment', 'center'),
                'grayscale_map': request.GET.get('grayscale_map', 'linear'),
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
            form = GenerateImageForm(initial=initial_data)
        else:
            # New form with default values
            form = GenerateImageForm()

    return render(request,'ergot/generate_image.html', {'form': form})

def save_image_view(request):
    if request.method == 'POST':
        form = SaveImageForm(request.POST)
        if form.is_valid():
            name = form.cleaned_data['name']
            # Save the generated image
            generated_image = GeneratedImage(
                name=name,
                image='generated_images/temp_image.png',
                original_image=Image.objects.get(name=request.POST['image_name']),
                text=Text.objects.get(name=request.POST['text_name']),
                font_size=request.POST['font_size'],
                threshold=request.POST['threshold'],
                contrast_factor=request.POST['contrast_factor'],
                pixel_size=request.POST['pixel_size'],
                line_spacing=request.POST['line_spacing'],
                text_spacing=request.POST['text_spacing'],
                text_alignment=request.POST['text_alignment'],
                grayscale_map=request.POST['grayscale_map']
            )
            generated_image.save()
            return redirect('generate_image')
    return redirect('generate_image')