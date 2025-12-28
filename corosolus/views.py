from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse
from .models import Line
from .forms import UploadLinesForm
from .utils import get_poetic_analysis, clean_rtf_text
import logging
import random

logger = logging.getLogger(__name__)

def upload_lines_view(request):
    """
    View for uploading a text file containing lines of verse.
    Each line is analyzed for meter, rhyme, syllable count, and metrical feet,
    then saved to the Line model.
    """
    if request.method == 'POST':
        form = UploadLinesForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES['file']

            # Read the file content
            try:
                # Decode the file content
                content = uploaded_file.read().decode('utf-8')
                lines = [line.strip() for line in content.split('\n') if line.strip()]

                # Process each line
                success_count = 0
                error_count = 0

                for line_text in lines:
                    try:
                        # Clean RTF codes from the line
                        cleaned_line = clean_rtf_text(line_text)

                        # Skip if line is empty after cleaning
                        if not cleaned_line:
                            continue

                        # Get poetic analysis for the line
                        analysis = get_poetic_analysis(cleaned_line)

                        # Create and save Line object
                        line_obj = Line(
                            phrase=cleaned_line[:100],  # Truncate to max_length if needed
                            meter=analysis['meter'][:50],  # Truncate to max_length
                            metrical_feet=analysis['metrical_feet'],
                            syllable_count=analysis['syllable_count'],
                            meter_type=analysis['meter_type'][:50],  # Truncate to max_length
                            rhyme=analysis['rhyme'][:50],  # Truncate to max_length
                        )
                        line_obj.save()
                        success_count += 1

                        logger.info(f"Saved line: {cleaned_line[:50]}... | "
                                  f"Meter: {analysis['meter_type']} | "
                                  f"Syllables: {analysis['syllable_count']} | "
                                  f"Feet: {analysis['metrical_feet']}")

                    except Exception as e:
                        error_count += 1
                        logger.error(f"Error processing line '{line_text[:50]}...': {e}")

                # Display success message
                if success_count > 0:
                    messages.success(request,
                                   f"Successfully imported {success_count} line(s).")
                if error_count > 0:
                    messages.warning(request,
                                   f"Failed to import {error_count} line(s). Check logs for details.")

                return redirect('corosolus:upload_lines')

            except Exception as e:
                logger.error(f"Error reading file: {e}")
                messages.error(request, f"Error reading file: {e}")

    else:
        form = UploadLinesForm()

    # Get recently uploaded lines to display
    recent_lines = Line.objects.all().order_by('-created')[:10]

    return render(request, 'corosolus/upload_lines.html', {
        'form': form,
        'recent_lines': recent_lines
    })


def display_lines_view(request):
    """
    View for displaying random lines with fade in/out effects.
    Shows the main display page where lines will be shown.
    """
    return render(request, 'corosolus/display_lines.html')


def get_random_line(request):
    """
    API endpoint that returns a random line with random styling.
    Returns JSON with line text and high-contrast color, proper positioning.
    """
    # Get all lines from database
    lines = Line.objects.all()

    if not lines.exists():
        return JsonResponse({
            'error': 'No lines available in database'
        }, status=404)

    # Select a random line
    random_line = random.choice(lines)

    # Increment display counter
    random_line.display_counter += 1
    random_line.save()

    # Generate random font size (between 24px and 72px)
    font_size = random.randint(24, 72)

    # Generate high-contrast color against dark background
    # Background is dark blue gradient (#1a1a2e to #0f3460)
    # Generate bright, saturated colors for good contrast
    color_options = [
        # Bright colors with high luminance
        lambda: f"rgb({random.randint(200, 255)}, {random.randint(200, 255)}, {random.randint(100, 255)})",  # Bright yellow/white tints
        lambda: f"rgb({random.randint(100, 255)}, {random.randint(200, 255)}, {random.randint(200, 255)})",  # Bright cyan/green tints
        lambda: f"rgb({random.randint(200, 255)}, {random.randint(100, 255)}, {random.randint(200, 255)})",  # Bright magenta/pink tints
        lambda: f"rgb(255, {random.randint(150, 255)}, {random.randint(100, 180)})",  # Bright orange/coral
        lambda: f"rgb({random.randint(150, 255)}, 255, {random.randint(100, 180)})",  # Bright lime/green
        lambda: f"rgb({random.randint(100, 180)}, {random.randint(200, 255)}, 255)",  # Bright sky blue
    ]
    color = random.choice(color_options)()

    # Calculate safe positioning to avoid UI elements and ensure full visibility
    # Stats panel: top-left (0-20% width, 0-15% height when expanded)
    # Controls: bottom-right (80-100% width, 85-100% height)
    # Safe area for text positioning:
    # X: 5% to 75% (leave room for text width, avoid controls)
    # Y: 5% to 70% (leave room for text height and controls at bottom)

    # Estimate text width based on font size and character count
    # Average character width ≈ 0.6 * font_size in pixels
    estimated_text_width_px = len(random_line.phrase) * (font_size * 0.6)
    viewport_width_px = 1920  # Assume standard viewport, will be constrained by max-width anyway
    text_width_percent = (estimated_text_width_px / viewport_width_px) * 100

    # Adjust max X position based on text width (but cap at 90% for max-width constraint)
    max_position_x = min(75, 90 - text_width_percent)
    position_x = random.randint(5, max(5, int(max_position_x)))

    # Y position: avoid stats panel at top (5-15%) and controls at bottom (75%+)
    position_y = random.randint(15, 70)

    return JsonResponse({
        'phrase': random_line.phrase,
        'meter_type': random_line.meter_type,
        'syllable_count': random_line.syllable_count,
        'font_size': font_size,
        'color': color,
        'position_x': position_x,
        'position_y': position_y,
        'display_count': random_line.display_counter
    })
