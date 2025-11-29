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

# Form for saving the generated image
class SaveImageForm(forms.Form):
    name = forms.CharField(max_length=255, label="Image Name")