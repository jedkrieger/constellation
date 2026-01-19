# Ergot - Text-Based Image Portrait Generator

Ergot is a Django application that transforms images into artistic text-based portraits. Upload an image, provide custom text, and watch as your photo becomes a portrait composed entirely of your words.

## Table of Contents
- [Overview](#overview)
- [Features](#features)
- [Installation](#installation)
- [User Workflows](#user-workflows)
  - [Dynamic Generator Workflow](#dynamic-generator-workflow)
  - [Results Page Workflow](#results-page-workflow)
- [Interface Guide](#interface-guide)
  - [Dynamic Generator](#dynamic-generator)
  - [Results Page](#results-page)
  - [Preview System](#preview-system)
- [Parameters Reference](#parameters-reference)
  - [Basic Parameters](#basic-parameters)
  - [Advanced Features](#advanced-features)
- [Technical Architecture](#technical-architecture)
- [Tips for Best Results](#tips-for-best-results)

---

## Overview

Ergot creates text-based portraits by:
1. Converting an image to grayscale
2. Analyzing brightness levels in pixel blocks
3. Mapping each block to a character from your text
4. Rendering characters with brightness-based properties
5. Applying optional enhancements for richer tonal gradation

The result is an artistic representation composed entirely of your chosen text, with support for advanced features like multipass rendering, dithering, variable font weights, and more.

---

## Features

### Core Capabilities
- **Dynamic Real-Time Preview**: See changes instantly with accurate preview system
- **Advanced Feature Support**: Dithering, multipass, transparency, stroke, kerning, variable weights
- **Results Page Workflow**: Generate → Preview → Save → Download or Modify
- **Parameter Persistence**: All settings saved in session for easy modification
- **Smart Text Handling**: Automatic text repetition and truncation

### Image Management
- Upload new images or select from database
- Manage uploaded images with preview
- Delete unwanted images

### Text Management
- Provide custom text or select from saved library
- Save frequently-used text for reuse
- Manage and delete saved text entries

### Generation Modes
- **Fast Preview** (1-4s): Real-time updates with basic parameters
- **Full Quality Preview** (3-15s): Preview with advanced features enabled
- **High Quality Generation** (10-60s): Final output saved to disk

---

## Installation

### Prerequisites
```bash
# Required packages
pip install django opencv-python numpy pillow
```

### Django Setup
```python
# settings.py
INSTALLED_APPS = [
    # ...
    'ergot',
]

# Configure media files
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')
```

### Database Migration
```bash
python manage.py makemigrations ergot
python manage.py migrate
python manage.py collectstatic
```

### URLs Configuration
```python
# project/urls.py
from django.urls import path, include

urlpatterns = [
    # ...
    path('ergot/', include('ergot.urls')),
]
```

---

## User Workflows

### Dynamic Generator Workflow

The main interface at `/ergot/dynamic/` provides real-time preview and parameter control.

#### 1. Select Image and Text
- **Upload** a new image or **select** from database
- **Enter** custom text or **select** from saved texts
- Text automatically repeats if too short, truncates if too long

#### 2. Adjust Parameters
- **Basic**: Font size, pixel size, threshold, contrast
- **Spacing**: Line, text, and letter spacing
- **Alignment**: Left, center, or right within pixel blocks
- **Advanced**: Enable features like dithering, multipass, transparency

#### 3. Preview in Real-Time
- **Fast Mode** (default): Instant updates as you adjust sliders
- **Full Quality Mode**: Toggle "Full Quality Preview" to see advanced features
- Preview shows exactly what the final output will look like

#### 4. Generate High Quality
- Enter a **required** image name
- Click "Generate High Quality"
- Controls lock during generation (10-60 seconds)
- Redirects to results page automatically

### Results Page Workflow

After HQ generation, you're taken to `/ergot/results/` with full control panel.

#### Preview State (Initial)
- **View** the generated image at full size
- **Warning**: "This is a preview. Click 'Save Image' to keep it permanently."
- **Actions Available**:
  - 💾 **Save Image**: Permanently save with custom name
  - 🔍 **View Full Size**: Open in new tab
  - ✏️ **Modify Settings**: Return to dynamic page with all parameters
  - 🎨 **New Image**: Start fresh
  - Navigation to Images, Texts, Upload pages

#### Saved State (After Clicking Save)
- **Title** changes to "Saved as: {filename}"
- **Warning** disappears
- **Download** button appears
- All navigation options remain available

#### Modify Settings Feature
1. Click "✏️ Modify Settings"
2. Returns to `/ergot/dynamic/?load_params=true`
3. **ALL parameters automatically restored**:
   - Image pre-selected
   - Text restored
   - All sliders set to previous values
   - Name field pre-filled
   - Advanced features re-enabled if used
4. Make adjustments
5. Generate again

This enables **iterative refinement**: Generate → Review → Modify → Generate → Save

---

## Interface Guide

### Dynamic Generator

**Location**: `/ergot/dynamic/`

#### Layout
- **Left Panel**: Control panel with all parameters
- **Right Panel**: Real-time preview display
- **Top Navigation**: Links to Images, Texts, Upload

#### Control Locking
Controls lock during generation to prevent conflicts:

| Mode | Controls Lock? | Duration | Message |
|------|---------------|----------|---------|
| Fast Preview | ❌ No | 1-4s | "Generating fast preview..." |
| Full Quality Preview | ✅ Yes | 3-15s | "Generating full quality preview... Controls are locked." |
| HQ Generation | ✅ Yes | 10-60s | "Generating high quality image... This may take 10-60 seconds." |

#### Preview Modes

**Fast Preview Mode** (default):
- ✅ Full resolution rendering
- ✅ Accurate character placement
- ✅ Matches final output for basic parameters
- ❌ Advanced features disabled
- ⚡ Updates in 1-4 seconds

**Full Quality Preview Mode** (toggle on):
- ✅ ALL advanced features work
- ✅ Dithering, multipass, transparency visible
- ✅ Exactly matches HQ generation output
- 🔒 Controls lock during generation
- ⏱️ Takes 3-15 seconds depending on features

### Results Page

**Location**: `/ergot/results/`

#### Control Panel Features
- **Image Actions**: Save, Download (after save), View Full Size
- **Workflow Actions**: Modify Settings (with parameter restore)
- **Navigation**: New Image, Images, Texts, Upload
- **Statistics**: Generation time, parameters used, advanced features

#### Two States

**Preview State** (`is_saved=False`):
```
┌─────────────────────────────────────┐
│ ✨ Image Generated Successfully!   │
│ Preview: Sunset Portrait            │
├─────────────────────────────────────┤
│ [Image Display]                     │
│                                     │
│ ⚠️ This is a preview. Click "Save  │
│    Image" to keep it permanently.  │
│                                     │
│ [💾 Save Image]                    │
│ [🔍 View Full Size]                │
│ [✏️ Modify Settings]               │
├─────────────────────────────────────┤
│ Generation time: 15.23s             │
│ Font size: 12px                     │
│ Advanced: Multipass (3 layers)      │
└─────────────────────────────────────┘
```

**Saved State** (`is_saved=True`):
```
┌─────────────────────────────────────┐
│ ✨ Image Generated Successfully!   │
│ Saved as: Sunset_Portrait_abc123   │
├─────────────────────────────────────┤
│ [Image Display]                     │
│                                     │
│ [⬇️ Download Image]                │
│ [🔍 View Full Size]                │
│ [✏️ Modify Settings]               │
└─────────────────────────────────────┘
```

### Preview System

#### How Previews Work

The preview system uses the **same rendering engine** as HQ generation, ensuring perfect accuracy:

```
┌─────────────────────────────────────────┐
│  render_text_based_image()              │
│  (Core rendering engine)                │
│                                         │
│  ┌─────────────┐     ┌──────────────┐  │
│  │   Preview   │     │ HQ Generation│  │
│  │             │     │              │  │
│  │ Returns PIL │     │ Returns PIL  │  │
│  │ → Base64    │     │ → Save file  │  │
│  └─────────────┘     └──────────────┘  │
└─────────────────────────────────────────┘
```

#### Preview Accuracy

**Before** (old system):
- Fast preview: 50% resolution, simplified rendering ❌
- Full quality preview: Crashed with advanced features ❌

**After** (current system):
- Fast preview: 100% resolution, full rendering, no advanced features ✅
- Full quality preview: 100% resolution, full rendering, all advanced features ✅
- **Both match final output exactly** ✅

---

## Parameters Reference

### Basic Parameters

#### Font Size
- **Range**: 5-50 pixels
- **Default**: 10
- **Effect**: Controls character size
  - Larger = more visible text, blockier
  - Smaller = finer detail, harder to read

#### Pixel Size
- **Range**: 5-50
- **Default**: 10
- **Effect**: Pixelation level
  - Larger = fewer blocks, more abstract
  - Smaller = more detail, more characters

#### Threshold
- **Range**: 0-255
- **Default**: 240
- **Effect**: Determines which pixels get text
  - Low (50): Only darkest areas get text
  - High (240): Most areas get text
  - 255: All pixels get text

#### Contrast Factor
- **Range**: 0.5-2.0
- **Default**: 1.0
- **Effect**: Adjusts image contrast
  - < 1.0: Reduced contrast
  - 1.0: Original
  - > 1.0: Increased contrast

#### Line Spacing
- **Range**: 0-10 pixels
- **Default**: 0
- **Effect**: Vertical gap between character rows

#### Text Spacing
- **Range**: 0-10 pixels
- **Default**: 0
- **Effect**: Horizontal offset when drawing

#### Letter Spacing
- **Range**: -10 to 20 pixels
- **Default**: 0
- **Effect**: Uniform horizontal spacing
  - Positive: Characters spread apart
  - Negative: Characters closer (can overlap)

#### Scale Multiplier
- **Range**: 0.5-3.0
- **Default**: 1.0
- **Effect**: Final output size
  - 0.5 = 50% size
  - 2.0 = 200% size
- Applied after rendering with LANCZOS resampling

#### Text Alignment
- **Options**: Left, Center, Right
- **Default**: Center
- **Effect**: Character position within pixel blocks

#### Grayscale Map
- **Options**: Linear, Logarithmic
- **Default**: Linear
- **Effect**:
  - Linear: Even distribution
  - Logarithmic: Emphasizes darker tones

### Advanced Features

#### Dithering
**Enable Dithering** (checkbox)
- Applies Floyd-Steinberg dithering algorithm
- Smooths harsh tonal transitions
- Creates gradient-like effects

**Dithering Levels** (2-16, default: 8)
- Lower = more dramatic pattern
- Higher = subtler, smoother

#### Variable Font Weight
**Enable Variable Weight** (checkbox)
- Uses different font sizes for different brightness
- Dark areas (< 85): Largest font
- Medium (85-170): Medium font
- Bright (> 170): Smallest font

**Font Weight Variation** (0.1-1.0, default: 0.3)
- Controls size difference between variants
- 0.1 = subtle, 1.0 = maximum variation

#### Transparency
**Enable Transparency** (checkbox)
- Uses alpha channel for smooth gradations
- Characters rendered with variable opacity

**Transparency Strength** (0.3-1.0, default: 1.0)
- Controls maximum opacity
- 1.0 = full range, 0.3 = very light

#### Multipass Rendering
**Enable Multipass** (checkbox)
- Renders multiple offset layers
- Creates depth and shadow effects
- Only applies to darker areas (< 200 brightness)

**Multipass Layers** (2-4, default: 2)
- 2 = subtle depth
- 4 = pronounced shadow
- More layers = slower rendering

#### Stroke/Outline
**Enable Stroke** (checkbox)
- Adds outline to dark characters
- Creates bold artistic effects

**Stroke Threshold** (0-255, default: 100)
- Brightness below which strokes apply
- 0 = no strokes
- 255 = strokes on all characters

**Stroke Width** (1-3, default: 1)
- Outline thickness
- 1 = thin, 3 = thick

#### Kerning Variation
**Enable Kerning** (checkbox)
- Adjusts spacing based on brightness
- Darker = tighter spacing
- Brighter = more spread out

**Kerning Strength** (1-10 pixels, default: 3)
- Maximum spacing adjustment
- 1 = subtle, 10 = dramatic

---

## Technical Architecture

### Core Functions

#### `render_text_based_image()`
**Location**: `views.py:98-473`

The core rendering engine that:
- Processes image (grayscale, pixelate, dither)
- Analyzes brightness values
- Renders characters with all features
- Returns PIL Image object

Used by both preview and HQ generation.

#### `generate_text_based_image()`
**Location**: `views.py:476-536`

Wrapper function that:
- Calls `render_text_based_image()`
- Saves image to disk
- Returns URL string

Maintains backward compatibility.

### API Endpoints

#### `/ergot/api/preview/` - Preview Generation
**Method**: POST (JSON)

Generates real-time preview:
- Fast mode: Basic parameters only
- Full quality mode: All advanced features
- Returns base64-encoded image

#### `/ergot/api/generate-and-view/` - HQ Generation
**Method**: POST (JSON)

Generates HQ image and redirects:
- Validates required name
- Generates with all parameters
- Saves to session (temporary filename)
- Returns redirect URL to results page

#### `/ergot/api/save-generated/` - Save Image
**Method**: POST (JSON)

Saves temporary image permanently:
- Renames temp file to custom name
- Updates session (`is_saved=True`)
- Returns success with new filename

### Session Storage

Parameters stored in `request.session['last_generation']`:

```python
{
    # Source
    'image_path': '/path/to/source.jpg',
    'text': 'User text content',
    'custom_name': 'My Portrait',

    # Basic parameters (11)
    'font_size': 10,
    'pixel_size': 10,
    'threshold': 240,
    'contrast_factor': 1.0,
    'line_spacing': 0,
    'text_spacing': 0,
    'letter_spacing': 0,
    'scale_multiplier': 1.0,
    'text_alignment': 'center',
    'grayscale_map': 'linear',

    # Advanced parameters (12)
    'enable_dithering': False,
    'dithering_levels': 8,
    'enable_variable_weight': False,
    'font_weight_variation': 0.3,
    'enable_transparency': False,
    'transparency_strength': 1.0,
    'enable_multipass': False,
    'multipass_layers': 2,
    'enable_stroke': False,
    'stroke_threshold': 100,
    'stroke_width': 1,
    'enable_kerning': False,
    'kerning_strength': 3,

    # Results (before save)
    'generation_time': '15.23s',
    'temp_filename': 'portrait_1234567890.png',
    'temp_image_url': '/media/generated_images/portrait_1234567890.png',
    'is_saved': False,

    # Results (after save)
    'saved_filename': 'My_Portrait_abc123.png',
    'saved_image_url': '/media/generated_images/My_Portrait_abc123.png'
}
```

### Text Processing

#### Auto-Repeat (when text too short)
```python
# Example: "HELLO" for 150 characters needed
char = text[text_index % len(text)]
# Results in: "HELLOHELLOHELLO..."
```

#### Auto-Truncate (when text too long)
```python
# Example: 500 characters provided, 200 needed
# Only first 200 used, rest ignored
```

#### Usage Logging
```
Text Usage Statistics:
  - Text provided: 50 characters
  - Characters needed: 150
  - Characters used: 150
  - Text was repeated 3.00 times
```

### Dithering Algorithm

Floyd-Steinberg error diffusion:
```
       *   7/16
3/16  5/16  1/16
```

Distributes quantization error to neighboring pixels for smoother tonal transitions.

---

## Tips for Best Results

### Photo-Realistic Effects
```
✓ High threshold (200-240)
✓ Enable dithering (levels: 8-12)
✓ Enable transparency (strength: 0.8-1.0)
✓ Enable variable weight (variation: 0.3-0.4)
✓ Smaller pixel size (5-10)
```

### Artistic/High-Contrast Effects
```
✓ Lower threshold (50-150)
✓ Increase contrast (1.5-2.0)
✓ Enable stroke (width: 2-3)
✓ Larger pixel size (15-30)
✓ Logarithmic grayscale mapping
```

### Readable Text Portraits
```
✓ Moderate font size (12-20)
✓ Disable kerning variation
✓ Use simple fonts (sans-serif)
✓ Moderate pixel size (10-15)
✓ Keep enhancements minimal
```

### Text Selection
- **Poetry/Lyrics**: Portraits of people
- **Quotes**: Meaningful subjects
- **Single words**: Abstract/simple images
- **Technical text**: Landscapes
- **Repetitive patterns**: Texture effects

### Performance Optimization
- **Large images**: Increase pixel size
- **Multiple features**: Disable unused enhancements
- **Multipass**: Most expensive (use 2 layers)
- **Stroke**: Slower with large width
- **Fast iteration**: Use fast preview mode

---

## File Structure

```
ergot/
├── models.py              # Database models (Image, Text, GeneratedImage)
├── forms.py               # Form definitions
├── views.py               # Core logic and rendering engine
│   ├── render_text_based_image()      # Core rendering (returns PIL Image)
│   ├── generate_text_based_image()    # Save and return URL
│   ├── generate_preview_api()         # Preview endpoint
│   ├── generate_and_view()            # HQ generation → redirect
│   ├── save_generated_image()         # Save temp image permanently
│   ├── results_view()                 # Results page
│   └── dynamic_generate_view()        # Main dynamic interface
├── urls.py                # URL routing
├── templates/
│   └── ergot/
│       ├── dynamic_generate.html      # Main interface
│       └── results.html               # Results page
├── static/
│   └── css/
│       └── ergot.css                  # Styling
└── README.md              # This file
```

---

## URL Endpoints

```
/ergot/                              # Legacy static form
/ergot/dynamic/                      # Main dynamic interface
/ergot/dynamic/?load_params=true     # Load from session
/ergot/results/                      # Results page
/ergot/api/preview/                  # Preview generation (POST JSON)
/ergot/api/generate-and-view/        # HQ gen + redirect (POST JSON)
/ergot/api/save-generated/           # Save image (POST JSON)
/ergot/upload/image/                 # Upload image
/ergot/upload/text/                  # Upload text
/ergot/manage/images/                # Manage images
/ergot/manage/texts/                 # Manage texts
```

---

## Models

### `Image`
Stores uploaded images for reuse.

**Fields**:
- `name`: CharField (max 200)
- `image`: ImageField (upload_to='uploaded_images/')
- `uploaded_at`: DateTimeField (auto_now_add)

### `Text`
Stores text entries for reuse.

**Fields**:
- `name`: CharField (max 200)
- `content`: TextField
- `created_at`: DateTimeField (auto_now_add)

### `GeneratedImage`
Stores generated portraits with parameters.

**Fields**:
- `name`: CharField
- `image`: ImageField
- `source_image`: ForeignKey(Image, nullable)
- `source_text`: ForeignKey(Text, nullable)
- `parameters`: JSONField (all generation params)
- `created_at`: DateTimeField

---

## Changelog

### Version 2.0 (2026-01-03)
- **Results Page Workflow**: Generate → Preview → Save workflow
- **Improved Preview System**: Accurate full-resolution previews
- **Advanced Features Working**: All features visible in preview
- **Control Locking**: Prevents conflicts during generation
- **Session-Based State**: All parameters preserved
- **Parameter Restoration**: One-click modify with all settings
- **Refactored Architecture**: Shared rendering engine

### Version 1.1 (2025-12-21)
- Iterative workflow with parameter persistence
- Result display page with action options
- "Modify Parameters & Regenerate" feature
- Form pre-filling with previous values

### Version 1.0 (2025-12-20)
- Initial release with text portrait generation
- Six advanced tonal enhancements
- Comprehensive form with 20+ parameters
- Text repetition and truncation

---

## License

[Specify your license here]

## Credits

- **Django** Web Framework
- **OpenCV** for image processing
- **Pillow** for text rendering
- **NumPy** for numerical operations

---

**Version**: 2.0
**Last Updated**: 2026-01-03
