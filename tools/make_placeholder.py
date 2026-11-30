"""Regenerate the explicitly non-canonical sample artwork (requires Pillow)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1] / "src/deskbound/data/example/sprites"
ROOT.mkdir(parents=True, exist_ok=True)
S = 2


def draw_pose(pose):
    wide = pose == "sign"
    width, height = (300, 280) if wide else (256, 256)
    dx, dy = (22, 20) if wide else (0, 0)
    image = Image.new("RGBA", (width * S, height * S))
    draw = ImageDraw.Draw(image)
    def box(b):
        return tuple(round((v + (dx if i % 2 == 0 else dy)) * S) for i, v in enumerate(b))
    def ellipse(b, fill, outline="#263641", w=3):
        draw.ellipse(box(b), fill=fill, outline=outline, width=w*S)
    def polygon(points, fill, outline="#263641", w=3):
        points = [((x+dx)*S, (y+dy)*S) for x,y in points]
        draw.polygon(points, fill=fill)
        draw.line(points + [points[0]], fill=outline, width=w*S, joint="curve")
    def line(points, fill="#263641", w=3):
        draw.line([((x+dx)*S, (y+dy)*S) for x,y in points], fill=fill, width=w*S, joint="curve")

    # Pip is a deliberately generic papercraft creature, not a Liora likeness.
    ellipse((60, 191, 112, 228), "#405361")
    ellipse((143, 191, 195, 228), "#405361")
    polygon([(75,150),(100,140),(156,140),(181,150),(169,205),(86,205)], "#e8b852")
    ellipse((48,149,80,179), "#e9b49b")
    ellipse((176,149,208,179), "#e9b49b")
    polygon([(61,70),(65,27),(101,46),(126,28),(151,46),(188,27),(192,72)], "#409a99")
    ellipse((60,49,196,163), "#e9b49b")
    polygon([(62,78),(70,43),(108,47),(128,60),(160,42),(190,58),(194,77),(162,67),(142,75),(118,64),(96,75)], "#409a99")
    if pose == "sleep":
        line([(87,105),(97,110),(107,105)])
        line([(150,105),(160,110),(170,105)])
        ellipse((123,127,133,136), "#7d3652", w=2)
    else:
        if pose in ("wink", "giggle"):
            line([(87,105),(98,110),(109,104)], w=4)
        else:
            ellipse((91,98,102,116), "#263641", w=2)
        ellipse((153,98,164,116), "#263641", w=2)
        if pose == "giggle":
            ellipse((119,125,138,141), "#9c485c", w=2)
        elif pose == "sign":
            line([(118,136),(137,136)], w=4)
            ellipse((74,119,84,125), "#ee91a4", outline="#ee91a4", w=1)
            ellipse((171,119,181,125), "#ee91a4", outline="#ee91a4", w=1)
        else:
            line([(117,130),(124,135),(134,135),(141,129)], w=3)
    if pose == "dangle":
        line([(76,171),(49,184)], w=7)
        line([(179,171),(207,184)], w=7)
        line([(88,204),(79,234)], w=8)
        line([(166,204),(177,234)], w=8)
    if pose == "land":
        line([(33,221),(50,217)], fill="#e4b352", w=4)
        line([(205,217),(223,221)], fill="#e4b352", w=4)
    if pose == "sign":
        draw.rounded_rectangle(box((47,174,209,227)), radius=10*S, fill="#fff3c5", outline="#263641", width=3*S)
        try:
            font = ImageFont.truetype("DejaVuSans-Bold.ttf", 15*S)
        except OSError:
            font = ImageFont.load_default(size=15*S)
        draw.text(((128+dx)*S, (199+dy)*S), "STOP POKING!", fill="#263641", font=font, anchor="mm")
    return image.resize((width, height), Image.Resampling.LANCZOS)


for pose_name in ("stand", "wink", "giggle", "sign", "dangle", "land", "sleep"):
    draw_pose(pose_name).save(ROOT / f"{pose_name}.png", optimize=True)
