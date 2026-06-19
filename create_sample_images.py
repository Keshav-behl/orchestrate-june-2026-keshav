"""Create synthetic sample images for testing the pipeline."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import random
import numpy as np

out = Path("dataset/images/sample")
out.mkdir(parents=True, exist_ok=True)


def solid_image(w, h, color, noise=10):
    arr = np.ones((h, w, 3), dtype=np.uint8) * np.array(color, dtype=np.uint8)
    if noise:
        arr = arr + np.random.randint(-noise, noise, arr.shape, dtype=np.int16).astype(np.int8)
        arr = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


def car_image(w=1200, h=800, color=(150, 50, 50), dent=False, scratch=False):
    img = solid_image(w, h, (100, 120, 80))  # background
    draw = ImageDraw.Draw(img)
    # car body
    car_color = color
    draw.rectangle([100, 300, 1100, 650], fill=car_color)
    draw.rectangle([250, 200, 950, 310], fill=car_color)
    # wheels
    draw.ellipse([120, 580, 280, 700], fill=(30, 30, 30))
    draw.ellipse([920, 580, 1080, 700], fill=(30, 30, 30))
    # windows
    draw.rectangle([280, 220, 520, 300], fill=(180, 220, 255))
    draw.rectangle([560, 220, 920, 300], fill=(180, 220, 255))
    # headlights
    draw.ellipse([1050, 340, 1100, 390], fill=(255, 255, 200))
    draw.ellipse([100, 340, 150, 390], fill=(255, 100, 100))
    if dent:
        # Dent on front bumper
        for i in range(20):
            cx, cy = 950 + random.randint(-30, 30), 480 + random.randint(-20, 20)
            r = random.randint(5, 15)
            shade = tuple(max(0, c - 40) for c in car_color)
            draw.ellipse([cx-r, cy-r, cx+r, cy+r], fill=shade)
    if scratch:
        # Scratch on door
        sx, sy = 400, 400
        for i in range(80):
            draw.line([sx + i*3, sy + random.randint(-3, 3), sx + (i+1)*3, sy + random.randint(-3, 3)],
                      fill=(200, 180, 170), width=2)
    return img


def laptop_image(w=1000, h=700, crack=False, scratch=False, blurry=False):
    img = solid_image(w, h, (80, 80, 80))
    draw = ImageDraw.Draw(img)
    # laptop base
    draw.rectangle([100, 400, 900, 650], fill=(50, 50, 50))
    # laptop screen
    draw.rectangle([150, 100, 850, 400], fill=(20, 20, 20))
    # screen display area
    draw.rectangle([170, 120, 830, 380], fill=(30, 60, 30) if not crack else (30, 30, 30))
    # keyboard
    for row in range(4):
        for col in range(12):
            kx = 160 + col * 60
            ky = 430 + row * 40
            draw.rectangle([kx, ky, kx+50, ky+30], fill=(70, 70, 70))
    # serial number label
    draw.rectangle([380, 620, 600, 640], fill=(240, 240, 200))
    draw.text((385, 622), "SN:LAP123456", fill=(0, 0, 0))
    if crack:
        # Crack lines on screen
        draw.line([300, 150, 500, 300], fill=(200, 200, 200), width=3)
        draw.line([300, 150, 250, 280], fill=(180, 180, 180), width=2)
        draw.line([300, 150, 380, 130], fill=(180, 180, 180), width=2)
        draw.line([500, 300, 600, 350], fill=(160, 160, 160), width=2)
    if scratch:
        for i in range(40):
            kx = 200 + i * 8
            draw.line([kx, 435, kx + 3, 455], fill=(120, 120, 120), width=1)
    if blurry:
        # Apply blur-like effect via downsampling
        img = img.resize((w//4, h//4)).resize((w, h))
    return img


def package_image(w=900, h=700, crushed=False, torn=False):
    img = solid_image(w, h, (180, 140, 100))  # cardboard color background
    draw = ImageDraw.Draw(img)
    # Box
    box_color = (210, 170, 120)
    if crushed:
        # Deformed box
        draw.polygon([(100, 100), (800, 100), (820, 600), (80, 620)], fill=box_color)
        draw.polygon([(100, 100), (800, 100), (750, 50), (130, 50)], fill=(190, 150, 100))
        # Crush marks
        for i in range(5):
            cx = random.randint(200, 700)
            cy = random.randint(200, 500)
            draw.line([cx - 40, cy, cx + 40, cy + 20], fill=(150, 110, 70), width=4)
    else:
        draw.rectangle([100, 100, 800, 600], fill=box_color)
        draw.rectangle([100, 100, 800, 160], fill=(190, 150, 100))
    # Shipping label
    draw.rectangle([250, 200, 600, 320], fill=(255, 255, 255))
    draw.text((260, 210), "SHIP TO:", fill=(0, 0, 0))
    draw.text((260, 230), "123 Main St", fill=(0, 0, 0))
    draw.text((260, 250), "City, State 12345", fill=(0, 0, 0))
    # Tape
    if torn:
        # Torn tape / ripped area
        draw.line([100, 130, 800, 130], fill=(180, 190, 255), width=8)
        # Tear
        pts = [(350, 100), (380, 140), (360, 170), (400, 130), (420, 160)]
        for i in range(len(pts) - 1):
            draw.line([pts[i], pts[i+1]], fill=(150, 110, 70), width=3)
    else:
        draw.line([100, 130, 800, 130], fill=(180, 190, 255), width=8)
    return img


# Car images
car_image(dent=True).save(out / "car_dent_1.jpg", "JPEG", quality=90)
car_image(w=1100, h=750, color=(120, 80, 40), dent=True).save(out / "car_dent_2.jpg", "JPEG", quality=90)
car_image(scratch=True, color=(200, 180, 30)).save(out / "car_scratch.jpg", "JPEG", quality=90)
car_image(color=(180, 200, 210)).save(out / "car_ok_1.jpg", "JPEG", quality=90)
car_image(w=1000, h=700, color=(30, 60, 180)).save(out / "car_ok_2.jpg", "JPEG", quality=90)

# Laptop images
laptop_image(crack=True).save(out / "laptop_screen_crack.jpg", "JPEG", quality=90)
laptop_image(scratch=True).save(out / "laptop_scratch.jpg", "JPEG", quality=90)
laptop_image(blurry=True).save(out / "laptop_blur.jpg", "JPEG", quality=90)

# Package images
package_image(crushed=True).save(out / "package_crush.jpg", "JPEG", quality=90)
package_image(torn=True).save(out / "package_tear.jpg", "JPEG", quality=90)
package_image().save(out / "package_ok.jpg", "JPEG", quality=90)

# Phone photo simulation (screenshot-like without EXIF)
phone_sim = solid_image(1080, 1920, (40, 40, 40))
draw = ImageDraw.Draw(phone_sim)
draw.rectangle([50, 200, 1030, 1720], fill=(255, 255, 255))
draw.text((100, 250), "Screenshot of claim form", fill=(0, 0, 0))
draw.text((100, 300), "Laptop screen cracked", fill=(0, 0, 0))
phone_sim.save(out / "phone_photo.jpg", "JPEG", quality=90)

print(f"Created {len(list(out.glob('*.jpg')))} sample images in {out}")
