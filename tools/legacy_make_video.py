import os
import sys
import base64
from google import genai
from google.genai import types

def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        token_path = os.path.expanduser("~/.config/gemini/token")
        if os.path.exists(token_path):
            with open(token_path, "r") as f:
                api_key = f.read().strip()

    if not api_key:
        print("Error: GEMINI_API_KEY environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    prompt = sys.argv[1] if len(sys.argv) > 1 else (
        "Cinematic medium shot inside a dimly lit café at dusk. "
        "A young woman in a beige trench coat looks up nervously from her coffee cup "
        "as rain hits the window. Soft ambient café noise and rain, 24fps film look."
    )

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(api_version="v1beta")
    )

    result = client.interactions.create(
        api_version="v1beta",
        model="gemini-omni-1.2-flash",
        input=prompt,
        response_format={
            "type": "video",
            "duration": "5s",
            "resolution": "720p"
        }
    )

    video_bytes = base64.b64decode(result.output_video.data)
    with open("clip1.mp4", "wb") as f:
        f.write(video_bytes)

    print(result.id)

if __name__ == "__main__":
    main()
