from django.contrib import admin
from .models import Text, Image, GeneratedImage


@admin.register(Text)
class TextAdmin(admin.ModelAdmin):
    list_display = ('name',)
    search_fields = ('name', 'content')


@admin.register(Image)
class ImageAdmin(admin.ModelAdmin):
    list_display = ('name', 'image')
    search_fields = ('name',)


@admin.register(GeneratedImage)
class GeneratedImageAdmin(admin.ModelAdmin):
    list_display = ('name', 'original_image', 'text', 'font_size', 'pixel_size')
    search_fields = ('name',)
    list_filter = ('font_size', 'pixel_size')
