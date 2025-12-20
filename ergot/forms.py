from django import forms
from.models import Text, Image

# Form for generating a text-based portrait
class GenerateImageForm(forms.Form):
    # Image upload or selection
    image_upload = forms.ImageField(required=False, label="Upload Image")
    image_select = forms.ModelChoiceField(queryset=Image.objects.all(), required=False, label="Select Image from Database")
    
    # Text upload or selection
    text_upload = forms.CharField(widget=forms.Textarea, required=False, label="Upload Text")
    text_select = forms.ModelChoiceField(queryset=Text.objects.all(), required=False, label="Select Text from Database")

    # Adjustable parameters
    font_size = forms.IntegerField(initial=10, min_value=5, max_value=50, label="Font Size")
    pixel_size = forms.IntegerField(initial=10, min_value=5, max_value=50, label="Pixel Size")
    threshold = forms.IntegerField(initial=240, min_value=0, max_value=255, label="Threshold")
    contrast_factor = forms.FloatField(initial=1.0, min_value=0.5, max_value=2.0, label="Contrast Factor")
    line_spacing = forms.IntegerField(initial=0, min_value=0, max_value=10, label="Line Spacing")
    text_spacing = forms.IntegerField(initial=0, min_value=0, max_value=10, label="Text Spacing")
    text_alignment = forms.ChoiceField(choices=[('center', 'Center'), ('left', 'Left'), ('right', 'Right')], label="Text Alignment")
    grayscale_map = forms.ChoiceField(choices=[('linear', 'Linear'), ('logarithmic', 'Logarithmic')], label="Grayscale Mapping")
    font_style = forms.FileField(required=False, label="Upload Custom Font")

    # Advanced tonal enhancement parameters
    enable_dithering = forms.BooleanField(initial=False, required=False, label="Enable Dithering")
    dithering_levels = forms.IntegerField(initial=8, min_value=2, max_value=16, label="Dithering Levels")

    enable_variable_weight = forms.BooleanField(initial=False, required=False, label="Enable Variable Font Weight")
    font_weight_variation = forms.FloatField(initial=0.3, min_value=0.1, max_value=1.0, label="Font Weight Variation")

    enable_transparency = forms.BooleanField(initial=False, required=False, label="Enable Transparency")
    transparency_strength = forms.FloatField(initial=1.0, min_value=0.3, max_value=1.0, label="Transparency Strength")

    enable_multipass = forms.BooleanField(initial=False, required=False, label="Enable Multi-Pass Rendering")
    multipass_layers = forms.IntegerField(initial=2, min_value=2, max_value=4, label="Multi-Pass Layers")

    enable_stroke = forms.BooleanField(initial=False, required=False, label="Enable Stroke/Outline")
    stroke_threshold = forms.IntegerField(initial=100, min_value=0, max_value=255, label="Stroke Threshold (for dark areas)")
    stroke_width = forms.IntegerField(initial=1, min_value=1, max_value=3, label="Stroke Width")

    enable_kerning = forms.BooleanField(initial=False, required=False, label="Enable Kerning Variation")
    kerning_strength = forms.IntegerField(initial=3, min_value=1, max_value=10, label="Kerning Strength (pixels)")

# Form for saving the generated image
class SaveImageForm(forms.Form):
    name = forms.CharField(max_length=255, label="Image Name")