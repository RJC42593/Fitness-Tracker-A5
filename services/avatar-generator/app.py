"""Create a PNG avatar from one or two initials."""

from io import BytesIO
import re

from flask import Flask, jsonify, request, send_file
from PIL import Image, ImageDraw, ImageFont

app = Flask(__name__)
SIZES = (64, 128, 256)


@app.post("/avatar")
def create_avatar():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(success=False, error="Send a JSON object."), 400

    initials = data.get("initials")
    if not isinstance(initials, str) or not re.fullmatch(r"[A-Za-z]{1,2}", initials):
        return jsonify(success=False, error="initials must contain one or two letters A-Z."), 400

    size = data.get("size", 128)
    if type(size) is not int or size not in SIZES:
        return jsonify(success=False, error="size must be 64, 128, or 256."), 400

    foreground = data.get("foreground", "#FFFFFF")
    background = data.get("background", "#2563EB")
    for name, color in (("foreground", foreground), ("background", background)):
        if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            return jsonify(success=False, error=f"{name} must be a #RRGGBB color."), 400
    if foreground.lower() == background.lower():
        return jsonify(success=False, error="foreground and background must be different."), 400

    # Fit both letters inside the image and center their visible bounding box.
    image = Image.new("RGB", (size, size), background)
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=size // 2)
    left, top, right, bottom = draw.textbbox((0, 0), initials, font=font)
    position = ((size - (right - left)) / 2 - left,
                (size - (bottom - top)) / 2 - top)
    draw.text(position, initials, font=font, fill=foreground)

    output = BytesIO()
    image.save(output, format="PNG")
    output.seek(0)
    return send_file(output, mimetype="image/png", download_name="avatar.png")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5003)
