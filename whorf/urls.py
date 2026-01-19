"""
Whorf Application URL Configuration

This module defines the URL patterns for the Whorf real-time video installation app.

URL Structure:
    /whorf/ - Main live view with video feed and controls
    /whorf/settings/ - Settings page for adjusting rendering parameters
    /whorf/api/process-frame/ - API endpoint for processing video frames
    /whorf/api/add-word/ - API endpoint for adding words from speech recognition
    /whorf/api/get-text/ - API endpoint for retrieving current text buffer

All API endpoints are designed to be called via JavaScript from the live view page.

Routes:
    - '' (root): Live installation interface with webcam and speech controls
    - 'settings/': Form for adjusting rendering and performance settings
    - 'api/process-frame/': POST endpoint for real-time frame processing
    - 'api/add-word/': POST endpoint for adding speech-to-text words
    - 'api/get-text/': GET endpoint for retrieving text buffer

Example URLs (assuming project mounted at /whorf/):
    http://localhost:8000/whorf/                      - Live view
    http://localhost:8000/whorf/settings/             - Settings page
    http://localhost:8000/whorf/api/process-frame/    - Frame processing API
    http://localhost:8000/whorf/api/add-word/         - Add word API
    http://localhost:8000/whorf/api/get-text/         - Get text API
"""

from django.urls import path
from . import views

# App namespace for URL reversal (e.g., {% url 'whorf:live' %})
app_name = 'whorf'

urlpatterns = [
    # ============================================================
    # Main Interface
    # ============================================================

    # Live view - main page with video feed, speech controls, and processing
    # GET: Display live interface with webcam and controls
    path('', views.live_view, name='live'),

    # ============================================================
    # Settings
    # ============================================================

    # Settings page - adjust rendering and performance parameters
    # GET: Display settings form
    # POST: Save updated settings and redirect to live view
    path('settings/', views.settings_view, name='settings'),

    # ============================================================
    # API Endpoints (called via JavaScript)
    # ============================================================

    # Process video frame with text overlay
    # POST: Send base64-encoded frame, receive processed frame
    # Used by live view to render frames in real-time
    path('api/process-frame/', views.process_frame, name='process_frame'),

    # Add word(s) to conversation buffer
    # POST: Send word or words from speech recognition
    # Automatically cleans up old words to maintain rolling buffer
    path('api/add-word/', views.add_word, name='add_word'),

    # Get current text buffer contents
    # GET: Retrieve current buffer as space-separated string
    # Useful for monitoring or displaying the conversation text
    path('api/get-text/', views.get_text, name='get_text'),
]
