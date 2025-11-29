from django.shortcuts import render, redirect
from.models import Text, Image, GeneratedImage
from.forms import GenerateImageForm, SaveImageForm
import cv2
import numpy as np
from PIL import Image as PILImage, ImageDraw, ImageFont
import os

def generate_text_based_image(image_path, text, font_size, threshold, contrast_factor, pixel_size, line_spacing, text_spacing, text_alignment, grayscale_map, font_style, output_width, output_height):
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
    mask = grayscale_values < threshold

    # Map grayscale values based on user-defined mapping
    if grayscale_map == 'logarithmic':
        grayscale_values = np.log1p(grayscale_values) / np.log1p(255) * 255
    elif grayscale_map == 'linear':
        grayscale_values = grayscale_values

    # Create text-based portrait
    text_image = PILImage.new('L', (width, height), color=255)
    draw = ImageDraw.Draw(text_image)
    font = ImageFont.truetype(font_style, font_size)

    text_index = 0
    for i in range(grayscale_values.shape[0]):
        for j in range(grayscale_values.shape[1]):
            if mask[i, j]:
                brightness = grayscale_values[i, j]
                char = text[text_index % len(text)]
                text_index += 1
                color = int((brightness / 255) * 255)

                # Determine text alignment
                x = j * pixel_size
                y = i * (pixel_size + line_spacing)
                if text_alignment == 'center':
                    x += (pixel_size - font_size) // 2
                elif text_alignment == 'right':
                    x += pixel_size - font_size
                
                draw.text((x + text_spacing, y), char, font=font, fill=color)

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
            
            # Get parameters
            font_size = form.cleaned_data['font_size']
            threshold = form.cleaned_data['threshold']
            contrast_factor = form.cleaned_data['contrast_factor']
            pixel_size = form.cleaned_data['pixel_size']
            line_spacing = form.cleaned_data['line_spacing']
            text_spacing = form.cleaned_data['text_spacing']
            text_alignment = form.cleaned_data['text_alignment']
            grayscale_map = form.cleaned_data['grayscale_map']
            font_style = form.cleaned_data['font_style'].file.name if form.cleaned_data['font_style'] else "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            
            # Generate image
            generated_image_path = generate_text_based_image(image, text, font_size, threshold, contrast_factor, pixel_size, line_spacing, text_spacing, text_alignment, grayscale_map, font_style, None, None)
            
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
                'grayscale_map': grayscale_map
            })
    else:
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