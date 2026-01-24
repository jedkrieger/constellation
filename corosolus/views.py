from django.shortcuts import render, redirect
from django.contrib import messages
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.db.models import Count, Avg, Max, Min
from .models import Line
from .forms import UploadLinesForm
from .utils import get_poetic_analysis, clean_rtf_text
import logging
import random
import uuid

# ============================================================================
# COROSOLUS VIEWS
# ============================================================================
# This module contains view handlers for the Corosolus poetic line management
# application. Key features include:
# - File upload with automatic poetic analysis
# - Duplicate detection to prevent redundant database entries
# - Batch tracking for grouping lines from the same upload
# - Pagination for large result sets
# - AJAX-based inline editing of lines
# - Random line display with animated presentation
# ============================================================================

logger = logging.getLogger(__name__)


def upload_lines_view(request):
    """
    Handle file upload of poetic lines with automatic analysis and duplicate detection.

    This view manages the complete workflow for uploading and processing lines of verse:
    1. File upload and validation
    2. RTF code cleaning (for Word/TextEdit documents)
    3. Duplicate detection against existing database entries
    4. Poetic analysis using NLTK and CMU Pronouncing Dictionary
    5. Database storage with batch tracking
    6. User feedback via Django messages
    7. Display of lines from most recent upload with pagination

    Features:
    - **Duplicate Detection**: Checks each line against existing entries before saving
    - **Batch Tracking**: Groups all lines from single upload with UUID
    - **Pagination**: Shows 25 lines per page for large uploads
    - **Error Handling**: Comprehensive logging and user feedback
    - **RTF Cleaning**: Removes formatting codes from rich text documents

    Args:
        request (HttpRequest): Django request object
            - GET: Display upload form and recent lines
            - POST: Process uploaded file

    Returns:
        HttpResponse: Rendered template with form and paginated results

    POST Data:
        file (UploadedFile): Text file containing one line of verse per line

    Context Variables (GET/POST):
        form (UploadLinesForm): File upload form
        page_obj (Page): Paginated lines from most recent upload
        recent_lines (QuerySet): Lines on current page (for backward compatibility)

    Messages:
        Success: "Successfully imported N line(s)."
        Info: "Skipped N duplicate line(s) that already exist in the database."
        Warning: "Failed to import N line(s). Check logs for details."
        Error: "Error reading file: {error_message}"

    Example:
        Upload a file with 10 lines, 3 of which are duplicates:
        - Success message: "Successfully imported 7 line(s)."
        - Info message: "Skipped 3 duplicate line(s) that already exist in the database."
    """
    if request.method == 'POST':
        form = UploadLinesForm(request.POST, request.FILES)
        if form.is_valid():
            uploaded_file = request.FILES['file']

            # ================================================================
            # STEP 1: READ AND PARSE FILE CONTENT
            # ================================================================
            try:
                # Decode the uploaded file content as UTF-8
                # This assumes plain text files; binary files will fail here
                content = uploaded_file.read().decode('utf-8')

                # Split into individual lines and remove empty lines
                # strip() removes leading/trailing whitespace
                # Filter out empty strings after stripping
                lines = [line.strip() for line in content.split('\n') if line.strip()]

                # ============================================================
                # STEP 2: GENERATE BATCH ID FOR THIS UPLOAD
                # ============================================================
                # Generate a unique UUID to group all lines from this upload
                # This allows us to display "all lines from last upload" later
                # All lines saved in this session will share this batch_id
                batch_id = uuid.uuid4()

                # ============================================================
                # STEP 3: INITIALIZE COUNTERS
                # ============================================================
                # Track statistics for user feedback:
                # - success_count: Lines successfully saved to database
                # - error_count: Lines that failed to process
                # - duplicate_count: Lines skipped because they already exist
                success_count = 0
                error_count = 0
                duplicate_count = 0

                # ============================================================
                # STEP 4: PROCESS EACH LINE
                # ============================================================
                for line_text in lines:
                    try:
                        # ------------------------------------------------
                        # 4.1: CLEAN RTF FORMATTING CODES
                        # ------------------------------------------------
                        # Remove Rich Text Format codes (from Word/TextEdit)
                        # Handles font codes (\f0, \fs29), hex chars (\\'a0), etc.
                        cleaned_line = clean_rtf_text(line_text)

                        # Skip empty lines after cleaning
                        # RTF documents may have lines that are only formatting
                        if not cleaned_line:
                            continue

                        # ------------------------------------------------
                        # 4.2: DUPLICATE DETECTION
                        # ------------------------------------------------
                        # Check if this exact line already exists in database
                        # Truncate to max_length (500) for comparison consistency
                        # This prevents database errors and ensures exact matching
                        truncated_phrase = cleaned_line[:500]

                        # Query database for existing line with same phrase
                        # If found, skip this line to avoid duplicates
                        if Line.objects.filter(phrase=truncated_phrase).exists():
                            duplicate_count += 1
                            logger.info(f"Skipped duplicate line: {truncated_phrase[:50]}...")
                            continue  # Skip to next line without saving

                        # ------------------------------------------------
                        # 4.3: POETIC ANALYSIS
                        # ------------------------------------------------
                        # Analyze line for meter, rhyme, syllables, and feet
                        # Uses NLTK and CMU Pronouncing Dictionary
                        # Returns dict with keys: meter, meter_type, rhyme,
                        #                         syllable_count, metrical_feet
                        analysis = get_poetic_analysis(cleaned_line)

                        # ------------------------------------------------
                        # 4.4: CREATE AND SAVE LINE OBJECT
                        # ------------------------------------------------
                        # Create Line model instance with all analyzed data
                        # All char fields are truncated to their max_length
                        # to prevent database errors
                        line_obj = Line(
                            phrase=truncated_phrase,                          # Max 500 chars
                            meter=analysis['meter'][:50],                     # Max 50 chars
                            metrical_feet=analysis['metrical_feet'],          # Integer
                            syllable_count=analysis['syllable_count'],        # Integer
                            meter_type=analysis['meter_type'][:50],           # Max 50 chars
                            rhyme=analysis['rhyme'][:50],                     # Max 50 chars
                            unknown_words=analysis['unknown_words'],          # Comma-separated unknown words
                            upload_batch=batch_id,                            # UUID for grouping
                        )
                        line_obj.save()
                        success_count += 1

                        # Log successful save with key metrics
                        logger.info(f"Saved line: {cleaned_line[:50]}... | "
                                  f"Meter: {analysis['meter_type']} | "
                                  f"Syllables: {analysis['syllable_count']} | "
                                  f"Feet: {analysis['metrical_feet']}")

                    except Exception as e:
                        # Catch any errors during processing of individual line
                        # Log error but continue processing remaining lines
                        error_count += 1
                        logger.error(f"Error processing line '{line_text[:50]}...': {e}")

                # ============================================================
                # STEP 5: DISPLAY USER FEEDBACK MESSAGES
                # ============================================================
                # Show results to user via Django messages framework
                # Different message types for different outcomes

                # Success message (green) - lines successfully imported
                if success_count > 0:
                    messages.success(request,
                                   f"Successfully imported {success_count} line(s).")

                # Info message (blue) - duplicates skipped
                # Only show if duplicates were encountered
                if duplicate_count > 0:
                    messages.info(request,
                                 f"Skipped {duplicate_count} duplicate line(s) that already exist in the database.")

                # Warning message (yellow) - processing errors
                # Directs user to check logs for details
                if error_count > 0:
                    messages.warning(request,
                                   f"Failed to import {error_count} line(s). Check logs for details.")

                # Redirect back to upload page to show results
                return redirect('corosolus:upload_lines')

            except Exception as e:
                # Catch file-level errors (encoding, I/O, etc.)
                # Log error and display to user
                logger.error(f"Error reading file: {e}")
                messages.error(request, f"Error reading file: {e}")

    else:
        # GET request - display blank upload form
        form = UploadLinesForm()

    # ====================================================================
    # STEP 6: QUERY AND DISPLAY LINES FROM MOST RECENT UPLOAD
    # ====================================================================
    # Retrieve all lines from the most recent upload batch
    # This shows users what was just uploaded (or previous upload if GET)

    # Find the most recent upload_batch UUID
    # exclude(upload_batch__isnull=True): Ignore lines without batch ID
    # order_by('-created'): Sort by creation time (newest first)
    # values_list('upload_batch', flat=True): Get just the UUID values
    # .first(): Get the most recent batch UUID
    latest_batch = Line.objects.exclude(upload_batch__isnull=True).order_by('-created').values_list('upload_batch', flat=True).first()

    if latest_batch:
        # Filter all lines belonging to the most recent batch
        # order_by('-created'): Show most recent lines first
        recent_lines = Line.objects.filter(upload_batch=latest_batch).order_by('-created')
    else:
        # Fallback: If no batched lines exist (old data or empty DB)
        # Show last 10 lines overall for backward compatibility
        recent_lines = Line.objects.all().order_by('-created')[:10]

    # ====================================================================
    # STEP 7: PAGINATE RESULTS
    # ====================================================================
    # Implement pagination to handle large uploads gracefully
    # Shows 25 lines per page with navigation controls

    paginator = Paginator(recent_lines, 25)  # 25 lines per page
    page_number = request.GET.get('page', 1)  # Get requested page (default 1)
    page_obj = paginator.get_page(page_number)  # Get Page object

    # ====================================================================
    # STEP 8: RENDER TEMPLATE
    # ====================================================================
    return render(request, 'corosolus/upload_lines.html', {
        'form': form,                         # Upload form
        'page_obj': page_obj,                 # Paginated lines
        'recent_lines': page_obj.object_list  # Lines on current page (backward compatibility)
    })


def display_lines_view(request):
    """
    Render the animated line display page.

    This view serves as the entry point for the animated display feature,
    which shows random lines with fade-in/fade-out animations, random colors,
    sizes, and positions. The actual line fetching and animation logic is
    handled by JavaScript on the client side using the get_random_line API endpoint.

    Features displayed on this page:
    - Animated line display with 1s fade in, 3s visible, 1s fade out
    - Random font size (24px-72px), color, and position for each line
    - Interactive controls (Start/Pause/Next buttons)
    - Keyboard shortcuts (Space for start/pause, Arrow Right/Enter for next)
    - Live statistics panel showing meter type, syllable count, and display count

    Args:
        request (HttpRequest): Django request object (GET request)

    Returns:
        HttpResponse: Rendered display_lines.html template

    Template:
        corosolus/display_lines.html: Contains the animation canvas and controls
    """
    # ====================================================================
    # RENDER DISPLAY TEMPLATE
    # ====================================================================
    # This is a simple view that only renders the template
    # All interactive logic (fetching lines, animations, controls) is
    # handled by JavaScript in the template using the get_random_line API
    return render(request, 'corosolus/display_lines.html')


def edit_line(request, line_id):
    """
    AJAX endpoint for inline editing of existing lines with automatic re-analysis.

    This view enables users to edit lines directly from the upload page without
    reloading. When a line is edited, it is automatically re-analyzed for poetic
    metrics (meter, rhyme, syllable count, etc.) using the same analysis pipeline
    as the upload process.

    Workflow:
    1. User clicks "Edit" button on upload page
    2. JavaScript converts line text to editable input field
    3. User modifies text and clicks "Save" (or presses Enter)
    4. JavaScript sends AJAX POST request to this endpoint
    5. Server validates, updates, re-analyzes, and saves line
    6. Server returns updated line data as JSON
    7. JavaScript updates the display with new metrics (with green flash feedback)

    Args:
        request (HttpRequest): Django request object
        line_id (int): Primary key of the Line object to edit

    POST Data:
        phrase (str): New text for the line

    Returns:
        JsonResponse: Success/error status and updated line data
            Success (200):
                {
                    'success': True,
                    'phrase': str,           # Updated line text
                    'meter': str,            # Stress pattern (e.g., "0101010101")
                    'meter_type': str,       # Meter classification (e.g., "iambic")
                    'syllable_count': int,   # Total syllables
                    'metrical_feet': int,    # Number of feet
                    'rhyme': str             # Phonetic rhyme pattern
                }
            Error (400): {'success': False, 'error': 'Phrase cannot be empty'}
            Error (404): {'success': False, 'error': 'Line not found'}
            Error (405): {'success': False, 'error': 'Invalid request method'}
            Error (500): {'success': False, 'error': 'Exception message'}

    Example:
        POST /corosolus/edit/42/
        Data: phrase="Shall I compare thee to a summer's day?"
        Returns: {'success': True, 'phrase': '...', 'meter_type': 'iambic', ...}
    """
    # ====================================================================
    # VALIDATE REQUEST METHOD
    # ====================================================================
    # Only accept POST requests (AJAX submission from edit form)
    # GET requests and other methods return 405 Method Not Allowed
    if request.method == 'POST':
        try:
            # ============================================================
            # STEP 1: RETRIEVE LINE OBJECT
            # ============================================================
            # Fetch the Line object from database using provided ID
            # Raises Line.DoesNotExist if line_id is invalid
            line = Line.objects.get(id=line_id)

            # ============================================================
            # STEP 2: EXTRACT AND VALIDATE NEW PHRASE
            # ============================================================
            # Get 'phrase' from POST data, default to empty string
            # strip() removes leading/trailing whitespace
            new_phrase = request.POST.get('phrase', '').strip()

            # Validation: Reject empty phrases
            # User must provide actual content for the line
            if not new_phrase:
                return JsonResponse({
                    'success': False,
                    'error': 'Phrase cannot be empty'
                }, status=400)

            # ============================================================
            # STEP 3: UPDATE PHRASE WITH TRUNCATION
            # ============================================================
            # Update the phrase field, truncating to 500 characters (max_length)
            # This prevents database errors and ensures consistency with upload logic
            line.phrase = new_phrase[:500]

            # ============================================================
            # STEP 4: RE-ANALYZE POETIC METRICS
            # ============================================================
            # Run the full poetic analysis on the new phrase
            # This ensures all metrics stay synchronized with the actual text
            # Uses NLTK and CMU Pronouncing Dictionary via get_poetic_analysis()
            analysis = get_poetic_analysis(new_phrase)

            # Update all poetic fields with new analysis results
            # Truncate each field to its max_length to prevent database errors
            line.meter = analysis['meter'][:50]                  # Stress pattern
            line.metrical_feet = analysis['metrical_feet']       # Number of feet
            line.syllable_count = analysis['syllable_count']     # Total syllables
            line.meter_type = analysis['meter_type'][:50]        # Meter classification
            line.rhyme = analysis['rhyme'][:50]                  # Rhyme sound
            line.unknown_words = analysis['unknown_words']       # Unknown words

            # ============================================================
            # STEP 5: SAVE TO DATABASE
            # ============================================================
            # Persist all changes to database
            # This also updates the 'updated' timestamp (auto_now=True)
            line.save()

            # Log successful update with truncated preview
            logger.info(f"Updated line {line_id}: {new_phrase[:50]}...")

            # ============================================================
            # STEP 6: RETURN SUCCESS RESPONSE
            # ============================================================
            # Return all updated fields as JSON for JavaScript to update the UI
            # JavaScript will replace the displayed values with these new metrics
            return JsonResponse({
                'success': True,
                'phrase': line.phrase,
                'meter': line.meter,
                'meter_type': line.meter_type,
                'syllable_count': line.syllable_count,
                'metrical_feet': line.metrical_feet,
                'rhyme': line.rhyme,
                'unknown_words': line.unknown_words
            })

        # ================================================================
        # ERROR HANDLING
        # ================================================================
        except Line.DoesNotExist:
            # Handle case where line_id doesn't match any Line object
            # Returns 404 Not Found status
            return JsonResponse({
                'success': False,
                'error': 'Line not found'
            }, status=404)

        except Exception as e:
            # Catch-all for any unexpected errors during processing
            # Log the full error and return generic error message to user
            logger.error(f"Error editing line {line_id}: {e}")
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)

    # ====================================================================
    # HANDLE INVALID REQUEST METHODS
    # ====================================================================
    # If request method is not POST (e.g., GET, PUT, DELETE)
    # Return 405 Method Not Allowed
    return JsonResponse({
        'success': False,
        'error': 'Invalid request method'
    }, status=405)


def get_random_line(request):
    """
    API endpoint for fetching a random line with randomized visual styling.

    This view powers the animated display feature by providing randomly selected
    lines with calculated styling parameters (font size, color, position). Each
    request increments the line's display counter for usage tracking.

    The endpoint is called repeatedly by JavaScript on the display page to create
    an animated slideshow effect with 5-second cycles (1s fade in, 3s visible, 1s fade out).

    Styling Strategy:
    - **Font Size**: Random between 24px-72px for visual variety
    - **Color**: High-contrast bright colors against dark blue gradient background
    - **Position**: Calculated to avoid UI panels and ensure full text visibility
    - **Display Tracking**: Increments counter each time line is shown

    Args:
        request (HttpRequest): Django request object (GET request)

    Returns:
        JsonResponse: Random line data with styling parameters
            Success (200):
                {
                    'phrase': str,            # Line text
                    'meter_type': str,        # Meter classification (e.g., "iambic")
                    'syllable_count': int,    # Total syllables
                    'font_size': int,         # Random size 24-72px
                    'color': str,             # RGB color string (e.g., "rgb(255, 200, 100)")
                    'position_x': int,        # Horizontal position as % (5-75)
                    'position_y': int,        # Vertical position as % (15-70)
                    'display_count': int      # Number of times this line has been shown
                }
            Error (404): {'error': 'No lines available in database'}

    UI Layout Constraints:
        - Stats panel occupies top-left: 0-20% width, 0-15% height
        - Controls occupy bottom-right: 80-100% width, 85-100% height
        - Safe area for text: X=5-75%, Y=15-70%

    Example:
        GET /corosolus/api/random-line/
        Returns: {
            'phrase': 'Shall I compare thee to a summer\'s day?',
            'meter_type': 'iambic',
            'syllable_count': 10,
            'font_size': 48,
            'color': 'rgb(220, 240, 180)',
            'position_x': 35,
            'position_y': 45,
            'display_count': 12
        }
    """
    # ====================================================================
    # STEP 1: RETRIEVE ALL LINES FROM DATABASE
    # ====================================================================
    # Query all Line objects for random selection
    # Note: For large datasets, consider using .order_by('?')[:1] for efficiency
    # Current approach works well for moderate-sized databases
    lines = Line.objects.all()

    # ====================================================================
    # STEP 2: VALIDATE DATABASE HAS LINES
    # ====================================================================
    # Check if any lines exist in the database
    # If database is empty, return 404 error
    if not lines.exists():
        return JsonResponse({
            'error': 'No lines available in database'
        }, status=404)

    # ====================================================================
    # STEP 3: SELECT RANDOM LINE AND INCREMENT COUNTER
    # ====================================================================
    # Select a random line from the queryset
    # random.choice() works with Django querysets
    random_line = random.choice(lines)

    # Increment the display counter to track usage
    # This allows analytics on which lines are shown most frequently
    random_line.display_counter += 1
    random_line.save()

    # ====================================================================
    # STEP 3.5: CHECK FOR FRAGMENTATION AT 1000 DISPLAYS
    # ====================================================================
    # When a line reaches 1000 displays, create a fragment from it
    if random_line.display_counter == 1000:
        from .utils import extract_fragment
        from .models import Fragment

        try:
            # Extract fragment based on syllable count and meter criteria
            fragment_text = extract_fragment(
                random_line.phrase,
                random_line.syllable_count
            )

            if fragment_text:
                # Analyze the fragment
                fragment_analysis = get_poetic_analysis(fragment_text)

                # Create new Line object for the fragment
                new_line = Line.objects.create(
                    phrase=fragment_text[:500],  # Truncate to max length
                    meter=fragment_analysis['meter'][:50],
                    metrical_feet=fragment_analysis['metrical_feet'],
                    syllable_count=fragment_analysis['syllable_count'],
                    meter_type=fragment_analysis['meter_type'][:50],
                    rhyme=fragment_analysis['rhyme'][:50],
                    unknown_words=fragment_analysis['unknown_words'],
                    # Set related_line to point to the original line
                    related_line=random_line
                )

                # Create Fragment object linking original and new lines
                Fragment.objects.create(
                    segment=fragment_text[:100],  # Truncate to max length
                    original_line=random_line,
                    new_line=new_line
                )

                logger.info(f"Created fragment from line {random_line.id} at 1000 displays: '{fragment_text}'")

        except Exception as e:
            # Log error but don't interrupt the display flow
            logger.error(f"Error creating fragment for line {random_line.id}: {e}")

    # ====================================================================
    # STEP 4: GENERATE RANDOM FONT SIZE
    # ====================================================================
    # Generate random font size between 24px (readable minimum) and 72px (dramatic maximum)
    # Smaller lines get varied sizing for visual interest
    # Longer lines may wrap if positioned near screen edges
    font_size = random.randint(24, 72)

    # ====================================================================
    # STEP 5: GENERATE HIGH-CONTRAST COLOR
    # ====================================================================
    # Background: Dark blue gradient from #1a1a2e to #0f3460
    # Strategy: Generate bright, saturated colors for maximum contrast and readability
    #
    # Color options use lambda functions to generate new random values on each call
    # Each option targets a different hue family while maintaining high luminance
    color_options = [
        # Bright yellow/white tints: High R, high G, moderate-high B
        # Creates warm, bright colors like cream, yellow, and pale gold
        lambda: f"rgb({random.randint(200, 255)}, {random.randint(200, 255)}, {random.randint(100, 255)})",

        # Bright cyan/green tints: Moderate-high R, high G, high B
        # Creates cool colors like cyan, mint, and aqua
        lambda: f"rgb({random.randint(100, 255)}, {random.randint(200, 255)}, {random.randint(200, 255)})",

        # Bright magenta/pink tints: High R, moderate-high G, high B
        # Creates vibrant colors like pink, magenta, and lavender
        lambda: f"rgb({random.randint(200, 255)}, {random.randint(100, 255)}, {random.randint(200, 255)})",

        # Bright orange/coral: Max R, high G, moderate B
        # Creates warm colors like orange, coral, and peach
        lambda: f"rgb(255, {random.randint(150, 255)}, {random.randint(100, 180)})",

        # Bright lime/green: High R, max G, moderate B
        # Creates vibrant greens like lime, chartreuse, and yellow-green
        lambda: f"rgb({random.randint(150, 255)}, 255, {random.randint(100, 180)})",

        # Bright sky blue: Moderate R, high G, max B
        # Creates cool blues like sky blue, cyan, and azure
        lambda: f"rgb({random.randint(100, 180)}, {random.randint(200, 255)}, 255)",
    ]

    # Select random color option and execute the lambda to generate RGB values
    color = random.choice(color_options)()

    # ====================================================================
    # STEP 6: CALCULATE SAFE POSITIONING
    # ====================================================================
    # Goal: Position text randomly while avoiding UI elements and ensuring full visibility
    #
    # UI Layout Constraints:
    # - Stats panel: top-left corner (0-20% width, 0-15% height when expanded)
    # - Controls: bottom-right corner (80-100% width, 85-100% height)
    # - Safe display area: X = 5-75%, Y = 15-70%
    #
    # Additional considerations:
    # - Text width varies with font size and character count
    # - Longer lines need more horizontal space
    # - Must prevent text from being cut off at screen edges

    # ----------------------------------------------------------------
    # 6.1: ESTIMATE TEXT WIDTH
    # ----------------------------------------------------------------
    # Approximate character width: Each character ≈ 0.6 × font_size in pixels
    # This is an average for proportional fonts; actual width varies by character
    estimated_text_width_px = len(random_line.phrase) * (font_size * 0.6)

    # Assume standard HD viewport width (1920px)
    # CSS may constrain further, but this gives reasonable baseline
    viewport_width_px = 1920

    # Convert estimated text width from pixels to percentage of viewport
    text_width_percent = (estimated_text_width_px / viewport_width_px) * 100

    # ----------------------------------------------------------------
    # 6.2: CALCULATE HORIZONTAL POSITION
    # ----------------------------------------------------------------
    # Adjust maximum X position based on text width to prevent overflow
    # Formula: max_x = min(75%, 90% - text_width%)
    # - 75% is the safe zone limit (to avoid controls at 80-100%)
    # - 90% - text_width% ensures text doesn't extend past 90% mark
    # - Use minimum of both to apply stricter constraint
    max_position_x = min(75, 90 - text_width_percent)

    # Generate random X position between 5% (avoid edge) and calculated max
    # max(5, int(max_position_x)) ensures we always have at least 5% minimum
    position_x = random.randint(5, max(5, int(max_position_x)))

    # ----------------------------------------------------------------
    # 6.3: CALCULATE VERTICAL POSITION
    # ----------------------------------------------------------------
    # Y position constraints:
    # - Minimum 15%: Avoids stats panel at top (0-15% when expanded)
    # - Maximum 70%: Avoids controls at bottom (85-100%) with buffer for text height
    # Random vertical placement within this safe zone
    position_y = random.randint(15, 70)

    # ====================================================================
    # STEP 7: RETURN JSON RESPONSE
    # ====================================================================
    # Return all data needed for JavaScript to display and animate the line
    # JavaScript will apply these values to DOM elements for visual rendering
    return JsonResponse({
        'phrase': random_line.phrase,                    # Line text to display
        'meter_type': random_line.meter_type,            # For stats panel
        'syllable_count': random_line.syllable_count,    # For stats panel
        'font_size': font_size,                          # CSS font-size value
        'color': color,                                  # CSS color value
        'position_x': position_x,                        # CSS left position (%)
        'position_y': position_y,                        # CSS top position (%)
        'display_count': random_line.display_counter     # For stats panel
    })


def statistics_view(request):
    """
    Display comprehensive statistics about all lines in the database.

    This view provides analytical insights into the poetic line collection,
    showing distributions and summaries across multiple dimensions:
    - Total line count
    - Meter type distribution
    - Syllable count distribution and statistics
    - Metrical feet distribution and statistics
    - Rhyme pattern frequency
    - Display counter statistics (most/least displayed lines)

    The statistics help users understand:
    - What types of meter are most common in their collection
    - The range and average syllable counts
    - Which rhyme patterns appear most frequently
    - Which lines have been displayed most often in the animated view

    Args:
        request (HttpRequest): Django request object (GET request)

    Returns:
        HttpResponse: Rendered statistics template with analysis data

    Context Variables:
        total_lines (int): Total number of lines in database
        meter_type_stats (QuerySet): Meter types with counts, ordered by frequency
        syllable_stats (dict): Min, max, average syllable counts
        syllable_distribution (QuerySet): Syllable counts with frequencies
        feet_stats (dict): Min, max, average metrical feet
        feet_distribution (QuerySet): Feet counts with frequencies
        rhyme_stats (QuerySet): Top 20 rhyme patterns with counts
        display_stats (dict): Most/least displayed lines with counts
        avg_display_count (float): Average times each line has been displayed

    Example Statistics:
        Meter Types:
        - iambic: 450 lines (45%)
        - trochaic: 200 lines (20%)
        - unknown: 350 lines (35%)

        Syllable Counts:
        - Range: 2-14 syllables
        - Average: 8.5 syllables
        - Most common: 10 syllables (250 lines)

        Rhyme Patterns:
        - EY1: 120 occurrences
        - AY1: 95 occurrences
        - etc.
    """
    # ====================================================================
    # STEP 1: CALCULATE TOTAL LINE COUNT
    # ====================================================================
    # Get total number of lines in database
    # This is the baseline for calculating percentages
    total_lines = Line.objects.count()

    # ====================================================================
    # STEP 2: METER TYPE DISTRIBUTION
    # ====================================================================
    # Group lines by meter_type and count occurrences
    # annotate(count=Count('id')): Add count field to each group
    # order_by('-count'): Sort by frequency (most common first)
    #
    # Example output:
    # [
    #   {'meter_type': 'iambic', 'count': 450},
    #   {'meter_type': 'trochaic', 'count': 200},
    #   {'meter_type': 'unknown', 'count': 350}
    # ]
    meter_type_stats = Line.objects.values('meter_type').annotate(
        count=Count('id')
    ).order_by('-count')

    # ====================================================================
    # STEP 3: SYLLABLE COUNT STATISTICS
    # ====================================================================
    # Calculate min, max, and average syllable counts across all lines
    # aggregate() returns a dictionary with the computed values
    #
    # Example output:
    # {
    #   'min_syllables': 2,
    #   'max_syllables': 14,
    #   'avg_syllables': 8.5
    # }
    syllable_stats = Line.objects.aggregate(
        min_syllables=Min('syllable_count'),
        max_syllables=Max('syllable_count'),
        avg_syllables=Avg('syllable_count')
    )

    # Get distribution of syllable counts
    # Shows how many lines have 2 syllables, 3 syllables, etc.
    # order_by('syllable_count'): Sort numerically (2, 3, 4, 5, ...)
    #
    # Example output:
    # [
    #   {'syllable_count': 2, 'count': 15},
    #   {'syllable_count': 3, 'count': 28},
    #   {'syllable_count': 10, 'count': 250},
    #   ...
    # ]
    syllable_distribution = Line.objects.values('syllable_count').annotate(
        count=Count('id')
    ).order_by('syllable_count')

    # ====================================================================
    # STEP 4: METRICAL FEET STATISTICS
    # ====================================================================
    # Calculate min, max, and average metrical feet across all lines
    #
    # Example output:
    # {
    #   'min_feet': 1,
    #   'max_feet': 7,
    #   'avg_feet': 4.2
    # }
    feet_stats = Line.objects.aggregate(
        min_feet=Min('metrical_feet'),
        max_feet=Max('metrical_feet'),
        avg_feet=Avg('metrical_feet')
    )

    # Get distribution of metrical feet
    # Shows how many lines have 1 foot, 2 feet, etc.
    #
    # Example output:
    # [
    #   {'metrical_feet': 1, 'count': 45},
    #   {'metrical_feet': 5, 'count': 320},  # Pentameter
    #   ...
    # ]
    feet_distribution = Line.objects.values('metrical_feet').annotate(
        count=Count('id')
    ).order_by('metrical_feet')

    # ====================================================================
    # STEP 5: RHYME PATTERN FREQUENCY
    # ====================================================================
    # Group lines by rhyme pattern and count occurrences
    # Limit to top 20 most common rhyme patterns for readability
    # order_by('-count'): Sort by frequency (most common first)
    #
    # Example output:
    # [
    #   {'rhyme': 'EY1', 'count': 120},
    #   {'rhyme': 'AY1', 'count': 95},
    #   {'rhyme': 'OW1', 'count': 87},
    #   ...
    # ]
    rhyme_stats = Line.objects.values('rhyme').annotate(
        count=Count('id')
    ).order_by('-count')[:20]  # Top 20 only

    # ====================================================================
    # STEP 6: DISPLAY COUNTER STATISTICS
    # ====================================================================
    # Find lines that have been displayed most/least often
    # This helps identify popular lines in the animated display

    # Get the 10 most displayed lines
    # order_by('-display_counter'): Sort by display count (highest first)
    #
    # Example output: QuerySet of Line objects with high display_counter
    most_displayed = Line.objects.order_by('-display_counter')[:10]

    # Get the 10 least displayed lines (excluding never-displayed)
    # filter(display_counter__gt=0): Only lines displayed at least once
    # order_by('display_counter'): Sort by display count (lowest first)
    #
    # Example output: QuerySet of Line objects with low display_counter
    least_displayed = Line.objects.filter(display_counter__gt=0).order_by('display_counter')[:10]

    # Calculate average display count across all lines
    # This gives a baseline for comparison
    #
    # Example output: {'avg_display_count': 5.3}
    avg_display_count = Line.objects.aggregate(
        avg_display_count=Avg('display_counter')
    )['avg_display_count']

    # Package display statistics into a dictionary
    display_stats = {
        'most_displayed': most_displayed,
        'least_displayed': least_displayed,
        'avg_display_count': avg_display_count
    }

    # ====================================================================
    # STEP 7: RENDER TEMPLATE WITH ALL STATISTICS
    # ====================================================================
    # Pass all calculated statistics to the template for display
    return render(request, 'corosolus/statistics.html', {
        'total_lines': total_lines,
        'meter_type_stats': meter_type_stats,
        'syllable_stats': syllable_stats,
        'syllable_distribution': syllable_distribution,
        'feet_stats': feet_stats,
        'feet_distribution': feet_distribution,
        'rhyme_stats': rhyme_stats,
        'display_stats': display_stats,
    })
