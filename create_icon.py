"""Generate SpeedReader icon file."""
import os

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("Pillow not installed. Installing...")
    os.system("pip install Pillow")
    from PIL import Image, ImageDraw, ImageFont


def create_icon():
    """Create a simple icon for SpeedReader."""
    sizes = [16, 32, 48, 64, 128, 256]
    images = []

    for size in sizes:
        # Create image with transparent background
        img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Draw blue circle
        padding = size // 8
        draw.ellipse(
            [padding, padding, size - padding, size - padding],
            fill='#4A90D9'
        )

        # Draw white "R" letter
        try:
            font_size = int(size * 0.5)
            font = ImageFont.truetype("segoeui.ttf", font_size)
        except (OSError, IOError):
            try:
                font = ImageFont.truetype("arial.ttf", font_size)
            except (OSError, IOError):
                font = ImageFont.load_default()

        text = "R"
        # Get text bounding box
        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        x = (size - text_width) // 2
        y = (size - text_height) // 2 - bbox[1]  # Adjust for baseline

        draw.text((x, y), text, fill='white', font=font)
        images.append(img)

    # Ensure assets directory exists
    os.makedirs('assets', exist_ok=True)

    # Save as ICO file with multiple sizes
    images[0].save(
        'assets/icon.ico',
        format='ICO',
        sizes=[(s, s) for s in sizes],
        append_images=images[1:]
    )

    print("Icon created: assets/icon.ico")


if __name__ == "__main__":
    create_icon()
