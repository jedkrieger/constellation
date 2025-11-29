import nltk
from nltk.corpus import cmudict

# Download NLTK data if not already present
nltk.download('cmudict')
nltk.download('punkt')

# Load CMU Pronouncing Dictionary
pronouncing_dict = cmudict.dict()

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
    """
    # Tokenize the line into words
    words = nltk.word_tokenize(line.lower())
    
    # Get the last word in the line
    last_word = words[-1]
    
    # Initialize outputs
    meter = ""
    rhyme = ""
    syllable_count = 0
    metrical_feet = 0
    meter_type = "unknown"

    try:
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
        if last_word in pronouncing_dict:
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
        "metrical_feet": metrical_feet
    }

# Example Usage
line1 = "Shall I compare thee to a summer's day?"
line2 = "Thou art more lovely and more temperate."
line3 = "The forest burns with a fiery glow."
line4 = "Galloping steeds in the night do flow."

# Analyze the poetic features of each line
analysis1 = get_poetic_analysis(line1)
analysis2 = get_poetic_analysis(line2)
analysis3 = get_poetic_analysis(line3)
analysis4 = get_poetic_analysis(line4)

# Display results
for i, (line, analysis) in enumerate(zip([line1, line2, line3, line4], [analysis1, analysis2, analysis3, analysis4]), start=1):
    print(f"Line {i}: {line}")
    print(f"Meter: {analysis['meter']}")
    print(f"Meter Type: {analysis['meter_type']}")
    print(f"Rhyme: {analysis['rhyme']}")
    print(f"Syllable Count: {analysis['syllable_count']}")
    print(f"Metrical Feet: {analysis['metrical_feet']}")
    print()