import nltk
from nltk.corpus import cmudict
import ssl

# Handle SSL certificate issues
try:
    _create_unverified_https_context = ssl._create_unverified_context
except AttributeError:
    pass
else:
    ssl._create_default_https_context = _create_unverified_https_context

# Download NLTK data if not already present
try:
    nltk.download('cmudict', quiet=True)
    nltk.download('punkt', quiet=True)
    nltk.download('punkt_tab', quiet=True)  # Required for NLTK 3.9+
except:
    pass

# Load CMU Pronouncing Dictionary
try:
    pronouncing_dict = cmudict.dict()
except LookupError:
    # If cmudict is not available, initialize empty dict
    # This prevents import errors; functions will handle missing data gracefully
    pronouncing_dict = {}

def clean_rtf_text(text):
    """
    Remove RTF (Rich Text Format) control codes from text.

    RTF codes appear as backslash commands like \f0, \fs29, \fsmilli14667
    This commonly happens when text is copied from Word or TextEdit.

    Args:
    - text (str): Text potentially containing RTF codes

    Returns:
    - str: Cleaned text with RTF codes removed
    """
    import re

    # Remove RTF header ({\rtf1...)
    text = re.sub(r'\{\\rtf[^}]*\}', '', text)

    # Remove RTF group delimiters and their contents for special commands
    # e.g., {\*\expandedcolortbl;;}, {\colortbl...}, {\fonttbl...}
    text = re.sub(r'\{\\\*[^}]*\}', '', text)
    text = re.sub(r'\{\\fonttbl[^}]*\}', '', text)
    text = re.sub(r'\{\\colortbl[^}]*\}', '', text)
    text = re.sub(r'\{\\stylesheet[^}]*\}', '', text)

    # Remove other RTF groups (but keep the text inside)
    text = re.sub(r'\{[^}]*\\[^}]*\}', '', text)

    # Remove RTF hex-encoded characters (e.g., \'a0 for non-breaking space)
    text = re.sub(r"\\\'[0-9a-fA-F]{2}", ' ', text)

    # Remove RTF control words with parameters (e.g., \f0, \fs29, \fsmilli14667)
    # Pattern: backslash + letters + optional digits
    text = re.sub(r'\\[a-z]+\d*', '', text, flags=re.IGNORECASE)

    # Remove RTF control symbols (e.g., \{, \}, \\, \~, \-)
    text = re.sub(r'\\[{}\\~\-_*]', '', text)

    # Remove any remaining backslash-number combinations
    text = re.sub(r'\\\d+', '', text)

    # Remove any remaining curly braces
    text = re.sub(r'[{}]', '', text)

    # Remove any remaining isolated backslashes
    text = re.sub(r'\\', '', text)

    # Replace multiple spaces with single space
    text = re.sub(r'\s+', ' ', text)

    # Remove common RTF artifacts
    text = re.sub(r'\s*;\s*', '', text)  # Remove semicolons left from color tables

    # Strip leading/trailing whitespace
    text = text.strip()

    return text

def import_verse_file(file_path):
    """
    Import lines of verse from a text file and return them as a list.
    
    Args:
    - file_path (str): Path to the text file containing lines of verse.
    
    Returns:
    - lines (list): A list of strings, each representing a line of verse.
    """
    with open(file_path, 'r') as file:
        lines = [line.strip() for line in file if line.strip()]
    return lines

def identify_meter(meter):
    """
    Identify the specific poetic meter based on the stress pattern.
    
    Args:
    - meter (str): A string of 0s and 1s representing the stress pattern.
    
    Returns:
    - meter_type (str): The name of the identified meter (e.g., "iambic") or "unknown".
    """
    if len(meter) < 2:
        return "unknown"  # Too short to identify a pattern
    
    # Check for specific meters
    if all(meter[i] == '0' and meter[i + 1] == '1' for i in range(0, len(meter) - 1, 2)):
        return "iambic"
    elif all(meter[i] == '1' and meter[i + 1] == '0' for i in range(0, len(meter) - 1, 2)):
        return "trochaic"
    elif all(meter[i:i + 3] == '001' for i in range(0, len(meter) - 2, 3)):
        return "anapestic"
    elif all(meter[i:i + 3] == '100' for i in range(0, len(meter) - 2, 3)):
        return "dactylic"
    else:
        return "unknown"

def get_poetic_analysis(line):
    """
    Analyze the poetic meter, rhyme, syllable count, and metrical feet of a line of text.

    Args:
    - line (str): A single line of text.

    Returns:
    - analysis (dict): A dictionary containing:
        - meter (str): A string representing the meter (e.g., "010101" for iambic).
        - meter_type (str): The specific meter type (e.g., "iambic") or "unknown".
        - rhyme (str): A string representing the rhyme sound of the last word.
        - syllable_count (int): Total number of syllables in the line.
        - metrical_feet (int): Number of metrical feet (pairs of syllables) in the line.
        - unknown_words (str): Comma-separated list of words not found in CMU dictionary.
    """
    import re

    # Tokenize the line into words
    words = nltk.word_tokenize(line.lower())

    # Get the last word for rhyme analysis, stripping non-alphabetic characters from the end
    # Find the last word that contains alphabetic characters
    last_word = None
    for word in reversed(words):
        # Strip non-alphabetic characters from the end of the word
        cleaned_word = re.sub(r'[^a-z]+$', '', word)
        if cleaned_word:  # If there are alphabetic characters remaining
            last_word = cleaned_word
            break

    # If no valid word found, use the last token as fallback
    if last_word is None and words:
        last_word = words[-1]

    # Initialize outputs
    meter = ""
    rhyme = ""
    syllable_count = 0
    metrical_feet = 0
    meter_type = "unknown"
    unknown_words = []

    try:
        # Track which words are found and which are not
        for word in words:
            # Clean the word (remove non-alphabetic characters)
            cleaned_word = re.sub(r'[^a-z]+$', '', word)
            if cleaned_word and cleaned_word not in pronouncing_dict:
                unknown_words.append(cleaned_word)

        # Get the phonetic transcription of each word
        phonetic_transcriptions = [pronouncing_dict[word][0] for word in words if word in pronouncing_dict]

        # Analyze meter and syllable count
        for transcription in phonetic_transcriptions:
            # Extract stress patterns (0 = unstressed, 1 = stressed)
            stresses = [char for phoneme in transcription for char in phoneme if char.isdigit()]
            meter += "".join(stresses)
            syllable_count += len(stresses)

        # Calculate metrical feet (pairs of syllables)
        metrical_feet = syllable_count // 2  # Each foot has 2 syllables

        # Identify the specific meter type
        meter_type = identify_meter(meter)

        # Analyze rhyme: Get the last word's phonetic transcription
        if last_word and last_word in pronouncing_dict:
            last_word_phonemes = pronouncing_dict[last_word][0]

            # Find the last stressed vowel and subsequent sounds
            stressed_vowel_index = max([i for i, phoneme in enumerate(last_word_phonemes) if phoneme[-1].isdigit()])
            rhyme = "".join(last_word_phonemes[stressed_vowel_index:])

    except Exception as e:
        print(f"Error processing line: {e}")

    # Return all analysis data
    return {
        "meter": meter,
        "meter_type": meter_type,
        "rhyme": rhyme,
        "syllable_count": syllable_count,
        "metrical_feet": metrical_feet,
        "unknown_words": ", ".join(unknown_words)
    }

def extract_fragment(phrase, original_syllable_count):
    """
    Extract a fragment from a phrase based on syllable count and meter type criteria.

    The fragment should be:
    - Less than half the syllable count of the original line
    - Bounded by spaces (word or phrase)
    - Preferably matching a known meter type (iambic, trochaic, anapestic, dactylic)

    Args:
    - phrase (str): The original phrase to extract from
    - original_syllable_count (int): Syllable count of the original phrase

    Returns:
    - fragment (str): The extracted fragment, or None if extraction fails
    """
    import random

    # Calculate target syllable count range
    max_syllables = original_syllable_count // 2
    if max_syllables < 1:
        max_syllables = 1

    target_syllables = random.randint(1, max_syllables)

    # Split phrase into words
    words = phrase.split()
    if not words:
        return None

    # Known meter types to look for
    known_meters = ['iambic', 'trochaic', 'anapestic', 'dactylic']

    # Try to find fragments that match criteria
    candidates = []

    # Try different window sizes (1 word, 2 words, 3 words, etc.)
    for window_size in range(1, len(words) + 1):
        for i in range(len(words) - window_size + 1):
            fragment_text = ' '.join(words[i:i + window_size])

            # Analyze this fragment
            analysis = get_poetic_analysis(fragment_text)

            # Check if it meets criteria
            if (analysis['syllable_count'] > 0 and
                analysis['syllable_count'] <= target_syllables):

                # Prefer fragments with known meter types
                if analysis['meter_type'] in known_meters:
                    candidates.append((fragment_text, analysis, True))  # True = has known meter
                else:
                    candidates.append((fragment_text, analysis, False))  # False = unknown meter

    # If we found candidates with known meter types, prefer those
    known_meter_candidates = [c for c in candidates if c[2]]
    if known_meter_candidates:
        # Return a random one from the known meter candidates
        return random.choice(known_meter_candidates)[0]

    # If we found any candidates at all, use them
    if candidates:
        return random.choice(candidates)[0]

    # Fallback: just return a random word from the phrase
    return random.choice(words) if words else None


# Example Usage (uncomment to test)
# if __name__ == '__main__':
#     line1 = "Shall I compare thee to a summer's day?"
#     line2 = "Thou art more lovely and more temperate."
#     line3 = "The forest burns with a fiery glow."
#     line4 = "Galloping steeds in the night do flow."
#
#     # Analyze the poetic features of each line
#     analysis1 = get_poetic_analysis(line1)
#     analysis2 = get_poetic_analysis(line2)
#     analysis3 = get_poetic_analysis(line3)
#     analysis4 = get_poetic_analysis(line4)
#
#     # Display results
#     for i, (line, analysis) in enumerate(zip([line1, line2, line3, line4], [analysis1, analysis2, analysis3, analysis4]), start=1):
#         print(f"Line {i}: {line}")
#         print(f"Meter: {analysis['meter']}")
#         print(f"Meter Type: {analysis['meter_type']}")
#         print(f"Rhyme: {analysis['rhyme']}")
#         print(f"Syllable Count: {analysis['syllable_count']}")
#         print(f"Metrical Feet: {analysis['metrical_feet']}")
#         print()