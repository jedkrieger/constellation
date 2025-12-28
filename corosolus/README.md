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
4. Each line is processed through the `get_poetic_analysis()` function from [utils.py](utils.py)
5. Analysis results are saved to the Line model
6. Success/error messages are displayed to the user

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
| `phrase` | CharField(100) | The actual line of verse | From file |
| `meter` | CharField(50) | Stress pattern string (e.g., "0101010101") | Yes |
| `metrical_feet` | IntegerField | Number of metrical feet | Yes |
| `syllable_count` | IntegerField | Total syllables | Yes |
| `meter_type` | CharField(50) | Meter classification | Yes |
| `rhyme` | CharField(50) | Phonetic rhyme pattern | Yes |
| `used` | BooleanField | Whether line has been used | Default: False |
| `created` | DateTimeField | Creation timestamp | Auto |
| `updated` | DateTimeField | Last update timestamp | Auto |
| `display_counter` | IntegerField | Number of times displayed | Default: 0 |
| `related_line` | ForeignKey | Link to related line | Optional |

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
- **Recently Uploaded Lines Table**: Shows last 10 lines with:
  - Full line text
  - Meter type badge
  - Syllable count, metrical feet, and rhyme pattern

## Technical Details

### Dependencies

- **Django**: Web framework
- **NLTK**: Natural Language Toolkit for tokenization
- **CMU Pronouncing Dictionary**: Phonetic transcriptions for English words

The app automatically downloads required NLTK data on first use:
- `cmudict`: CMU Pronouncing Dictionary
- `punkt`: Tokenization models

### Error Handling

The upload view handles:
- **File encoding errors**: Assumes UTF-8, logs errors if decode fails
- **Unknown words**: Lines with words not in CMU Dict are logged but still saved
- **Empty files**: Processed without error, displays appropriate message
- **Blank lines**: Automatically skipped during processing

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
