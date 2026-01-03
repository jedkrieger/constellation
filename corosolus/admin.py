from django.contrib import admin
from .models import Line, Fragment


@admin.register(Line)
class LineAdmin(admin.ModelAdmin):
    """
    Django admin interface for the Line model.
    Provides comprehensive viewing, editing, searching, and filtering capabilities.
    """

    # Fields to display in the list view
    list_display = (
        'phrase_preview',
        'meter_type',
        'syllable_count',
        'metrical_feet',
        'display_counter',
        'used',
        'created',
    )

    # Fields that can be searched
    search_fields = (
        'phrase',
        'meter_type',
        'meter',
        'rhyme',
    )

    # Fields to filter by in the sidebar
    list_filter = (
        'meter_type',
        'used',
        'created',
        'updated',
    )

    # Read-only fields (auto-managed)
    readonly_fields = (
        'meter',
        'meter_type',
        'metrical_feet',
        'syllable_count',
        'rhyme',
        'unknown_words',
        'created',
        'updated',
        'upload_batch',
    )

    # Organize fields into logical sections
    fieldsets = (
        ('Line Content', {
            'fields': ('phrase',)
        }),
        ('Poetic Analysis', {
            'fields': (
                'meter',
                'meter_type',
                'metrical_feet',
                'syllable_count',
                'rhyme',
                'unknown_words',
            )
        }),
        ('Display Information', {
            'fields': (
                'display_counter',
                'used',
                'related_line',
            )
        }),
        ('Metadata', {
            'fields': (
                'upload_batch',
                'created',
                'updated',
            ),
            'classes': ('collapse',),
        }),
    )

    # Default ordering (most recent first)
    ordering = ('-created',)

    # Number of items per page
    list_per_page = 50

    # Enable date hierarchy navigation
    date_hierarchy = 'created'

    def phrase_preview(self, obj):
        """
        Display a truncated preview of the phrase in the list view.
        """
        if len(obj.phrase) > 80:
            return f"{obj.phrase[:80]}..."
        return obj.phrase
    phrase_preview.short_description = 'Phrase'

    def save_model(self, request, obj, form, change):
        """
        Override save to re-analyze poetic metrics when manually adding/editing lines.
        This ensures all fields are properly populated even for manual entries.
        """
        # Import here to avoid circular imports
        from .views import get_poetic_analysis

        # Only re-analyze if the phrase has changed or it's a new object
        if not change or 'phrase' in form.changed_data:
            analysis = get_poetic_analysis(obj.phrase)
            obj.meter = analysis['meter']
            obj.metrical_feet = analysis['metrical_feet']
            obj.syllable_count = analysis['syllable_count']
            obj.meter_type = analysis['meter_type']
            obj.rhyme = analysis['rhyme']
            obj.unknown_words = analysis['unknown_words']

        super().save_model(request, obj, form, change)


@admin.register(Fragment)
class FragmentAdmin(admin.ModelAdmin):
    """
    Django admin interface for the Fragment model.
    Displays fragments created from lines at 1000 displays.
    """

    # Fields to display in the list view
    list_display = (
        'segment_preview',
        'original_line_preview',
        'new_line_preview',
        'used',
        'created',
    )

    # Fields that can be searched
    search_fields = (
        'segment',
        'original_line__phrase',
        'new_line__phrase',
    )

    # Fields to filter by in the sidebar
    list_filter = (
        'used',
        'created',
        'updated',
    )

    # Read-only fields (auto-managed and foreign keys)
    readonly_fields = (
        'segment',
        'original_line',
        'new_line',
        'created',
        'updated',
    )

    # Organize fields into logical sections
    fieldsets = (
        ('Fragment Content', {
            'fields': ('segment',)
        }),
        ('Line Relationships', {
            'fields': (
                'original_line',
                'new_line',
            )
        }),
        ('Status', {
            'fields': ('used',)
        }),
        ('Metadata', {
            'fields': (
                'created',
                'updated',
            ),
            'classes': ('collapse',),
        }),
    )

    # Default ordering (most recent first)
    ordering = ('-created',)

    # Number of items per page
    list_per_page = 50

    # Enable date hierarchy navigation
    date_hierarchy = 'created'

    def segment_preview(self, obj):
        """
        Display the fragment segment.
        """
        return obj.segment
    segment_preview.short_description = 'Fragment'

    def original_line_preview(self, obj):
        """
        Display a truncated preview of the original line.
        """
        if obj.original_line:
            phrase = obj.original_line.phrase
            if len(phrase) > 60:
                return f"{phrase[:60]}..."
            return phrase
        return "-"
    original_line_preview.short_description = 'Original Line'

    def new_line_preview(self, obj):
        """
        Display a truncated preview of the new line (fragment as line).
        """
        if obj.new_line:
            phrase = obj.new_line.phrase
            if len(phrase) > 60:
                return f"{phrase[:60]}..."
            return phrase
        return "-"
    new_line_preview.short_description = 'New Line (Fragment)'
