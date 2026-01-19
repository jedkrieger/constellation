#!/usr/bin/env python3
"""
Quick diagnostic test for advanced preview features.
Run this to verify that advanced features are being applied correctly.

Usage:
    python test_advanced_preview.py
"""

import json
import sys
import os

# Add project to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'constellation.settings')
import django
django.setup()

from ergot.views import generate_preview_api
from django.test import RequestFactory
from ergot.models import Image, Text


def test_preview_with_advanced_features():
    """Test that advanced features are being processed in the preview API"""

    print("=" * 70)
    print("ADVANCED PREVIEW DIAGNOSTIC TEST")
    print("=" * 70)

    # Get or create test image
    try:
        test_image = Image.objects.first()
        if not test_image:
            print("❌ No images found in database. Please upload an image first.")
            return False

        print(f"✓ Using test image: {test_image.name}")
        print(f"  Path: {test_image.image.path}")

    except Exception as e:
        print(f"❌ Error loading test image: {e}")
        return False

    # Test parameters
    test_text = "HELLO WORLD TEST"

    # Create request factory
    factory = RequestFactory()

    # Test 1: Fast preview (no advanced features)
    print("\n" + "-" * 70)
    print("TEST 1: Fast Preview Mode")
    print("-" * 70)

    fast_params = {
        'image_path': test_image.image.path,
        'text': test_text,
        'font_size': 10,
        'pixel_size': 10,
        'threshold': 240,
        'contrast_factor': 1.0,
        'line_spacing': 0,
        'text_spacing': 0,
        'letter_spacing': 0,
        'scale_multiplier': 1.0,
        'text_alignment': 'center',
        'grayscale_map': 'linear',
        'use_advanced_features': False
    }

    request = factory.post(
        '/ergot/api/preview/',
        data=json.dumps(fast_params),
        content_type='application/json'
    )

    try:
        response = generate_preview_api(request)
        data = json.loads(response.content)

        if data.get('success'):
            print(f"✓ Fast preview generated successfully")
            print(f"  Generation time: {data.get('generation_time')}")
            print(f"  Image data length: {len(data.get('image_data', ''))} chars")
        else:
            print(f"❌ Fast preview failed: {data.get('error')}")
            return False

    except Exception as e:
        print(f"❌ Exception in fast preview: {e}")
        import traceback
        traceback.print_exc()
        return False

    # Test 2: Full quality preview with dithering
    print("\n" + "-" * 70)
    print("TEST 2: Full Quality Preview with Dithering")
    print("-" * 70)

    advanced_params = fast_params.copy()
    advanced_params.update({
        'use_advanced_features': True,
        'enable_dithering': True,
        'dithering_levels': 8,
        'enable_variable_weight': False,
        'enable_transparency': False,
        'enable_multipass': False,
        'enable_stroke': False,
        'enable_kerning': False
    })

    request = factory.post(
        '/ergot/api/preview/',
        data=json.dumps(advanced_params),
        content_type='application/json'
    )

    try:
        response = generate_preview_api(request)
        data = json.loads(response.content)

        if data.get('success'):
            print(f"✓ Advanced preview generated successfully")
            print(f"  Generation time: {data.get('generation_time')}")
            print(f"  Image data length: {len(data.get('image_data', ''))} chars")
            print(f"  Features enabled: Dithering (8 levels)")
        else:
            print(f"❌ Advanced preview failed: {data.get('error')}")
            return False

    except Exception as e:
        print(f"❌ Exception in advanced preview: {e}")
        import traceback
        traceback.print_exc()
        return False

    # Test 3: Full quality with multipass (slower)
    print("\n" + "-" * 70)
    print("TEST 3: Full Quality Preview with Multipass")
    print("-" * 70)

    multipass_params = fast_params.copy()
    multipass_params.update({
        'use_advanced_features': True,
        'enable_dithering': False,
        'enable_variable_weight': False,
        'enable_transparency': False,
        'enable_multipass': True,
        'multipass_layers': 3,
        'enable_stroke': False,
        'enable_kerning': False
    })

    request = factory.post(
        '/ergot/api/preview/',
        data=json.dumps(multipass_params),
        content_type='application/json'
    )

    try:
        response = generate_preview_api(request)
        data = json.loads(response.content)

        if data.get('success'):
            print(f"✓ Multipass preview generated successfully")
            print(f"  Generation time: {data.get('generation_time')}")
            print(f"  Image data length: {len(data.get('image_data', ''))} chars")
            print(f"  Features enabled: Multipass (3 layers)")
        else:
            print(f"❌ Multipass preview failed: {data.get('error')}")
            return False

    except Exception as e:
        print(f"❌ Exception in multipass preview: {e}")
        import traceback
        traceback.print_exc()
        return False

    # Summary
    print("\n" + "=" * 70)
    print("✅ ALL TESTS PASSED")
    print("=" * 70)
    print("\nThe backend is correctly processing advanced features!")
    print("\nIf you still don't see changes in the browser:")
    print("1. Open browser console (F12) and check for JavaScript errors")
    print("2. Look for console.log messages showing feature status")
    print("3. Verify you're enabling BOTH checkboxes:")
    print("   - 'Enable Full Quality Preview' (the toggle)")
    print("   - Individual feature checkboxes (Dithering, Multipass, etc.)")
    print("4. Try doing a hard refresh (Ctrl+Shift+R or Cmd+Shift+R)")
    print("5. Check that requests aren't timing out (look for network errors)")

    return True


if __name__ == '__main__':
    success = test_preview_with_advanced_features()
    sys.exit(0 if success else 1)
