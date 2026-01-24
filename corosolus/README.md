# Corosolus - Poetic Line Analysis & Management

## Overview

Corosolus is a Django application for uploading, analyzing, and managing lines of verse. It automatically analyzes poetic meter, rhyme patterns, syllable counts, and metrical feet using the CMU Pronouncing Dictionary and NLTK.

## Features

### Automatic Poetic Analysis

Each line uploaded is automatically analyzed for:
- **Meter**: Stress pattern (e.g., "0101010101" for iambic pentameter)
- **Meter Type**: Specific poetic meter classification (iambic, trochaic, anapestic, dactylic, or unknown)
- **Rhyme**: Phonetic representation of the rhyme sound
- **Syllable Count**: Total number of syllables in the line
- **Metrical Feet**: Number of metrical feet (pairs of syllables)

### Supported Meter Types

The application can identify the following poetic meters:

1. **Iambic**: Unstressed-stressed pattern (01 repeating)
   - Example: "Shall I compare thee to a summer's day?"

2. **Trochaic**: Stressed-unstressed pattern (10 repeating)
   - Example: "Tell me not in mournful numbers"

3. **Anapestic**: Two unstressed, one stressed (001 repeating)
   - Example: "'Twas the night before Christmas"

4. **Dactylic**: One stressed, two unstressed (100 repeating)
   - Example: "This is the forest primeval"

5. **Unknown**: Mixed or irregular patterns

## How It Works

### Upload Process

1. User uploads a plain text (.txt) file with one line of verse per line
2. The file is read and split into individual lines
3. Empty/blank lines are automatically skipped
4. **Duplicate Detection**: Each line is checked against existing lines in the database
   - If an exact match is found, the line is skipped
   - A counter tracks how many duplicates were encountered
5. Each unique line is processed through the `get_poetic_analysis()` function from [utils.py](utils.py)
6. Analysis results are saved to the Line model with a unique batch ID
7. Success/error/duplicate messages are displayed to the user

### Analysis Pipeline

The `get_poetic_analysis()` function in [utils.py](utils.py:50):
1. Tokenizes the line into words using NLTK
2. Looks up phonetic transcriptions in the CMU Pronouncing Dictionary
3. Extracts stress patterns (0=unstressed, 1=stressed) from phonemes
4. Calculates syllable count from stress patterns
5. Determines metrical feet (syllable_count ÷ 2)
6. Identifies the specific meter type using pattern matching
7. Extracts rhyme sound from the last stressed vowel onward

## File Structure

```
corosolus/
├── models.py           # Line model with all verse metadata
├── views.py            # Upload view with file processing
├── forms.py            # File upload form
├── utils.py            # Poetic analysis functions (NLTK/CMU Dict)
├── urls.py             # URL routing
├── tests.py            # Comprehensive test suite
├── templates/
│   └── corosolus/
│       └── upload_lines.html  # Upload interface with results table
└── README.md          # This file
```

## Line Model Fields

The `Line` model in [models.py](models.py) stores:

| Field | Type | Description | Auto-filled |
|-------|------|-------------|-------------|
| `phrase` | CharField(500) | The actual line of verse | From file |
| `meter` | CharField(50) | Stress pattern string (e.g., "0101010101") | Yes |
| `metrical_feet` | IntegerField | Number of metrical feet | Yes |
| `syllable_count` | IntegerField | Total syllables | Yes |
| `meter_type` | CharField(50) | Meter classification | Yes |
| `rhyme` | CharField(50) | Phonetic rhyme pattern | Yes |
| `unknown_words` | TextField | Comma-separated list of words not found in CMU Dict | Yes |
| `used` | BooleanField | Whether line has been used | Default: False |
| `created` | DateTimeField | Creation timestamp | Auto |
| `updated` | DateTimeField | Last update timestamp | Auto |
| `display_counter` | IntegerField | Number of times displayed | Default: 0 |
| `related_line` | ForeignKey | Link to related line | Optional |
| `upload_batch` | UUIDField | Groups lines from same upload | Auto |

**All fields are automatically populated** during upload using the poetic analysis utilities.

## Usage

### 1. Access the Upload Page

Navigate to the corosolus app URL (configured in your main `urls.py`):
```
http://localhost:8000/corosolus/
```

### 2. Prepare Your Text File

Create a plain text file with one line of verse per line:

```
Shall I compare thee to a summer's day?
Thou art more lovely and more temperate.
Rough winds do shake the darling buds of May.
And summer's lease hath all too short a date.
```

**Note**: The app automatically cleans RTF (Rich Text Format) codes if you copy from Word or TextEdit. Codes like `\f0\fs29` will be automatically removed during upload.

### 3. Upload the File

1. Click "Choose File" and select your .txt file
2. Click "Upload and Analyze Lines"
3. The app will process each line and display results

### 4. View Results

The page displays:
- **Success/Error Messages**: Number of lines imported
- **Lines from Last Upload**: Shows ALL lines from your most recent upload with:
  - Full line text
  - Meter type badge
  - Syllable count, metrical feet, and rhyme pattern
  - Edit and Save buttons for inline editing
- **Pagination**: If your upload contains more than 25 lines, pagination controls appear at the bottom

### 5. Edit Lines

You can edit any line directly from the upload page:

1. **Click Edit**: The line text becomes an editable input field
2. **Make Changes**: Modify the text as needed
3. **Save or Cancel**:
   - Click **Save** to update the line (re-analyzes poetic metrics automatically)
   - Click **Cancel** to discard changes
   - Press **Enter** to save
   - Press **Escape** to cancel

**Features:**
- Edit multiple lines independently
- Automatic re-analysis of meter, rhyme, syllables, and feet on save
- Visual feedback (green flash) confirms successful save
- Changes persist to database immediately

## Technical Details

### Dependencies

- **Django**: Web framework
- **NLTK**: Natural Language Toolkit for tokenization
- **CMU Pronouncing Dictionary**: Phonetic transcriptions for English words

The app automatically downloads required NLTK data on first use:
- `cmudict`: CMU Pronouncing Dictionary
- `punkt`: Tokenization models

### CMU Pronouncing Dictionary Limitations

The CMU Pronouncing Dictionary contains approximately 125,000 common English words. However, it **does not include all English words**, particularly:

- **Rare or archaic words**: Uncommon historical or poetic terms
- **Compound words**: Words formed by combining two words (e.g., "breedward", "foxbound")
- **Neologisms**: Newly coined words or modern slang
- **Proper nouns**: Most names of people and places
- **Technical jargon**: Specialized terminology from specific fields

**Impact on Analysis:**

When a line contains words not found in the dictionary:
- Those words are **completely skipped** during analysis
- The `syllable_count` only reflects recognized words
- The `meter` pattern is calculated only from known words
- The analysis may be **incomplete or inaccurate**

**Tracking Unknown Words:**

To help identify these limitations, Corosolus tracks unknown words:
- The `unknown_words` field stores a comma-separated list of words not found in the CMU dictionary
- This field is visible in the Django admin interface when viewing or editing lines
- It helps users understand why certain lines have unexpected syllable counts or meter patterns

**Example:**

For the line `"aging breedward foxbound dulcet"`:
- **Recognized words**: "aging" (2 syllables), "dulcet" (2 syllables)
- **Unknown words**: "breedward", "foxbound"
- **Result**: `syllable_count` = 4 (instead of expected ~8)
- **`unknown_words` field**: "breedward, foxbound"

If you need accurate analysis for lines with uncommon words, consider:
1. Using more common synonyms
2. Manually adjusting the analysis fields in the Django admin
3. Breaking compound words into their component parts

### Duplicate Detection

The upload system prevents duplicate lines from being saved:
- **Automatic checking**: Each line is compared against all existing lines in the database
- **Exact match detection**: Lines are truncated to 500 characters (max_length) for comparison
- **User feedback**: An info message displays the count of duplicates skipped
- **Logging**: Duplicate lines are logged for review

**Benefits:**
- Prevents database bloat from repeated uploads
- Maintains data integrity
- Provides clear feedback to users about what was skipped

### Error Handling

The upload view handles:
- **File encoding errors**: Assumes UTF-8, logs errors if decode fails
- **Unknown words**: Lines with words not in CMU Dict are logged but still saved
- **Empty files**: Processed without error, displays appropriate message
- **Blank lines**: Automatically skipped during processing
- **Duplicate lines**: Automatically detected and skipped, count displayed to user

### Logging

The application logs:
- Successfully saved lines with their analysis
- Processing errors for individual lines
- File reading errors

Check your Django logs for detailed information.

## Testing

Run the comprehensive test suite:

```bash
python manage.py test corosolus
```

### Test Coverage

- **LineModelTest**: Tests Line model creation and defaults
- **UploadLinesViewTest**: Tests file upload, blank line handling, display
- **TestPoeticAnalysis**: Tests meter/rhyme identification, edge cases, unknown words

## Example Analysis

**Input Line**: "Shall I compare thee to a summer's day?"

**Analysis Output**:
```python
{
    'meter': '0101010101',
    'meter_type': 'iambic',
    'rhyme': 'EY1',
    'syllable_count': 10,
    'metrical_feet': 5
}
```

This is identified as **iambic pentameter** (5 iambic feet, 10 syllables).

## Future Enhancements

Potential features for future development:
- Rhyme scheme detection across multiple lines
- Line grouping by meter type
- Export analyzed lines to various formats
- Visualization of stress patterns
- Support for additional languages/pronunciation dictionaries

## Features

### Line Upload and Analysis
- Upload text files containing lines of verse
- Automatic poetic analysis for each line
- View recently uploaded lines with analysis details

### Animated Line Display
- **Random Selection**: Lines are randomly selected from the database
- **Fade Animations**: 1-second fade in, 3-second display, 1-second fade out
- **Random Styling**: Each line appears with:
  - Random font size (24px - 72px)
  - Random color (full RGB spectrum)
  - Random position on screen (ensuring full visibility)
- **Display Counter**: Tracks how many times each line has been shown
- **Interactive Controls**:
  - Start/Pause button
  - Next button to skip to next line
  - Keyboard shortcuts (Space to start/pause, Arrow Right/Enter for next)
- **Live Statistics**: Shows meter type, syllable count, and display count

## Usage

### Viewing the Line Display

After uploading lines, click the "View Line Display" button to access the animated display page.

**Controls:**
- **Start**: Begin the automatic line rotation
- **Pause**: Stop the automatic rotation
- **Next**: Skip to the next random line
- **Space bar**: Toggle start/pause
- **Arrow Right or Enter**: Show next line

The display runs continuously with:
- 1 second fade in
- 3 seconds visible
- 1 second fade out
- Total cycle: 5 seconds per line

## Version History

### v1.5 (2025-12-29)
- **Unknown Words Tracking**: Added tracking of words not found in CMU Pronouncing Dictionary
  - New `unknown_words` field stores comma-separated list of unrecognized words
  - Helps identify why syllable counts or meter patterns may be incomplete
  - Visible in Django admin interface for all lines
  - Automatically populated during upload and edit operations
- **Documentation**: Added comprehensive section explaining CMU dictionary limitations
  - Lists types of words commonly missing from dictionary
  - Explains impact on analysis accuracy
  - Provides example of incomplete analysis
  - Suggests workarounds for uncommon words

### v1.4 (2025-12-29)
- **Duplicate Detection**: Added automatic detection and skipping of duplicate lines during upload
  - Checks each line against existing database entries
  - Displays count of duplicates skipped
  - Logs duplicate lines for review
- **Increased Line Length**: Expanded `phrase` field from 100 to 300 characters
  - Allows for longer lines of verse
  - Database migration created and applied
  - All truncation logic updated throughout codebase

### v1.3 (2025-12-28)
- **Upload Batch Tracking**: Added UUID-based batch tracking for grouping lines from the same upload
- **Show All Lines from Last Upload**: Changed from showing last 10 lines overall to showing ALL lines from the most recent upload
- **Pagination**: Added pagination support (25 lines per page) for large uploads
- **Inline Line Editing**:
  - Edit button converts line text to editable input field
  - Save button updates line and re-analyzes poetic metrics
  - Cancel button discards changes
  - Keyboard shortcuts: Enter to save, Escape to cancel
  - Visual feedback with green flash on successful save
  - AJAX-based editing without page reload
- **Database Migration**: Added `upload_batch` UUID field to Line model

### v1.2 (2025-12-21)
- Added comprehensive RTF (Rich Text Format) code cleaning
- Automatically removes all formatting codes from Word/TextEdit documents
- Handles font codes (`\f0`, `\fs29`, `\fsmilli14667`)
- Removes hex-encoded characters (`\'a0` for non-breaking space)
- Strips font tables, color tables, and RTF headers
- Removes group delimiters (`{}`) and special commands
- Cleans outline, stroke, and paragraph formatting codes

### v1.1 (2025-12-21)
- Added animated line display feature
- Random font size, color, and position for each line
- Fade in/out animations (1 second each)
- Interactive controls with keyboard shortcuts
- Display counter tracking
- Live statistics display
- API endpoint for fetching random lines

### v1.0 (2025-12-21)
- Initial release
- File upload functionality
- Automatic poetic analysis using NLTK and CMU Dict
- Support for iambic, trochaic, anapestic, and dactylic meters
- Display of recent uploads
- Comprehensive test suite
