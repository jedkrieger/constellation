# Whorf - Live Text-Based Video Installation

A real-time proof-of-concept Django application for transforming live video feeds into text-based portraits using captured speech.

## Overview

Whorf is a web-based art installation that captures video from your webcam and audio from your microphone, using the spoken words to create a live text-based portrait effect. As you speak, your words are added to a rolling buffer and used to render the video feed in real-time, creating an ever-evolving text portrait composed of your own conversation.

The application is designed as a proof-of-concept for gallery installations where cameras capture visitors and microphones pick up conversations, projecting the resulting text-based video portraits on screens.

## Features

- **Live Video Processing**: Real-time webcam capture with optimized rendering (default: 10-15 fps)
- **Speech-to-Text**: Browser-based Web Speech API integration (Chrome/Edge only)
- **Rolling Text Buffer**: Maintains last 500 words / 10 minutes of conversation
- **Advanced Body Recognition**: Edge detection emphasizes body contours for clear shape definition
  - Distinguishes bodies from background
  - Highlights faces, heads, torsos, and limbs
  - Uses Canny edge detection + adaptive darkening
- **Adjustable Settings**: Comprehensive controls for rendering and performance
  - Font size (5-30px)
  - Pixel block size (5-40)
  - Brightness threshold (0-255)
  - Contrast factor (0.5-2.0)
  - Text alignment (left/center/right)
  - Transparency toggle
  - Target FPS (5-30)
  - Resolution scaling (0.3-1.0)
- **Real-Time Performance**: Optimized for smooth video processing
  - Asynchronous frame processing (no blocking)
  - Intelligent frame skipping when CPU is busy
  - Resolution downscaling for speed
  - Efficient pixelation algorithm
  - Smart threshold-based rendering
  - Configurable quality/performance balance
- **Gallery Installation Ready**: Designed as proof-of-concept for larger installations

## Usage

### 1. Start the Server

```bash
cd /Users/jedkrieger/Projects/five/constellation
python3 manage.py runserver
```

### 2. Open the Live View

Navigate to: `http://localhost:8000/whorf/`

### 3. Grant Permissions

- Allow camera access when prompted
- Allow microphone access when prompted (if using speech)

### 4. Start Processing

1. Click **"Start"** to begin processing video frames
2. Click **"Enable Speech"** to start speech recognition
3. Speak naturally - your words will appear in the text buffer
4. The video will update in real-time showing your image composed of your words

### 5. Optional Controls

- **Show Transcript**: Display recent spoken words at bottom of screen
- **Settings**: Adjust rendering parameters for performance/quality

## Settings

Access settings at: `http://localhost:8000/whorf/settings/`

### Rendering Settings

- **Font Size** (5-30px, default: 8px)
  - Controls size of rendered text
  - Smaller = finer detail, Larger = more readable text

- **Pixel Block Size** (5-40, default: 15)
  - Size of pixelation blocks
  - Smaller = more detail but slower, Larger = faster but more abstract

- **Brightness Threshold** (0-255, default: 240)
  - Pixels darker than this value get text
  - Higher = more text coverage, Lower = text only on darkest areas

- **Contrast Factor** (0.5-2.0, default: 1.0)
  - Contrast multiplier applied before rendering
  - 1.0 = original contrast, >1.0 = more contrast (better shape recognition), <1.0 = less contrast

- **Text Alignment** (left/center/right, default: center)
  - Character position within pixel blocks

- **Enable Transparency** (default: True)
  - Use alpha channel for smooth tonal variation
  - Recommended for better quality

### Performance Settings

- **Target FPS** (5-30, default: 12)
  - Target frames per second for video processing
  - Higher = smoother but more CPU intensive
  - Recommended: 8-12 for laptops, 15-20 for desktops

- **Resolution Scale** (0.3-1.0, default: 0.5)
  - Processing resolution multiplier
  - Process at reduced resolution then upscale for display
  - 0.5 = half resolution (4x faster)
  - Lower = faster, Higher = better quality

### Text Buffer Settings (in models, not adjustable via UI)

- **Max Words**: 500 words maximum in buffer
- **Buffer Age**: 600 seconds (10 minutes)

### Recommended Presets

**For Smooth Real-Time:**
- Resolution Scale: 0.3-0.5
- Pixel Size: 15-20
- Target FPS: 10-12
- Contrast: 1.2-1.4

**For Better Quality:**
- Resolution Scale: 0.7-1.0
- Pixel Size: 8-12
- Target FPS: 8-10
- Contrast: 1.4-1.6

**For Maximum Speed:**
- Resolution Scale: 0.3
- Pixel Size: 25-30
- Target FPS: 8
- Contrast: 1.0

## Technical Details

### Architecture

```
Browser (Camera/Mic)
  ↓
JavaScript captures frame
  ↓
Sends to Django backend
  ↓
Optimized rendering with text buffer
  ↓
Returns processed frame as base64
  ↓
Displays in browser
```

### Performance Optimizations

1. **Resolution Scaling**: Process at reduced resolution (default 80%), upscale for display
2. **Edge Detection**: Canny algorithm emphasizes body contours for better recognition
3. **Asynchronous Processing**: Frames processed without blocking the capture loop
4. **Intelligent Frame Skipping**: Automatically skips frames when processing is behind
5. **Simplified Rendering**: Transparency only, no multipass/dithering
6. **Efficient Font Loading**: Single font, cached
7. **Frame Rate Control**: Target 15 fps (adjustable 5-30 fps)
8. **Rolling Buffer**: Database cleanup prevents memory bloat

### Browser Compatibility

**Recommended:** Chrome or Microsoft Edge
- Full WebRTC support
- Web Speech API built-in
- Best performance

**Limited:** Firefox
- WebRTC works
- No Web Speech API (speech recognition won't work)

**Not Supported:** Safari
- Limited WebRTC support
- No Web Speech API

## Models

### ConversationWord
Stores individual words with timestamps for the rolling buffer.

**Methods:**
- `get_recent_text()`: Get recent words as string
- `cleanup_old()`: Remove words older than buffer age

### InstallationSettings
Configuration for the live installation.

**Key Settings:**
- Rendering parameters (font, pixel size, threshold)
- Performance settings (FPS, resolution scale)
- Feature flags (transparency, dithering, multipass)

## API Endpoints

### `/whorf/api/process-frame/` (POST)
Process a video frame with text overlay.

**Input:** `frame` (base64-encoded image)
**Output:** JSON with processed image

### `/whorf/api/add-word/` (POST)
Add words to the conversation buffer.

**Input:** `words` (space-separated string)
**Output:** JSON with word count

### `/whorf/api/get-text/` (GET)
Get current text buffer contents.

**Output:** JSON with text and word count

## Troubleshooting

### Camera Not Working

- **Check browser permissions**: Allow camera access when prompted
- **Try refreshing the page**: Sometimes helps reinitialize WebRTC
- **Make sure no other app is using the camera**: Close Zoom, Skype, etc.
- **Check browser console**: Look for WebRTC error messages (F12 → Console)
- **Try a different browser**: Chrome or Edge recommended

### Speech Recognition Not Working

- **Use Chrome or Microsoft Edge**: Firefox and Safari don't support Web Speech API
- **Check microphone permissions**: Allow mic access when prompted
- **Verify mic indicator turns green**: Should activate when "Enable Speech" is clicked
- **Check browser console for errors**: Speech API errors will appear in console
- **Speak clearly and loud enough**: Enunciate and speak at normal volume
- **Test with system preferences**: Verify microphone works in OS settings
- **Restart speech recognition**: Click "Disable Speech" then "Enable Speech"

### Low FPS / Laggy Performance

- **Lower resolution scale**: Try 0.3-0.5 in settings
- **Increase pixel size**: Try 15-25 for faster processing
- **Reduce target FPS**: Lower to 8-10 if still laggy
- **Close other applications**: Free up CPU and memory
- **Check CPU usage**: Open Activity Monitor (Mac) or Task Manager (Windows)
- **Disable transparency**: Can provide minor speed boost
- **Use a newer computer**: Minimum Intel i5/M1 recommended

### No Text Appearing

- **Enable speech recognition**: Click "Enable Speech" button
- **Speak some words**: Must populate buffer first
- **Check word count**: Should increase as you speak
- **Check transcript display**: Click "Show Transcript" to verify words are being captured
- **Manually add words via Django admin**: Navigate to `/admin/whorf/conversationword/`
- **Check threshold setting**: If too low, might not be rendering any text (increase to 200-230)

### Image Quality Issues

- **Can't see shapes/bodies**:
  - Increase contrast factor to 1.3-1.6 (currently optimized at 1.6)
  - Edge detection is enabled by default and emphasizes body contours
  - Stand closer to camera with good lighting for better edge detection
- **Too pixelated**: Decrease pixel size to 6-10 (currently optimized at 8)
- **Too washed out**: Increase contrast factor above 1.0
- **Text too small**: Increase font size to 10-15 (currently at 10)
- **Background has too much text**: Lower threshold to 180-210 (currently at 200)
- **Edges too emphasized**: Edge detection is built-in; adjust contrast_factor instead
- **Motion not smooth**:
  - Check browser console for "Performance" logs
  - Reduce resolution_scale to 0.6-0.7 if seeing many skipped frames
  - Increase target_fps to 20-25 for smoother motion

### Database/Performance Over Time

- **Database growing too large**: Old words should auto-cleanup, but you can manually run:
  ```python
  python manage.py shell -c "from whorf.models import ConversationWord; ConversationWord.cleanup_old(600)"
  ```

- **Memory leaks**: Restart Django server periodically for long-running installations

### Installation/Deployment Issues

- **Missing dependencies**: Run `pip install opencv-python pillow numpy`
- **Font not loading**: Default font will be used if Arial Bold isn't found
- **CSRF errors on API calls**: Views are already csrf_exempt, shouldn't occur
- **404 errors**: Verify whorf is in INSTALLED_APPS and URLs are included

## Next Steps for Full Installation

This proof-of-concept demonstrates feasibility. For a full gallery installation, you would need:

1. **Hardware Upgrade**: Mac Studio M2 Max or PC with RTX 4070+
2. **Multiple Cameras**: 3-4 IP cameras instead of webcam
3. **Professional Audio**: Shotgun mics, audio interface
4. **Projectors**: Short-throw 4K laser projectors
5. **Optimization**: GPU acceleration, multi-threading
6. **Networking**: PoE switch for cameras, managed network
7. **Reliability**: UPS, monitoring, auto-restart on failure

## Architecture

### Technology Stack

- **Backend**: Django 5.2
- **Video Processing**: OpenCV (cv2)
- **Text Rendering**: Pillow (PIL)
- **Frontend**: Vanilla JavaScript
- **Speech Recognition**: Web Speech API (browser-based)
- **Camera Access**: WebRTC (getUserMedia)
- **Database**: Django ORM (SQLite default)

### Processing Flow

```
Browser (WebRTC) → Capture Frame → JavaScript
                                      ↓
                        Check if processing? → YES: Skip frame
                                      ↓ NO
                                  Base64 Encode
                                      ↓
                              POST to /api/process-frame/ (async)
                                      ↓
                          Django View (process_frame)
                                      ↓
                        Decode Base64 → NumPy Array
                                      ↓
                          Rendering Engine (render_realtime_frame)
                                      ↓
                    1. BGR → RGB → Grayscale
                    2. Optional Downscaling
                    3. Contrast Adjustment
                    4. Edge Detection (NEW!)
                       - Gaussian Blur
                       - Canny Edge Detection
                       - Edge Dilation
                       - Darken Edges
                    5. Pixelation (downsample)
                    6. Character Placement
                    7. Optional Upscaling
                                      ↓
                            PIL Image → Base64
                                      ↓
                          JSON Response → Browser
                                      ↓
                            Display Processed Frame
                                      ↓
                            Mark processing complete
```

### Code Structure

```
whorf/
├── __init__.py
├── admin.py              # Django admin configuration
├── apps.py               # App configuration
├── models.py             # Database models (ConversationWord, InstallationSettings)
├── views.py              # HTTP request handlers
├── urls.py               # URL routing
├── rendering.py          # Video processing and text rendering engine
├── migrations/           # Database migrations
├── templates/whorf/      # HTML templates
│   ├── live.html         # Main interface
│   └── settings.html     # Settings form
└── tests.py              # Unit tests
```

## Credits

Built on the ergot text-based portrait generator, optimized for real-time performance.

**Inspired By:**
- The Sapir-Whorf linguistic relativity hypothesis
- ASCII art and text-based visual art
- Real-time video installations

**Technologies:**
- Django 5.2 (web framework)
- OpenCV (video processing and computer vision)
- Pillow (text rendering and image manipulation)
- Web Speech API (browser-based speech recognition)
- WebRTC (browser camera access)
- NumPy (numerical operations)

**Created By:** Jed Krieger
**Version**: 1.0
**Created**: 2026-01-11
**License**: MIT (or your preferred license)

---

## Development

### Running in Development Mode

```bash
cd /Users/jedkrieger/Projects/five/constellation
python3 manage.py runserver
```

### Running Tests

```bash
python3 manage.py test whorf
```

### Creating Database Migrations

```bash
python3 manage.py makemigrations whorf
python3 manage.py migrate
```

### Accessing Django Admin

```bash
# Create superuser if needed
python3 manage.py createsuperuser

# Navigate to http://localhost:8000/admin/
```

## Future Enhancements

For a full gallery installation, consider:

1. **Multiple Cameras**: Support 3-4 IP cameras instead of single webcam
2. **Professional Audio**: Shotgun mics and audio interface for better speech capture
3. **GPU Acceleration**: Utilize CUDA/Metal for faster processing
4. **Multi-threading**: Parallel frame processing for higher FPS
5. **Camera Calibration**: Automatic brightness/contrast adjustment
6. **Advanced Text Layout**: Word wrapping, font variations, color themes
7. **Recording/Playback**: Save and replay sessions
8. **Multi-language Support**: Speech recognition in multiple languages
9. **Audience Analytics**: Count people, track movement
10. **Interactive Features**: Touch screens, gesture control
