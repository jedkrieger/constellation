# Ergot - Text-Based Image Portrait Generator

Ergot is a Django application that transforms regular images into artistic text-based representations (ASCII/text art). The application allows you to convert photographs into portraits composed entirely of custom text, with advanced controls for achieving rich tonal gradation while preserving your chosen text content.

## Table of Contents
- [Overview](#overview)
- [How It Works](#how-it-works)
- [Features](#features)
- [Form Fields Reference](#form-fields-reference)
- [Advanced Tonal Enhancements](#advanced-tonal-enhancements)
- [Text Handling](#text-handling)
- [Installation](#installation)
- [Usage](#usage)

## Overview

Ergot creates text-based portraits by:
1. Converting an image to grayscale
2. Pixelating and analyzing brightness levels
3. Mapping each pixel to a character from your custom text
4. Rendering characters with varying properties (size, opacity, spacing) to represent tonal values
5. Applying optional enhancements for improved gradation

The result is an artistic representation of your image composed entirely of your chosen text.

## How It Works

### Core Processing Pipeline

1. **Image Loading & Preprocessing** ([views.py:46-60](views.py#L46-L60))
   - Loads image and converts to grayscale
   - Applies user-defined contrast adjustment
   - Pixelates image to create character blocks

2. **Tonal Analysis** ([views.py:62-75](views.py#L62-L75))
   - Extracts brightness values for each pixel
   - Applies optional dithering for smoother gradation
   - Creates mask based on threshold (determines which pixels get text)
   - Maps grayscale values using linear or logarithmic scaling

3. **Text Rendering** ([views.py:107-178](views.py#L107-L178))
   - Iterates through masked pixels
   - Maps each pixel to a character from user text
   - Applies character with brightness-based properties
   - Optionally applies advanced enhancements (variable weight, transparency, etc.)

4. **Output Generation** ([views.py:180-212](views.py#L180-L212))
   - Composites final image
   - Logs text usage statistics
   - Saves to temporary location for display

## Features

### Basic Image Generation
- Upload images or select from database
- Provide custom text or select from saved text
- Full control over font size, spacing, and alignment
- Adjustable contrast and threshold
- Linear or logarithmic grayscale mapping

### Advanced Tonal Enhancements
Six specialized techniques to improve grayscale gradation while preserving your text:

1. **Dithering** - Floyd-Steinberg algorithm for smooth tonal transitions
2. **Variable Font Weight** - Different font sizes for different brightness levels
3. **Transparency** - Alpha channel rendering for smoother gradations
4. **Multi-Pass Rendering** - Multiple layers for added depth
5. **Stroke/Outline** - Outlines on dark characters for emphasis
6. **Kerning Variation** - Brightness-based character spacing

### Text Handling Intelligence
- **Auto-Repeat**: Text automatically repeats if too short for the image
- **Auto-Truncate**: Excess text is cut off when image is filled
- **Usage Logging**: Detailed statistics on text usage and repetition

## Form Fields Reference

### Image Selection

#### `image_upload`
- **Type**: File Upload
- **Purpose**: Upload a new image from your computer
- **Accepts**: Common image formats (PNG, JPG, etc.)
- **Note**: Takes precedence over database selection

#### `image_select`
- **Type**: Dropdown
- **Purpose**: Select a previously uploaded image from the database
- **Note**: Only used if no file is uploaded

### Text Input

#### `text_upload`
- **Type**: Text Area
- **Purpose**: Enter or paste custom text to compose the portrait
- **Behavior**:
  - Repeats automatically if too short
  - Truncates if too long
  - Order is preserved (renders left-to-right, top-to-bottom)

#### `text_select`
- **Type**: Dropdown
- **Purpose**: Select previously saved text from the database
- **Note**: Only used if no text is uploaded

### Basic Parameters

#### `font_size`
- **Type**: Integer (5-50)
- **Default**: 10
- **Purpose**: Controls the size of rendered characters
- **Effect**:
  - Larger = more visible characters, blockier appearance
  - Smaller = finer detail, harder to read individual characters

#### `pixel_size`
- **Type**: Integer (5-50)
- **Default**: 10
- **Purpose**: Controls how much the image is pixelated
- **Effect**:
  - Larger = fewer, larger blocks (more abstract)
  - Smaller = more detail, more characters needed

#### `threshold`
- **Type**: Integer (0-255)
- **Default**: 240
- **Purpose**: Determines which pixels receive text based on brightness
- **Effect**:
  - Lower (e.g., 50) = only darkest areas get text (high contrast)
  - Higher (e.g., 240) = most areas get text (wider tonal range)
  - 255 = all pixels get text (maximum coverage)

#### `contrast_factor`
- **Type**: Float (0.5-2.0)
- **Default**: 1.0
- **Purpose**: Adjusts image contrast before processing
- **Effect**:
  - < 1.0 = reduced contrast (more subtle tones)
  - 1.0 = original contrast
  - > 1.0 = increased contrast (more dramatic differences)

#### `line_spacing`
- **Type**: Integer (0-10)
- **Default**: 0
- **Purpose**: Vertical spacing between character rows
- **Effect**: Adds gaps between lines of text

#### `text_spacing`
- **Type**: Integer (0-10)
- **Default**: 0
- **Purpose**: Horizontal spacing between characters (applied at draw time)
- **Effect**: Spreads characters apart horizontally by adding offset when drawing

#### `letter_spacing`
- **Type**: Integer (-10 to 20)
- **Default**: 0
- **Purpose**: Uniform horizontal spacing between all characters (separate from kerning)
- **Effect**:
  - Positive values = characters spread further apart
  - Negative values = characters closer together (can create overlap)
  - Applied to base position, independent of brightness
- **Difference from `text_spacing`**: Letter spacing modifies character position uniformly, while text_spacing is an offset applied during drawing
- **Difference from `kerning`**: Letter spacing is uniform for all characters, while kerning varies based on brightness

#### `scale_multiplier`
- **Type**: Float (0.5-3.0)
- **Default**: 1.0
- **Purpose**: Scales the final output image size proportionally
- **Effect**:
  - < 1.0 = smaller output (e.g., 0.5 = 50% size)
  - 1.0 = original calculated size (no scaling)
  - > 1.0 = larger output (e.g., 2.0 = 200% size, 3.0 = 300% size)
- **How It Works**: Applied after all text rendering is complete, using high-quality LANCZOS resampling
- **Use Case**: When the default output size is too small/large for your needs without changing the text arrangement

#### `text_alignment`
- **Type**: Choice (Left, Center, Right)
- **Default**: Center
- **Purpose**: Aligns text within each pixel block
- **Effect**: Changes horizontal positioning of characters

#### `grayscale_map`
- **Type**: Choice (Linear, Logarithmic)
- **Default**: Linear
- **Purpose**: Controls how brightness values are distributed
- **Effect**:
  - **Linear**: Even distribution of grays
  - **Logarithmic**: Emphasizes darker tones, compresses bright areas

#### `font_style`
- **Type**: File Upload (Optional)
- **Purpose**: Upload custom TrueType font (.ttf)
- **Default**: DejaVu Sans Bold
- **Note**: Falls back to system default if not provided

## Advanced Tonal Enhancements

### Dithering

#### `enable_dithering`
- **Type**: Checkbox
- **Purpose**: Enable Floyd-Steinberg dithering algorithm
- **How It Works**: Distributes quantization errors to neighboring pixels, creating the illusion of more tones
- **Best For**: Smoothing harsh tonal transitions, creating gradient-like effects

#### `dithering_levels`
- **Type**: Integer (2-16)
- **Default**: 8
- **Purpose**: Number of quantization levels
- **Effect**:
  - Lower = more dramatic dithering pattern, higher contrast
  - Higher = subtler dithering, smoother gradations
- **Tip**: Start with 8, decrease for artistic effects

### Variable Font Weight

#### `enable_variable_weight`
- **Type**: Checkbox
- **Purpose**: Use different font sizes for different brightness levels
- **How It Works**:
  - Dark areas (< 85): Largest font (most visual weight)
  - Medium areas (85-170): Medium font
  - Bright areas (> 170): Smallest font (least visual weight)
- **Best For**: Creating natural-looking depth and dimensionality

#### `font_weight_variation`
- **Type**: Float (0.1-1.0)
- **Default**: 0.3
- **Purpose**: Controls size difference between font variants
- **Effect**:
  - 0.1 = subtle size differences
  - 1.0 = maximum size variation
- **Tip**: 0.3-0.5 works well for most images

### Transparency

#### `enable_transparency`
- **Type**: Checkbox
- **Purpose**: Use alpha channel (transparency) for smoother tonal rendering
- **How It Works**: Characters are rendered with variable opacity based on brightness
- **Best For**: Achieving subtle gradations, photo-realistic effects

#### `transparency_strength`
- **Type**: Float (0.3-1.0)
- **Default**: 1.0
- **Purpose**: Controls maximum opacity
- **Effect**:
  - 1.0 = full opacity range (0-100%)
  - 0.5 = reduced opacity (everything more transparent)
  - 0.3 = minimal opacity (very light overall)

### Multi-Pass Rendering

#### `enable_multipass`
- **Type**: Checkbox
- **Purpose**: Render multiple offset layers for depth and richness
- **How It Works**: Draws base character, then additional semi-transparent layers with slight offsets
- **Best For**: Adding shadow-like depth, creating 3D-like effects
- **Note**: Only applies to darker areas (brightness < 200)

#### `multipass_layers`
- **Type**: Integer (2-4)
- **Default**: 2
- **Purpose**: Number of rendering passes per character
- **Effect**:
  - 2 = subtle depth
  - 4 = pronounced shadow effect
- **Performance**: More layers = slower rendering

### Stroke/Outline

#### `enable_stroke`
- **Type**: Checkbox
- **Purpose**: Add outline/border to characters in dark areas
- **How It Works**: Draws character multiple times with slight offsets in darker color
- **Best For**: Emphasizing dark features, creating bold artistic effects

#### `stroke_threshold`
- **Type**: Integer (0-255)
- **Default**: 100
- **Purpose**: Brightness level below which strokes are applied
- **Effect**:
  - 0 = no strokes (disabled effectively)
  - 100 = strokes on moderately dark areas
  - 255 = strokes on all characters

#### `stroke_width`
- **Type**: Integer (1-3)
- **Default**: 1
- **Purpose**: Thickness of the outline
- **Effect**:
  - 1 = thin, subtle outline
  - 2 = medium outline
  - 3 = thick, bold outline

### Kerning Variation

#### `enable_kerning`
- **Type**: Checkbox
- **Purpose**: Adjust character spacing based on brightness
- **How It Works**: Darker areas have tighter spacing, brighter areas are more spread out
- **Best For**: Creating visual density in dark regions, enhancing contrast

#### `kerning_strength`
- **Type**: Integer (1-10 pixels)
- **Default**: 3
- **Purpose**: Maximum spacing adjustment
- **Effect**:
  - 1 = subtle spacing changes
  - 10 = dramatic spacing variation
- **Tip**: 3-5 works well without breaking text flow

## Text Handling

### Automatic Text Repetition & Truncation

The application intelligently handles text length mismatches ([views.py:103-106](views.py#L103-L106)):

#### When Text is Too Short
- Text automatically repeats from the beginning
- Seamlessly cycles indefinitely
- Example: "HELLO" becomes "HELLOHELLOHELLOHELLO..."

#### When Text is Too Long
- Only the needed portion is used
- Excess characters are ignored
- Preserves text order (doesn't shuffle or skip)

### Text Usage Logging

The application logs detailed statistics after each generation ([views.py:187-205](views.py#L187-L205)):

```
Text Usage Statistics:
  - Text provided: 50 characters
  - Characters needed: 150
  - Characters used: 150
  - Text was repeated 3.00 times
  - Text cycled through 3 complete times
```

Or:

```
Text Usage Statistics:
  - Text provided: 500 characters
  - Characters needed: 200
  - Characters used: 200
  - Only 40.0% of text was used
  - 300 characters were not needed and were cut off
```

## Installation

### Prerequisites
- Python 3.8+
- Django 3.2+
- OpenCV (`cv2`)
- NumPy
- Pillow (PIL)

### Setup

1. Install dependencies:
```bash
pip install django opencv-python numpy pillow
```

2. Add to Django `INSTALLED_APPS`:
```python
INSTALLED_APPS = [
    # ...
    'ergot',
]
```

3. Run migrations:
```bash
python manage.py makemigrations ergot
python manage.py migrate
```

4. Collect static files:
```bash
python manage.py collectstatic
```

### Required Directories

The application creates the following directory structure:
```
my_app/
  media/
    generated_images/
      temp_image.png
```

## Usage

### Complete User Workflow

#### Step 1: Initial Generation

1. **Navigate to the form** (`/ergot/generate/` or your configured URL)

2. **Select an image**:
   - Upload a new image, OR
   - Select from previously uploaded images

3. **Provide text**:
   - Enter custom text in the text area, OR
   - Select from saved text entries

4. **Adjust basic parameters**:
   - Set font size (recommend starting with 10)
   - Adjust pixel size for detail level (10-20 works well)
   - Set threshold (240 for full coverage, lower for high contrast)
   - Adjust contrast if needed (1.0 is neutral)

5. **Optional: Enable enhancements**:
   - Check boxes for desired effects
   - Adjust strength/variation parameters
   - Can combine multiple enhancements

6. **Generate**:
   - Click "Generate Portrait"
   - Application processes and displays the result

#### Step 2: Review and Decision

After generation, you'll see the **Result Page** ([display_image.html](templates/ergot/display_image.html)) which shows:

- **Image Preview**: Your generated text portrait with styled border
- **Parameters Summary**: All settings used to create this image
  - Shows basic parameters (font size, threshold, etc.)
  - Lists enabled enhancements with their values
  - Helps you remember what worked well
- **Three Action Options**:

##### Option A: Save Portrait
- Enter a descriptive name for your portrait
- Click "Save Portrait"
- Stored in database with all parameters
- Can be retrieved or reproduced later

##### Option B: Modify Parameters & Regenerate
- Click "Modify Parameters & Regenerate"
- Returns to form with **all previous values pre-filled**
- Keeps same image and text
- Adjust any parameters you want to change
- Regenerate to see the new result
- **Perfect for iterative refinement** - tweak until satisfied

##### Option C: Start Over (New Image)
- Click "Start Over (New Image)"
- Returns to blank form
- Upload different image/text
- Effectively discards current result

#### Step 3: Iterative Refinement (Optional)

The "Modify & Regenerate" workflow enables fine-tuning:

```
Generate → Review → Modify → Generate → Review → Modify → ... → Save
```

**Example Iterative Session:**
1. Generate with font_size=10, dithering enabled
2. Review: Too small, want more detail
3. Modify: Change font_size to 15, add variable weight
4. Regenerate with new settings
5. Review: Better! Add transparency for smoothness
6. Modify: Enable transparency at 0.8 strength
7. Regenerate
8. Review: Perfect!
9. Save portrait

### Tips for Best Results

#### For Photo-Realistic Effects
- Use high threshold (200-240)
- Enable dithering (levels: 8-12)
- Enable transparency (strength: 0.8-1.0)
- Enable variable weight (variation: 0.3-0.4)
- Use smaller pixel size (5-10)

#### For Artistic/High-Contrast Effects
- Use lower threshold (50-150)
- Increase contrast factor (1.5-2.0)
- Enable stroke (width: 2-3)
- Use larger pixel size (15-30)
- Try logarithmic grayscale mapping

#### For Readable Text Portraits
- Use moderate font size (12-20)
- Disable kerning variation
- Use simple fonts (sans-serif)
- Moderate pixel size (10-15)
- Keep enhancements minimal

#### Text Selection
- **Poetry/Lyrics**: Great for portraits of people
- **Quotes**: Work well for meaningful subjects
- **Single words/phrases**: Better for abstract/simple images
- **Technical text**: Interesting for landscapes
- **Repetitive patterns**: Create texture effects

### Performance Considerations

- **Large images**: Increase pixel size to reduce processing time
- **Multiple enhancements**: Each adds processing time
- **Multi-pass rendering**: Most computationally expensive
- **Dithering**: Moderate performance impact
- **Stroke with large width**: Can be slow on detailed images

## Models

### `Text`
Stores reusable text entries for portrait generation.

### `Image`
Stores uploaded images for selection and reuse.

### `GeneratedImage`
Stores generated portraits with all parameters for reproduction.

## Advanced Features

### Parameter Persistence and Pre-filling

The application includes smart parameter persistence for iterative workflows:

**How It Works:**
1. When you click "Modify Parameters & Regenerate" on the result page
2. All 20+ parameters are encoded in the URL query string
3. The view detects `modify=true` parameter ([views.py:299](views.py#L299))
4. Form is pre-filled with all previous values ([views.py:301-323](views.py#L301-L323))
5. You can adjust any value and regenerate

**Benefits:**
- No data loss when iterating
- Easy A/B testing of parameter combinations
- Fast refinement workflow
- All enhancements preserved

**Implementation Details:**
- Uses Django form `initial` data
- Boolean checkboxes correctly restored
- Numeric fields maintain precision
- Dropdown selections preserved

### Result Display Page Features

The [display_image.html](templates/ergot/display_image.html) template provides:

**Visual Elements:**
- Centered, responsive image preview
- Styled container with shadow and border
- Parameter summary in grid layout
- Three prominent action buttons

**Parameter Summary:**
- Shows all basic parameters used
- Conditionally displays enabled enhancements
- Helps document successful configurations
- Useful for reproducing results

**User Actions:**
- Primary: Save portrait to database
- Secondary: Modify and regenerate
- Tertiary: Start fresh with new image

**CSS Styling:**
- Matches main form aesthetic
- Responsive design for mobile
- Hover effects on buttons
- Professional gradient backgrounds

## File Structure

```
ergot/
├── models.py          # Database models
├── forms.py           # Form definitions with all parameters
├── views.py           # Core image processing logic
│                      # Includes parameter pre-filling (lines 298-328)
├── urls.py            # URL routing
├── templates/
│   └── ergot/
│       ├── generate_image.html    # Main form interface
│       └── display_image.html     # Result display with actions
├── static/
│   └── css/
│       └── ergot.css              # Styling for both pages
└── README.md          # This file
```

## Technical Details

### Image Processing
- Uses OpenCV for efficient image operations
- Pillow (PIL) for text rendering and font handling
- NumPy for numerical operations and array manipulation

### Grayscale Conversion
- Standard RGB to grayscale conversion
- Preserves luminance information
- Applied before any processing

### Dithering Algorithm
Floyd-Steinberg error diffusion:
```
       *   7/16
3/16  5/16  1/16
```
Distributes quantization error to neighboring pixels for smoother appearance.

### Font Loading
- Attempts to load custom uploaded font
- Falls back to system fonts if upload fails
- Supports TrueType (.ttf) fonts
- Variable weight creates size variants dynamically

## Contributing

When contributing to this project:
1. Maintain backward compatibility with existing saved images
2. Add logging for new features
3. Update this README with new parameters
4. Test with various image types (photos, illustrations, logos)
5. Consider performance impact of new enhancements

## License

[Specify your license here]

## Credits

Created using:
- Django Web Framework
- OpenCV for image processing
- Pillow for text rendering
- NumPy for numerical operations

---

**Version**: 1.1
**Last Updated**: 2025-12-21

## Changelog

### Version 1.1 (2025-12-21)
- Added iterative workflow with parameter persistence
- Implemented result display page with three action options
- Added "Modify Parameters & Regenerate" feature
- Form now pre-fills with previous values when modifying
- Enhanced UI with parameter summary on result page
- Improved user experience with clear save/modify/discard options

### Version 1.0 (2025-12-20)
- Initial release with core text portrait generation
- Six advanced tonal enhancements
- Comprehensive form with 20+ adjustable parameters
- Text repetition and truncation handling
- Logging for text usage statistics
