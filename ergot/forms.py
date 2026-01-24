from django import forms
from.models import Text, Image

# ============================================================================
# ERGOT FORMS
# ============================================================================
# This module defines Django forms for the Ergot text portrait generator.
# The forms handle user input validation and provide a clean interface for
# collecting all the parameters needed to generate text-based portraits.
# ============================================================================


class GenerateImageForm(forms.Form):
    """
    Form for generating text-based portraits from images and text.

    This comprehensive form collects all necessary inputs for creating a text portrait:
    - Source image (upload or database selection)
    - Source text (textarea input or database selection)
    - Basic rendering parameters (font, pixel size, alignment, etc.)
    - Advanced tonal enhancement options (dithering, transparency, etc.)

    All fields have validation constraints to ensure valid parameter ranges.
    """

    # ========================================================================
    # IMAGE INPUT FIELDS
    # ========================================================================
    # Users can provide an image in two ways:
    # 1. Upload a new image file (image_upload)
    # 2. Select from previously uploaded images in database (image_select)
    # At least one must be provided (validated in view logic)
    # ========================================================================

    image_upload = forms.ImageField(
        required=False,
        label="Upload Image",
        help_text="Upload a new image file (JPG, PNG, etc.)"
    )

    image_select = forms.ModelChoiceField(
        queryset=Image.objects.all(),
        required=False,
        label="Select Image from Database",
        help_text="Or choose from previously uploaded images"
    )

    # ========================================================================
    # TEXT INPUT FIELDS
    # ========================================================================
    # Users can provide text in two ways:
    # 1. Paste/type text directly into textarea (text_upload)
    # 2. Select from previously saved texts in database (text_select)
    # At least one must be provided (validated in view logic)
    #
    # Note: text_upload is a CharField with Textarea widget, not a FileField
    # ========================================================================

    text_upload = forms.CharField(
        widget=forms.Textarea,
        required=False,
        label="Upload Text",
        help_text="Paste or type your text here"
    )

    text_select = forms.ModelChoiceField(
        queryset=Text.objects.all(),
        required=False,
        label="Select Text from Database",
        help_text="Or choose from previously saved texts"
    )

    # ========================================================================
    # BASIC RENDERING PARAMETERS
    # ========================================================================
    # These core parameters control the fundamental appearance of the portrait
    # ========================================================================

    font_size = forms.IntegerField(
        initial=10,
        min_value=5,
        max_value=50,
        label="Font Size",
        help_text="Size of text characters in pixels (5-50). Larger = bolder appearance"
    )

    pixel_size = forms.IntegerField(
        initial=10,
        min_value=5,
        max_value=50,
        label="Pixel Size",
        help_text="Size of each 'pixel block' (5-50). Larger = more abstract, fewer characters needed"
    )

    threshold = forms.IntegerField(
        initial=240,
        min_value=0,
        max_value=255,
        label="Threshold",
        help_text="Brightness cutoff (0-255). Pixels darker than this get text, brighter ones are blank"
    )

    contrast_factor = forms.FloatField(
        initial=1.0,
        min_value=0.5,
        max_value=2.0,
        label="Contrast Factor",
        help_text="Adjust image contrast (0.5-2.0). 1.0 = original, >1.0 = more contrast, <1.0 = less"
    )

    # ========================================================================
    # SPACING PARAMETERS
    # ========================================================================
    # Three different types of spacing controls for fine-tuning layout:
    # 1. line_spacing: Vertical gaps between rows
    # 2. text_spacing: Horizontal offset applied when drawing each character
    # 3. letter_spacing: Uniform horizontal position adjustment for characters
    # ========================================================================

    line_spacing = forms.IntegerField(
        initial=0,
        min_value=0,
        max_value=10,
        label="Line Spacing",
        help_text="Vertical spacing between text rows (0-10 pixels)"
    )

    text_spacing = forms.IntegerField(
        initial=0,
        min_value=0,
        max_value=10,
        label="Text Spacing",
        help_text="Horizontal offset applied at draw time (0-10 pixels)"
    )

    letter_spacing = forms.IntegerField(
        initial=0,
        min_value=-10,
        max_value=20,
        label="Letter Spacing",
        help_text="Uniform horizontal spacing between characters (-10 to 20). Negative values create overlap"
    )

    # ========================================================================
    # OUTPUT SCALING
    # ========================================================================
    # Controls final image size after all rendering is complete
    # ========================================================================

    scale_multiplier = forms.FloatField(
        initial=1.0,
        min_value=0.5,
        max_value=3.0,
        label="Scale Multiplier",
        help_text="Scale final output (0.5-3.0). Applied after rendering using high-quality resampling"
    )

    # ========================================================================
    # TEXT ALIGNMENT AND GRAYSCALE MAPPING
    # ========================================================================

    text_alignment = forms.ChoiceField(
        choices=[('center', 'Center'), ('left', 'Left'), ('right', 'Right')],
        label="Text Alignment",
        help_text="Horizontal alignment of characters within each pixel block"
    )

    grayscale_map = forms.ChoiceField(
        choices=[('linear', 'Linear'), ('logarithmic', 'Logarithmic')],
        label="Grayscale Mapping",
        help_text="How brightness values map to character opacity. Logarithmic emphasizes darker tones"
    )

    # ========================================================================
    # CUSTOM FONT
    # ========================================================================
    # Optional: Upload a .ttf font file. If not provided, defaults to Arial Bold
    # ========================================================================

    font_style = forms.FileField(
        required=False,
        label="Upload Custom Font",
        help_text="Optional: Upload a .ttf font file. Default is Arial Bold"
    )

    # ========================================================================
    # ADVANCED TONAL ENHANCEMENTS
    # ========================================================================
    # These optional features improve grayscale gradation and tonal quality
    # Each feature has an enable checkbox and associated parameter fields
    # ========================================================================

    # ------------------------------------------------------------------------
    # DITHERING
    # Uses Floyd-Steinberg dithering to smooth tonal transitions
    # Reduces banding by distributing quantization error to neighboring pixels
    # ------------------------------------------------------------------------

    enable_dithering = forms.BooleanField(
        initial=False,
        required=False,
        label="Enable Dithering",
        help_text="Apply Floyd-Steinberg dithering for smoother tonal gradation"
    )

    dithering_levels = forms.IntegerField(
        initial=8,
        min_value=2,
        max_value=16,
        label="Dithering Levels",
        help_text="Number of quantization levels (2-16). Fewer = more pronounced dithering effect"
    )

    # ------------------------------------------------------------------------
    # VARIABLE FONT WEIGHT
    # Uses different font sizes for different brightness levels
    # Larger fonts for dark areas, smaller for light areas
    # ------------------------------------------------------------------------

    enable_variable_weight = forms.BooleanField(
        initial=False,
        required=False,
        label="Enable Variable Font Weight",
        help_text="Use different font sizes based on brightness for enhanced tonal range"
    )

    font_weight_variation = forms.FloatField(
        initial=0.3,
        min_value=0.1,
        max_value=1.0,
        label="Font Weight Variation",
        help_text="Amount of size variation (0.1-1.0). Higher = more dramatic weight differences"
    )

    # ------------------------------------------------------------------------
    # TRANSPARENCY
    # Uses alpha channel for smoother grayscale gradations
    # Allows partial opacity based on brightness
    # ------------------------------------------------------------------------

    enable_transparency = forms.BooleanField(
        initial=False,
        required=False,
        label="Enable Transparency",
        help_text="Use alpha transparency for smoother brightness gradations"
    )

    transparency_strength = forms.FloatField(
        initial=1.0,
        min_value=0.3,
        max_value=1.0,
        label="Transparency Strength",
        help_text="Alpha multiplier (0.3-1.0). Lower = more transparency variation"
    )

    # ------------------------------------------------------------------------
    # MULTI-PASS RENDERING
    # Renders characters multiple times with offsets for added depth
    # Creates a subtle shadow/layering effect
    # ------------------------------------------------------------------------

    enable_multipass = forms.BooleanField(
        initial=False,
        required=False,
        label="Enable Multi-Pass Rendering",
        help_text="Render multiple layers with offsets for enhanced depth"
    )

    multipass_layers = forms.IntegerField(
        initial=2,
        min_value=2,
        max_value=4,
        label="Multi-Pass Layers",
        help_text="Number of rendering passes (2-4). More layers = more depth but slower"
    )

    # ------------------------------------------------------------------------
    # STROKE/OUTLINE
    # Adds an outline to dark characters for emphasis and definition
    # Only applied to characters darker than the threshold
    # ------------------------------------------------------------------------

    enable_stroke = forms.BooleanField(
        initial=False,
        required=False,
        label="Enable Stroke/Outline",
        help_text="Add outline to dark characters for enhanced definition"
    )

    stroke_threshold = forms.IntegerField(
        initial=100,
        min_value=0,
        max_value=255,
        label="Stroke Threshold (for dark areas)",
        help_text="Only characters darker than this get outlines (0-255)"
    )

    stroke_width = forms.IntegerField(
        initial=1,
        min_value=1,
        max_value=3,
        label="Stroke Width",
        help_text="Thickness of outline in pixels (1-3)"
    )

    # ------------------------------------------------------------------------
    # KERNING VARIATION
    # Adjusts character spacing based on brightness
    # Darker characters get pulled closer together
    # Different from letter_spacing which is uniform for all characters
    # ------------------------------------------------------------------------

    enable_kerning = forms.BooleanField(
        initial=False,
        required=False,
        label="Enable Kerning Variation",
        help_text="Vary character spacing based on brightness for dynamic layout"
    )

    kerning_strength = forms.IntegerField(
        initial=3,
        min_value=1,
        max_value=10,
        label="Kerning Strength (pixels)",
        help_text="Maximum spacing adjustment in pixels (1-10). Darker = tighter spacing"
    )

    # ------------------------------------------------------------------------
    # CURVED TEXT
    # Makes horizontal text lines curve when they encounter facial features
    # Lines follow contours of eyes, lips, hairlines while maintaining
    # overall horizontal direction
    # ------------------------------------------------------------------------

    use_curved_text = forms.BooleanField(
        initial=False,
        required=False,
        label="Enable Curved Text",
        help_text="Make text lines curve to follow facial features (eyes, lips, contours)"
    )

    curve_influence_radius = forms.IntegerField(
        initial=30,
        min_value=10,
        max_value=100,
        label="Curve Influence Radius",
        help_text="Distance in pixels to search for contours (10-100). Larger = smoother curves"
    )


class SaveImageForm(forms.Form):
    """
    Simple form for saving a generated portrait to the database.

    Collects just the name for the generated image. All other parameters
    are passed as hidden fields in the template and retrieved from POST data.
    """

    name = forms.CharField(
        max_length=255,
        label="Image Name",
        help_text="Give your generated portrait a descriptive name"
    )