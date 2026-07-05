"""
Quick test for the multimodal_complaint function's local server.
Run this in a SECOND terminal while `functions-framework --target=submit_report ...`
is running in the first one.

Usage:
    python test_submit_report.py            # text-only test
    python test_submit_report.py --image     # text + image test
"""
import sys
import requests

USE_IMAGE = "--image" in sys.argv

data = {
    "text": "Large pothole blocking one lane near Ameerpet metro",
    "lat": "17.4374",
    "lon": "78.4482",
}

if USE_IMAGE:
    # Path to a local test image — update this to wherever you saved it
    IMAGE_PATH = "test_pothole.jpg"
    with open(IMAGE_PATH, "rb") as f:
        files = {"image": (IMAGE_PATH, f, "image/jpeg")}
        resp = requests.post("http://localhost:8080", data=data, files=files)
else:
    resp = requests.post("http://localhost:8080", data=data)

print(f"Status code: {resp.status_code}")
if resp.status_code in (200, 201):
    print("Response body (JSON):")
    print(resp.json())
else:
    print("Server returned an error. Raw response text:")
    print(resp.text[:3000])  # first 3000 chars, enough to see the traceback