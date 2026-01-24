from django import forms

class UploadLinesForm(forms.Form):
    """Form for uploading a text file containing lines of verse"""
    file = forms.FileField(
        label="Upload Lines File",
        help_text="Upload a .txt file with one line of verse per line"
    )
