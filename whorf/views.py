"""
Whorf Application Views

This module handles all HTTP requests for the Whorf real-time video installation.
It provides endpoints for the live view, frame processing, speech-to-text word capture,
and settings management.

Views:
    - live_view: Main page with video feed and controls
    - process_frame: API endpoint to process video frames with text overlay
    - add_word: API endpoint to add words from speech recognition
    - get_text: API endpoint to retrieve current text buffer
    - settings_view: Settings page for adjusting rendering parameters
"""

from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import cv2
import numpy as np
import base64
import logging

from .models import ConversationWord, InstallationSettings
from .rendering import render_realtime_frame, pil_to_base64

# Configure logging for debugging and error tracking
logger = logging.getLogger(__name__)


def live_view(request):
    """
    Main view for the live installation interface.

    Renders the live.html template which contains:
    - Video feed from webcam (WebRTC)
    - Processed video display
    - Speech recognition controls
    - Status indicators for camera and microphone
    - FPS and word count displays

    Args:
        request: Django HttpRequest object

    Returns:
        HttpResponse: Rendered live.html template with context data

    Context:
        settings: Current InstallationSettings object
        recent_text: Current text buffer content
        word_count: Number of words in buffer
    """
    # Get the active settings profile
    settings = InstallationSettings.get_active()

    # Retrieve recent text from the rolling buffer
    recent_text = ConversationWord.get_recent_text(
        max_words=settings.max_words,
        max_age_seconds=settings.buffer_age_seconds
    )

    # Prepare context data for template
    context = {
        'settings': settings,
        'recent_text': recent_text,
        'word_count': len(recent_text.split()) if recent_text else 0
    }

    return render(request, 'whorf/live.html', context)


@csrf_exempt  # Disable CSRF for API endpoint (called from JavaScript)
@require_http_methods(["POST"])  # Only accept POST requests
def process_frame(request):
    """
    Process a video frame with text overlay.

    This is the main API endpoint for real-time video processing.
    It receives a base64-encoded video frame from the browser,
    renders it with the current text buffer, and returns the
    processed frame as base64.

    The processing pipeline:
    1. Decode base64 frame to numpy array
    2. Retrieve current text buffer
    3. Apply rendering with text overlay
    4. Encode result as base64
    5. Return JSON response

    Args:
        request: Django HttpRequest with POST data containing:
            - frame (str): Base64-encoded JPEG image from webcam

    Returns:
        JsonResponse with:
            - success (bool): Whether processing succeeded
            - image (str): Base64-encoded processed frame
            - word_count (int): Number of words in current buffer
            - fps (int): Target FPS from settings

        Or on error:
            - success (bool): False
            - error (str): Error message
            - status code: 400 or 500

    Example Request:
        POST /whorf/api/process-frame/
        {
            "frame": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
        }

    Example Response:
        {
            "success": true,
            "image": "data:image/jpeg;base64,/9j/4AAQSkZJRg...",
            "word_count": 42,
            "fps": 12
        }
    """
    try:
        # Get the active settings for rendering parameters
        settings = InstallationSettings.get_active()

        # Extract frame data from POST request
        frame_data = request.POST.get('frame')
        if not frame_data:
            return JsonResponse({'success': False, 'error': 'No frame data'}, status=400)

        # Remove data URL prefix if present (e.g., "data:image/jpeg;base64,")
        if 'base64,' in frame_data:
            frame_data = frame_data.split('base64,')[1]

        # Decode base64 string to image bytes
        img_bytes = base64.b64decode(frame_data)

        # Convert bytes to numpy array
        nparr = np.frombuffer(img_bytes, np.uint8)

        # Decode numpy array to OpenCV image (BGR format)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        # Validate decoded frame
        if frame is None:
            return JsonResponse({'success': False, 'error': 'Could not decode frame'}, status=400)

        # Get recent text from the rolling buffer
        text = ConversationWord.get_recent_text(
            max_words=settings.max_words,
            max_age_seconds=settings.buffer_age_seconds
        )

        # Use default text if buffer is empty
        if not text:
            text = "Speak to see your words..."

        # Render the frame with text overlay
        rendered = render_realtime_frame(frame, text, settings)

        # Convert PIL Image to base64 string for transmission
        img_base64 = pil_to_base64(rendered)

        # Return successful response with processed image
        return JsonResponse({
            'success': True,
            'image': img_base64,
            'word_count': len(text.split()),
            'fps': settings.target_fps
        })

    except Exception as e:
        # Log error with full traceback for debugging
        logger.error(f"Frame processing error: {e}")
        import traceback
        traceback.print_exc()

        # Return error response
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt  # Disable CSRF for API endpoint (called from JavaScript)
@require_http_methods(["POST"])  # Only accept POST requests
def add_word(request):
    """
    Add words to the conversation buffer from speech recognition.

    This endpoint receives words captured by the browser's Web Speech API
    and stores them in the database for use in rendering. It automatically
    cleans up old words to maintain the rolling buffer.

    The endpoint accepts either a single word or multiple words separated
    by spaces. Each word is stored with a timestamp for buffer management.

    Args:
        request: Django HttpRequest with POST data containing:
            - word (str): Single word to add (optional)
            - words (str): Space-separated words to add (optional)

    Returns:
        JsonResponse with:
            - success (bool): Whether operation succeeded
            - word_count (int): Total words in buffer after adding
            - added (int): Number of words that were added

        Or on error:
            - success (bool): False
            - error (str): Error message
            - status code: 400 or 500

    Example Request:
        POST /whorf/api/add-word/
        {
            "words": "hello world this is a test"
        }

    Example Response:
        {
            "success": true,
            "word_count": 42,
            "added": 6
        }
    """
    try:
        # Get word(s) from POST request
        word = request.POST.get('word', '').strip()
        words = request.POST.get('words', '').strip()

        # Validate that at least one parameter was provided
        if not word and not words:
            return JsonResponse({'success': False, 'error': 'No word provided'}, status=400)

        # Handle multiple words or single word
        if words:
            # Split space-separated words into list
            word_list = words.split()
        else:
            # Single word as list
            word_list = [word]

        # Add each word to the database with current timestamp
        for w in word_list:
            if w:  # Skip empty strings from extra spaces
                ConversationWord.objects.create(word=w)

        # Cleanup old words to maintain rolling buffer
        settings = InstallationSettings.get_active()
        ConversationWord.cleanup_old(settings.buffer_age_seconds)

        # Get updated text buffer to return current count
        text = ConversationWord.get_recent_text()
        word_count = len(text.split()) if text else 0

        # Return success response with updated counts
        return JsonResponse({
            'success': True,
            'word_count': word_count,
            'added': len(word_list)
        })

    except Exception as e:
        # Log error for debugging
        logger.error(f"Add word error: {e}")

        # Return error response
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_http_methods(["GET"])  # Only accept GET requests
def get_text(request):
    """
    Get the current text buffer contents.

    This endpoint retrieves the current rolling buffer of words
    that are being used for rendering. Useful for monitoring
    or displaying the current conversation text.

    Args:
        request: Django HttpRequest

    Returns:
        JsonResponse with:
            - success (bool): Whether operation succeeded
            - text (str): Current buffer content as space-separated string
            - word_count (int): Number of words in buffer

        Or on error:
            - success (bool): False
            - error (str): Error message
            - status code: 500

    Example Request:
        GET /whorf/api/get-text/

    Example Response:
        {
            "success": true,
            "text": "hello world this is a test of the system",
            "word_count": 9
        }
    """
    try:
        # Get active settings for buffer parameters
        settings = InstallationSettings.get_active()

        # Retrieve text from rolling buffer
        text = ConversationWord.get_recent_text(
            max_words=settings.max_words,
            max_age_seconds=settings.buffer_age_seconds
        )

        # Return buffer contents
        return JsonResponse({
            'success': True,
            'text': text,
            'word_count': len(text.split()) if text else 0
        })

    except Exception as e:
        # Log error for debugging
        logger.error(f"Get text error: {e}")

        # Return error response
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


def settings_view(request):
    """
    View for adjusting installation settings.

    Provides a web interface for modifying rendering and performance
    parameters. Changes are saved to the database and take effect
    immediately on the live view.

    GET: Display settings form with current values
    POST: Update settings and redirect to live view

    Args:
        request: Django HttpRequest

    Returns:
        On GET: Rendered settings.html template
        On POST: Redirect to live view after saving

    Context (GET):
        settings: Current InstallationSettings object

    Form Fields (POST):
        Rendering:
            - font_size (int): Font size in pixels
            - pixel_size (int): Pixel block size
            - threshold (int): Brightness threshold 0-255
            - contrast_factor (float): Contrast multiplier
            - text_alignment (str): 'left', 'center', or 'right'
            - enable_transparency (bool): Enable transparency rendering
            - invert_rendering (bool): Invert rendering mode (text on background vs bodies)

        Performance:
            - target_fps (int): Target frames per second
            - resolution_scale (float): Processing resolution multiplier
    """
    # Get the active settings profile
    settings = InstallationSettings.get_active()

    if request.method == 'POST':
        # Update settings from form data
        # Use current values as defaults if form fields are missing

        # Rendering settings
        settings.font_size = int(request.POST.get('font_size', settings.font_size))
        settings.pixel_size = int(request.POST.get('pixel_size', settings.pixel_size))
        settings.threshold = int(request.POST.get('threshold', settings.threshold))
        settings.contrast_factor = float(request.POST.get('contrast_factor', settings.contrast_factor))
        settings.text_alignment = request.POST.get('text_alignment', settings.text_alignment)

        # Performance settings
        settings.target_fps = int(request.POST.get('target_fps', settings.target_fps))
        settings.resolution_scale = float(request.POST.get('resolution_scale', settings.resolution_scale))

        # Boolean settings (checkboxes are 'on' when checked, absent when unchecked)
        settings.enable_transparency = request.POST.get('enable_transparency') == 'on'
        settings.invert_threshold = request.POST.get('invert_threshold') == 'on'

        # Save updated settings to database
        settings.save()

        # Redirect to live view to see changes in effect
        return redirect('whorf:live')

    # GET request - display form with current settings
    context = {'settings': settings}
    return render(request, 'whorf/settings.html', context)
