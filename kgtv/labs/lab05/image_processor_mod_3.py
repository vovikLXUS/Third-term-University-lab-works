"""
Laboratory Work #5: Computer Graphics and Visualization.
Topic: Implementation and analysis of an image processing algorithm - variant 8: the beetle
method (contour tracing of objects on a binarised image).
Author: Volodymyr Datsyshyn, Group IPZ-23.

The module inherits the whole functionality of laboratory works #1-#4 (menu items 1-20)
and extends it with the algorithms of laboratory work #5, variant 8 (menu items 21-26).
The method is implemented manually - pixel by pixel, without ready-made contour-tracing
functions of image-processing libraries.
"""
from __future__ import annotations
import os
import glob
import time
import textwrap
from typing import Sequence
import numpy as np
from PIL import Image, ImageDraw, ImageFont


# HELPER FUNCTIONS & COLOR UTILITIES
def get_size_kb(filepath: str) -> float:
    """Returns file size in kilobytes."""
    return os.path.getsize(filepath) / 1024.0 if os.path.isfile(filepath) else 0.0

# Lab 3
def save_image(img: Image.Image, output_path: str) -> None:
    """
    Saves an image, automatically creating parent directories.
    Handles converting RGBA/transparency to RGB with white background for JPEG/BMP.
    """
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    ext = os.path.splitext(output_path)[1].lower()
    save_img = img
    if ext in (".jpg", ".jpeg", ".bmp") and img.mode in ("RGBA", "LA", "P"):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[3])
        save_img = bg
    elif ext in (".jpg", ".jpeg") and img.mode != "RGB":
        save_img = img.convert("RGB")
    save_img.save(output_path)
    size_kb = get_size_kb(output_path)
    print(f"Saved: {output_path} ({save_img.width}x{save_img.height}, {size_kb:.2f} KB)")


def parse_color(color_val: str | tuple | list) -> tuple[int, int, int]:
    """Parses color representation (name, hex, tuple, or comma-separated string) into RGB tuple."""
    if isinstance(color_val, (tuple, list)) and len(color_val) >= 3:
        return (int(color_val[0]), int(color_val[1]), int(color_val[2]))

    s = str(color_val).strip().lower()
    palette = {
        "white": (255, 255, 255), "black": (0, 0, 0), "red": (255, 0, 0),
        "green": (0, 255, 0), "blue": (0, 0, 255), "yellow": (255, 255, 0),
        "cyan": (0, 255, 255), "magenta": (255, 0, 255), "gray": (128, 128, 128),
        "lightgray": (211, 211, 211), "darkgray": (64, 64, 64),
        "orange": (255, 165, 0), "gold": (255, 215, 0), "navy": (0, 0, 128)
    }
    if s in palette:
        return palette[s]
    if s.startswith("#"):
        s = s[1:]
    if len(s) == 6 and all(c in "0123456789abcdef" for c in s):
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    if len(s) == 3 and all(c in "0123456789abcdef" for c in s):
        return (int(s[0] * 2, 16), int(s[1] * 2, 16), int(s[2] * 2, 16))

    parts = [int(p.strip()) for p in s.split(",") if p.strip()]
    if len(parts) >= 3 and all(0 <= p <= 255 for p in parts[:3]):
        return (parts[0], parts[1], parts[2])
    return (255, 255, 255)


def load_font(font_size: int, font_name: str | None = None) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Loads a TrueType font with graceful fallback to system fonts or default bitmap font."""
    candidate_paths = []
    if font_name:
        candidate_paths.append(font_name)
    # Common Windows system fonts
    win_fonts = [
        "arial.ttf", "calibri.ttf", "tahoma.ttf", "segoeui.ttf", "times.ttf",
        "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf", "C:/Windows/Fonts/times.ttf"
    ]
    candidate_paths.extend(win_fonts)

    for path in candidate_paths:
        try:
            return ImageFont.truetype(path, font_size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=font_size)
    except Exception:
        return ImageFont.load_default()


def merge_images(
    img1_path: str,
    img2_path: str,
    output_path: str,
    direction: str = "horizontal",
    resize_mode: str = "fit",
    align: str = "center",
    bg_color: tuple = (255, 255, 255, 0),
    spacing: int = 0
) -> Image.Image:
    """
    Merges two images_lw2 either horizontally or vertically.
    direction: 'horizontal' (or 'h') | 'vertical' (or 'v')
    resize_mode:
        - 'fit': proportionally scales the second image to match the dimension of the first image
                 (height for horizontal, width for vertical)
        - 'pad': keeps original sizes and pads the smaller image with bg_color
    align:
        - for horizontal: 'top', 'center', 'bottom'
        - for vertical: 'left', 'center', 'right'
    spacing: optional blank gap between images_lw2 in pixels
    """
    with Image.open(img1_path) as i1, Image.open(img2_path) as i2:
        img1 = i1.convert("RGBA")
        img2 = i2.convert("RGBA")
        dir_clean = direction.strip().lower()
        is_horiz = dir_clean in ("horizontal", "h", "horiz")

        w1, h1 = img1.size
        w2, h2 = img2.size
        print(f"  • Image 1 '{os.path.basename(img1_path)}': {w1}x{h1}")
        print(f"  • Image 2 '{os.path.basename(img2_path)}': {w2}x{h2}")

        if is_horiz:
            if resize_mode == "fit" and h1 != h2:
                # Proportionally scale img2 so its height matches img1
                target_h = h1
                target_w2 = max(1, int(round(w2 * (target_h / h2))))
                img2 = img2.resize((target_w2, target_h), Image.Resampling.LANCZOS)
                w2, h2 = img2.size
                print(f"    -> Rescaled Image 2 to {w2}x{h2} (matching height {h1}px)")

            total_width = w1 + spacing + w2
            total_height = max(h1, h2)
            merged = Image.new("RGBA", (total_width, total_height), bg_color)

            # Calculate Y positions based on vertical alignment
            if align == "top":
                y1, y2 = 0, 0
            elif align == "bottom":
                y1, y2 = total_height - h1, total_height - h2
            else:  # 'center'
                y1, y2 = (total_height - h1) // 2, (total_height - h2) // 2

            merged.paste(img1, (0, y1), mask=img1)
            merged.paste(img2, (w1 + spacing, y2), mask=img2)
            desc = f"Horizontal merge ({total_width}x{total_height})"

        else:  # Vertical
            if resize_mode == "fit" and w1 != w2:
                # Proportionally scale img2 so its width matches img1
                target_w = w1
                target_h2 = max(1, int(round(h2 * (target_w / w2))))
                img2 = img2.resize((target_w, target_h2), Image.Resampling.LANCZOS)
                w2, h2 = img2.size
                print(f"    -> Rescaled Image 2 to {w2}x{h2} (matching width {w1}px)")

            total_width = max(w1, w2)
            total_height = h1 + spacing + h2
            merged = Image.new("RGBA", (total_width, total_height), bg_color)

            # Calculate X positions based on horizontal alignment
            if align == "left":
                x1, x2 = 0, 0
            elif align == "right":
                x1, x2 = total_width - w1, total_width - w2
            else:  # 'center'
                x1, x2 = (total_width - w1) // 2, (total_width - w2) // 2

            merged.paste(img1, (x1, 0), mask=img1)
            merged.paste(img2, (x2, h1 + spacing), mask=img2)
            desc = f"Vertical merge ({total_width}x{total_height})"

        save_image(merged, output_path)
        print(f"  • {desc} completed successfully with mode='{resize_mode}', align='{align}'")
        return merged


def add_watermark(
    input_path: str,
    output_path: str,
    text: str = "CONFIDENTIAL",
    position: str | tuple[int, int] = "center",
    opacity: float = 0.5,
    font_size: int = 40,
    font_color: str | tuple = "white",
    angle: float = 0.0,
    stroke_width: int = 2,
    stroke_color: str | tuple = "black",
    shadow: bool = True,
    tile: bool = False,
    font_path: str | None = None,
    margin: int = 30
) -> Image.Image:
    """
    Applies a customizable watermark to an image.
    text: Watermark text string.
    position: 'center', 'top-left', 'top-right', 'bottom-left', 'bottom-right' or (x, y) coordinates.
    opacity: Transparency factor from 0.0 (transparent) to 1.0 (opaque) or 0..255.
    font_size: Font size in pixels.
    font_color: Watermark text color (name, hex, RGB).
    angle: Rotation angle in degrees (e.g., 30 or 45 for diagonal watermarks).
    stroke_width: Width of text outline border (preserves readability across contrast backgrounds).
    stroke_color: Outline color.
    shadow: When True, renders a subtle drop shadow to prevent blending with textures.
    tile: When True, tiles watermark repeatedly across the entire canvas in a security pattern.
    """
    # Normalize opacity to 0..255
    if opacity <= 1.0:
        alpha_val = int(np.clip(round(opacity * 255), 0, 255))
    else:
        alpha_val = int(np.clip(round(opacity), 0, 255))

    rgb_text = parse_color(font_color)
    rgb_stroke = parse_color(stroke_color)
    font = load_font(font_size, font_path)

    with Image.open(input_path) as base_img:
        base_rgba = base_img.convert("RGBA")
        bw, bh = base_rgba.size

        watermark_layer = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))

        if tile:
            # Tiled watermark pattern across the entire image
            step_x = max(100, int(font_size * len(text) * 0.75) + 60)
            step_y = max(80, int(font_size * 2.5) + 50)
            render_angle = angle if angle != 0 else 30.0

            # Render single watermark stamp
            stamp = _create_watermark_stamp(text, font, rgb_text, rgb_stroke, alpha_val,
                                           render_angle, stroke_width, shadow)
            sw, sh = stamp.size

            for y in range(-sh, bh + sh, step_y):
                offset_x = (y // step_y % 2) * (step_x // 2)
                for x in range(-sw + offset_x, bw + sw, step_x):
                    watermark_layer.paste(stamp, (x, y), mask=stamp)

            print(f"  • Applied tiled security watermark pattern (angle={render_angle}°, alpha={alpha_val}/255)")

        else:
            # Single positioned watermark
            stamp = _create_watermark_stamp(text, font, rgb_text, rgb_stroke, alpha_val,
                                           angle, stroke_width, shadow)
            sw, sh = stamp.size

            # Resolve coordinates
            if isinstance(position, (tuple, list)) and len(position) >= 2:
                pos_x, pos_y = int(position[0]), int(position[1])
            else:
                pos_str = str(position).strip().lower()
                if pos_str == "top-left":
                    pos_x, pos_y = margin, margin
                elif pos_str == "top-right":
                    pos_x, pos_y = max(0, bw - sw - margin), margin
                elif pos_str == "bottom-left":
                    pos_x, pos_y = margin, max(0, bh - sh - margin)
                elif pos_str == "bottom-right":
                    pos_x, pos_y = max(0, bw - sw - margin), max(0, bh - sh - margin)
                else:  # "center"
                    pos_x, pos_y = max(0, (bw - sw) // 2), max(0, (bh - sh) // 2)

            watermark_layer.paste(stamp, (pos_x, pos_y), mask=stamp)
            print(f"  • Placed watermark '{text}' at ({pos_x}, {pos_y}), size={font_size}px, "
                  f"color={rgb_text}, opacity={alpha_val/255*100:.0f}%, angle={angle}°")

        # Composite base with watermark layer
        result = Image.alpha_composite(base_rgba, watermark_layer)
        save_image(result, output_path)
        return result


def _create_watermark_stamp(
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    rgb_text: tuple[int, int, int],
    rgb_stroke: tuple[int, int, int],
    alpha: int,
    angle: float,
    stroke_width: int,
    shadow: bool
) -> Image.Image:
    """Renders a standalone rotated/shadowed watermark stamp image."""
    dummy_draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    bbox = dummy_draw.textbbox((0, 0), text, font=font, stroke_width=stroke_width)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    pad = stroke_width * 2 + 10
    stamp_w = text_w + pad * 2 + (4 if shadow else 0)
    stamp_h = text_h + pad * 2 + (4 if shadow else 0)
    stamp = Image.new("RGBA", (stamp_w, stamp_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(stamp)

    origin_x = pad - bbox[0]
    origin_y = pad - bbox[1]

    # Optional shadow for high contrast on noisy backgrounds
    if shadow:
        shadow_alpha = int(alpha * 0.45)
        draw.text(
            (origin_x + 3, origin_y + 3),
            text,
            font=font,
            fill=(0, 0, 0, shadow_alpha),
            stroke_width=stroke_width,
            stroke_fill=(0, 0, 0, shadow_alpha)
        )

    # Main text with outline stroke
    text_fill = (rgb_text[0], rgb_text[1], rgb_text[2], alpha)
    stroke_fill = (rgb_stroke[0], rgb_stroke[1], rgb_stroke[2], int(alpha * 0.8)) if stroke_width > 0 else None

    draw.text(
        (origin_x, origin_y),
        text,
        font=font,
        fill=text_fill,
        stroke_width=stroke_width,
        stroke_fill=stroke_fill
    )

    if angle != 0:
        stamp = stamp.rotate(angle, expand=True, resample=Image.Resampling.BICUBIC)

    return stamp


def create_slideshow_gif(
    image_paths: Sequence[str],
    output_path: str,
    duration_sec: float = 1.5,
    loop: int = 0,
    target_size: tuple[int, int] | None = None
) -> str:
    """
    Creates an animated GIF slideshow from a sequence of images_lw2.
    Preserves aspect ratios by letterboxing onto a neat canvas.
    duration_sec: display duration per frame in seconds.
    loop: 0 means infinite loop.
    target_size: optional fixed frame size (width, height). Defaults to max image bounds.
    """
    valid_paths = [p for p in image_paths if os.path.isfile(p)]
    if not valid_paths:
        raise ValueError("No valid image files provided for slideshow GIF.")

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    # Determine canvas dimensions
    frames_orig = [Image.open(p) for p in valid_paths]
    if target_size is None:
        max_w = max(img.width for img in frames_orig)
        max_h = max(img.height for img in frames_orig)
        target_size = (max_w, max_h)
    tw, th = target_size

    processed_frames = []
    for img in frames_orig:
        canvas = Image.new("RGBA", (tw, th), (20, 24, 30, 255))
        # Proportionally fit image into (tw, th)
        ratio = min(tw / img.width, th / img.height)
        nw, nh = max(1, int(img.width * ratio)), max(1, int(img.height * ratio))
        fitted = img.convert("RGBA").resize((nw, nh), Image.Resampling.LANCZOS)
        px = (tw - nw) // 2
        py = (th - nh) // 2
        canvas.paste(fitted, (px, py), mask=fitted)
        processed_frames.append(canvas.convert("RGB"))

    duration_ms = max(50, int(round(duration_sec * 1000)))
    processed_frames[0].save(
        output_path,
        save_all=True,
        append_images=processed_frames[1:],
        duration=duration_ms,
        loop=loop,
        optimize=True
    )
    size_kb = get_size_kb(output_path)
    print(f"  • Slideshow GIF generated: {output_path} ({len(processed_frames)} frames, "
          f"{tw}x{th}, delay={duration_sec:.2f}s, size={size_kb:.2f} KB)")
    return output_path


def run_slideshow_cli(image_paths: Sequence[str], delay_sec: float = 1.0, max_cycles: int = 1) -> None:
    """Non-GUI / headless console slideshow runner."""
    valid_paths = [p for p in image_paths if os.path.isfile(p)]
    if not valid_paths:
        print("  [!] No images_lw2 found for slideshow.")
        return

    print(f"\n--- Running CLI Slideshow ({len(valid_paths)} images_lw2, delay={delay_sec}s) ---")
    for cycle in range(max_cycles):
        for idx, p in enumerate(valid_paths, start=1):
            with Image.open(p) as img:
                print(f"  [Slide {idx}/{len(valid_paths)}] Displaying: {os.path.basename(p)} "
                      f"({img.width}x{img.height}, {img.mode})")
            time.sleep(delay_sec)
    print("--- CLI Slideshow complete ---\n")


def run_slideshow_gui(image_dir_or_files: str | Sequence[str], delay_sec: float = 2.0) -> None:
    """Launches the interactive Tkinter Slideshow Player GUI."""
    try:
        import tkinter as tk
        from tkinter import ttk
        from PIL import ImageTk
    except ImportError as e:
        print(f"Tkinter / ImageTk not available ({e}). Falling back to CLI mode.")
        if isinstance(image_dir_or_files, str) and os.path.isdir(image_dir_or_files):
            files = sorted(glob.glob(os.path.join(image_dir_or_files, "*.*")))
        else:
            files = list(image_dir_or_files)
        run_slideshow_cli(files, delay_sec=delay_sec)
        return

    # Collect images_lw2
    if isinstance(image_dir_or_files, str) and os.path.isdir(image_dir_or_files):
        exts = ("*.png", "*.jpg", "*.jpeg", "*.bmp", "*.webp")
        files = []
        for ext in exts:
            files.extend(glob.glob(os.path.join(image_dir_or_files, ext)))
        files.sort()
    elif isinstance(image_dir_or_files, str) and os.path.isfile(image_dir_or_files):
        files = [image_dir_or_files]
    else:
        files = [f for f in image_dir_or_files if os.path.isfile(f)]

    if not files:
        print("  [!] No valid images_lw2 found to display.")
        return

    root = tk.Tk()
    root.title("Computer Graphics & Visualization — Slideshow Player (Lab #3)")
    root.geometry("900x700")
    root.minsize(600, 450)
    root.configure(bg="#1E1E2E")

    # State
    current_idx = [0]
    is_playing = [True]
    current_delay = [int(delay_sec * 1000)]
    timer_id = [None]
    tk_img_ref = [None]

    # UI Widgets
    top_bar = tk.Frame(root, bg="#282A36", pady=8, padx=12)
    top_bar.pack(fill=tk.X, side=tk.TOP)

    title_label = tk.Label(
        top_bar,
        text="Laboratory Work #3 — Image Slideshow Player",
        font=("Segoe UI", 12, "bold"),
        fg="#F8F8F2",
        bg="#282A36"
    )
    title_label.pack(side=tk.LEFT)

    info_label = tk.Label(
        top_bar,
        text="",
        font=("Segoe UI", 10),
        fg="#8BE9FD",
        bg="#282A36"
    )
    info_label.pack(side=tk.RIGHT)

    # Canvas for display
    canvas = tk.Label(root, bg="#181825")
    canvas.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    # Control toolbar at bottom
    control_frame = tk.Frame(root, bg="#282A36", pady=10, padx=15)
    control_frame.pack(fill=tk.X, side=tk.BOTTOM)

    def show_slide(idx: int):
        idx = idx % len(files)
        current_idx[0] = idx
        img_path = files[idx]

        cw = max(100, canvas.winfo_width() if canvas.winfo_width() > 1 else 860)
        ch = max(100, canvas.winfo_height() if canvas.winfo_height() > 1 else 520)

        with Image.open(img_path) as orig:
            ow, oh = orig.size
            ratio = min(cw / ow, ch / oh, 1.0)
            nw, nh = max(1, int(ow * ratio)), max(1, int(oh * ratio))
            display_img = orig.copy().resize((nw, nh), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(display_img)
            tk_img_ref[0] = photo
            canvas.configure(image=photo)

            filename = os.path.basename(img_path)
            info_label.config(text=f"Slide {idx + 1} / {len(files)}  |  {filename} ({ow}x{oh} px)")

    def next_slide():
        show_slide(current_idx[0] + 1)

    def prev_slide():
        show_slide(current_idx[0] - 1)

    def toggle_play():
        is_playing[0] = not is_playing[0]
        btn_play.config(text="⏸ Pause" if is_playing[0] else "▶ Play")
        if is_playing[0]:
            schedule_next()
        elif timer_id[0]:
            root.after_cancel(timer_id[0])
            timer_id[0] = None

    def schedule_next():
        if timer_id[0]:
            root.after_cancel(timer_id[0])
        if is_playing[0]:
            timer_id[0] = root.after(current_delay[0], auto_advance)

    def auto_advance():
        if is_playing[0]:
            next_slide()
            schedule_next()

    def update_delay(val):
        current_delay[0] = max(200, int(float(val) * 1000))
        delay_label.config(text=f"Speed: {float(val):.1f}s")
        if is_playing[0]:
            schedule_next()

    # Controls
    btn_prev = tk.Button(control_frame, text="⏮ Prev", command=prev_slide,
                         font=("Segoe UI", 9, "bold"), bg="#6272A4", fg="white", padx=10, relief=tk.FLAT)
    btn_prev.pack(side=tk.LEFT, padx=5)

    btn_play = tk.Button(control_frame, text="⏸ Pause", command=toggle_play,
                         font=("Segoe UI", 9, "bold"), bg="#50FA7B", fg="#282A36", padx=15, relief=tk.FLAT)
    btn_play.pack(side=tk.LEFT, padx=5)

    btn_next = tk.Button(control_frame, text="Next ⏭", command=next_slide,
                         font=("Segoe UI", 9, "bold"), bg="#6272A4", fg="white", padx=10, relief=tk.FLAT)
    btn_next.pack(side=tk.LEFT, padx=5)

    delay_label = tk.Label(control_frame, text=f"Speed: {delay_sec:.1f}s",
                           font=("Segoe UI", 9), fg="#F8F8F2", bg="#282A36", padx=10)
    delay_label.pack(side=tk.LEFT, padx=5)

    slider = tk.Scale(control_frame, from_=0.5, to=5.0, resolution=0.1, orient=tk.HORIZONTAL,
                      command=update_delay, bg="#282A36", fg="#F8F8F2", highlightthickness=0,
                      length=150, showvalue=False)
    slider.set(delay_sec)
    slider.pack(side=tk.LEFT, padx=5)

    btn_close = tk.Button(control_frame, text="Close ✖", command=root.destroy,
                          font=("Segoe UI", 9), bg="#FF5555", fg="white", padx=10, relief=tk.FLAT)
    btn_close.pack(side=tk.RIGHT, padx=5)

    # Keyboard shortcuts
    root.bind("<Left>", lambda e: prev_slide())
    root.bind("<Right>", lambda e: next_slide())
    root.bind("<space>", lambda e: toggle_play())
    root.bind("<Escape>", lambda e: root.destroy())
    root.bind("<Configure>", lambda e: show_slide(current_idx[0]))

    root.update()
    show_slide(0)
    schedule_next()
    root.mainloop()


# LAB 1 & LAB 2 FOUNDATIONAL FUNCTIONS
# Lab 1: Formats & Resizing
def convert_formats(file_paths: list[str], formats: list[str], output_dir: str) -> None:
    """Converts images_lw2 to selected formats and compares file sizes (Lab 1)."""
    os.makedirs(output_dir, exist_ok=True)
    for path in file_paths:
        if not os.path.isfile(path):
            continue
        with Image.open(path) as img:
            base_name = os.path.splitext(os.path.basename(path))[0]
            for fmt in formats:
                fmt = fmt.strip().lstrip(".").lower()
                out_path = os.path.join(output_dir, f"{base_name}.{fmt}")
                save_image(img, out_path)


def resize_images(file_paths: list[str], output_dir: str, target_w: int | None = None,
                  target_h: int | None = None) -> None:
    """Resizes images_lw2 while preserving aspect ratio (Lab 1)."""
    os.makedirs(output_dir, exist_ok=True)
    for path in file_paths:
        if not os.path.isfile(path):
            continue
        with Image.open(path) as img:
            w, h = img.size
            if target_w and target_h:
                nw, nh = target_w, target_h
            elif target_w:
                nw, nh = target_w, int(round(h * target_w / w))
            elif target_h:
                nw, nh = int(round(w * target_h / h)), target_h
            else:
                continue
            res = img.resize((nw, nh), Image.Resampling.LANCZOS)
            out_path = os.path.join(output_dir, f"resized_{nw}x{nh}_{os.path.basename(path)}")
            save_image(res, out_path)


# Lab 2: Transparency, Cropping, and Contrast
def set_transparency(input_path: str, output_path: str, alpha: int = 128) -> None:
    """Modifies overall image transparency via alpha channel (Lab 2)."""
    with Image.open(input_path) as img:
        rgba = img.convert("RGBA")
        rgba.putalpha(int(np.clip(alpha, 0, 255)))
        save_image(rgba, output_path)


def make_color_transparent(input_path: str, output_path: str, target_rgb=(240, 240, 240), tolerance: int = 15) -> None:
    """Removes a solid background color (Chroma Key) (Lab 2)."""
    with Image.open(input_path) as img:
        arr = np.array(img.convert("RGBA"), dtype=np.int32)
        diff = np.abs(arr[:, :, :3] - np.array(target_rgb, dtype=np.int32))
        mask = np.all(diff <= tolerance, axis=-1)
        arr[mask, 3] = 0
        res = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
        save_image(res, output_path)


def overlay_layer(base_path: str, overlay_path: str, output_path: str, pos=(0, 0), opacity: float = 1.0) -> None:
    """Overlays a semi-transparent layer onto a base image (Lab 2)."""
    with Image.open(base_path) as base, Image.open(overlay_path) as over:
        base = base.convert("RGBA")
        over = over.convert("RGBA")
        if opacity < 1.0:
            arr = np.array(over, dtype=np.float32)
            arr[:, :, 3] = np.clip(arr[:, :, 3] * opacity, 0, 255)
            over = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
        canvas = Image.new("RGBA", base.size, (0, 0, 0, 0))
        canvas.paste(over, pos)
        result = Image.alpha_composite(base, canvas)
        save_image(result, output_path)


def split_image(input_path: str, output_dir: str, num_parts: int = 3, orientation: str = "v") -> list[str]:
    """Splits an image into equal strips (Lab 2)."""
    os.makedirs(output_dir, exist_ok=True)
    generated = []
    with Image.open(input_path) as img:
        w, h = img.size
        ext = os.path.splitext(input_path)[1] or ".png"
        for i in range(num_parts):
            if orientation == "v":
                left = int(round(i * w / num_parts))
                right = int(round((i + 1) * w / num_parts))
                box = (left, 0, right, h)
            else:
                top = int(round(i * h / num_parts))
                bottom = int(round((i + 1) * h / num_parts))
                box = (0, top, w, bottom)
            part = img.crop(box)
            out_file = os.path.join(output_dir, f"part_{i+1}{ext}")
            save_image(part, out_file)
            generated.append(out_file)
    return generated


def crop_keep_region(input_path: str, output_path: str, box: tuple[int, int, int, int]) -> None:
    """Crops the image to keep selected bounding box (Lab 2)."""
    with Image.open(input_path) as img:
        cropped = img.crop(box)
        save_image(cropped, output_path)


def crop_remove_region(input_path: str, output_path: str, box: tuple[int, int, int, int], fill_color=None) -> None:
    """Removes selected bounding box: transparent cutout or solid fill (Lab 2)."""
    with Image.open(input_path) as img:
        x1, y1, x2, y2 = box
        if fill_color is None:
            res = img.convert("RGBA")
            arr = np.array(res)
            arr[y1:y2, x1:x2, 3] = 0
            res = Image.fromarray(arr, mode="RGBA")
        else:
            res = img.convert("RGB")
            arr = np.array(res)
            arr[y1:y2, x1:x2, :3] = fill_color
            res = Image.fromarray(arr, mode="RGB")
        save_image(res, output_path)


def adjust_contrast(input_path: str, output_path: str, k: float = 1.5) -> None:
    """Adjusts contrast using formula NewY := K * (OldY - AveY) + AveY (Lab 2)."""
    with Image.open(input_path) as img:
        has_alpha = (img.mode == "RGBA")
        work_img = img.convert("RGBA" if has_alpha else "RGB")
        arr = np.array(work_img, dtype=np.float32)
        mean_before = float(np.mean(arr[:, :, :3]))
        std_before = float(np.std(arr[:, :, :3]))
        for c in range(3):
            ave_y = float(np.mean(arr[:, :, c]))
            arr[:, :, c] = np.clip(k * (arr[:, :, c] - ave_y) + ave_y, 0, 255)
        mean_after = float(np.mean(arr[:, :, :3]))
        std_after = float(np.std(arr[:, :, :3]))
        mode = "RGBA" if has_alpha else "RGB"
        result = Image.fromarray(arr.astype(np.uint8), mode=mode)
        save_image(result, output_path)
        print(f"  • Factor K={k:.2f} | Contrast σ: {std_before:.1f} -> {std_after:.1f} | AveY: {mean_before:.1f} -> {mean_after:.1f}")


# ----------------------------------------------------------------------------------------------------------------------
# LAB 4: COLOR IMAGE ANALYSIS
# Luminance weights from the lab manual: Y = 0.299*R + 0.587*G + 0.114*B
LUMA_R, LUMA_G, LUMA_B = 0.299, 0.587, 0.114


def load_rgb_array(input_path: str) -> np.ndarray:
    """Loads an image as an uint8 RGB array. Transparency is flattened onto white."""
    with Image.open(input_path) as img:
        if img.mode in ("RGBA", "LA", "P"):
            rgba = img.convert("RGBA")
            bg = Image.new("RGB", rgba.size, (255, 255, 255))
            bg.paste(rgba, mask=rgba.split()[3])
            return np.array(bg, dtype=np.uint8)
        return np.array(img.convert("RGB"), dtype=np.uint8)


def compute_luminance_matrix(rgb: np.ndarray) -> np.ndarray:
    """Returns the (H, W) brightness matrix Y = 0.299*R + 0.587*G + 0.114*B (float, 0..255)."""
    rgb_f = rgb.astype(np.float64)
    return LUMA_R * rgb_f[:, :, 0] + LUMA_G * rgb_f[:, :, 1] + LUMA_B * rgb_f[:, :, 2]


def luminance_to_uint8(y: np.ndarray) -> np.ndarray:
    """Rounds the luminance matrix to integers and clips it into the 0..255 range."""
    return np.clip(np.rint(y), 0, 255).astype(np.uint8)


def _get_pyplot(show: bool):
    """Imports matplotlib.pyplot; uses the non-interactive 'Agg' backend when no window is needed."""
    import matplotlib
    if not show:
        matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    return plt


# TASK 1: DISPLAY THE ORIGINAL COLOR IMAGE
def show_color_image(input_path: str, output_path: str | None = None, show: bool = True) -> None:
    """Displays the original color image on screen and optionally saves the figure."""
    plt = _get_pyplot(show)
    rgb = load_rgb_array(input_path)
    h, w = rgb.shape[:2]
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.imshow(rgb)
    ax.set_title(f"Original color image: {os.path.basename(input_path)} ({w}x{h})")
    ax.axis("off")
    fig.tight_layout()
    if output_path:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        fig.savefig(output_path, dpi=120)
        print(f"Saved: {output_path} ({get_size_kb(output_path):.2f} KB)")
    if show:
        plt.show()
    plt.close(fig)


# TASK 2: BRIGHTNESS (LUMINANCE) MATRIX
def print_luminance_matrix(
    input_path: str,
    x0: int = 0,
    y0: int = 0,
    width: int = 10,
    height: int = 10,
    csv_path: str | None = None,
) -> np.ndarray:
    """
    Prints a fragment (x0, y0, width x height) of the brightness matrix on screen.
    The complete matrix can additionally be saved to a CSV file (csv_path).
    Returns the full (H, W) matrix of integer brightness values.
    """
    rgb = load_rgb_array(input_path)
    y_mat = luminance_to_uint8(compute_luminance_matrix(rgb))
    h, w = y_mat.shape
    x1, y1 = min(w, x0 + width), min(h, y0 + height)
    print(f"  Brightness matrix of '{os.path.basename(input_path)}': {w}x{h} (rows x cols = {h}x{w})")
    print(f"  Fragment: columns {x0}..{x1 - 1}, rows {y0}..{y1 - 1}")
    header = "      " + " ".join(f"{c:4d}" for c in range(x0, x1))
    print(header)
    for r in range(y0, y1):
        print(f"{r:5d} " + " ".join(f"{int(v):4d}" for v in y_mat[r, x0:x1]))
    print(f"  Y min={y_mat.min()}, max={y_mat.max()}, mean={y_mat.mean():.2f}, std={y_mat.std():.2f}")
    if csv_path:
        os.makedirs(os.path.dirname(csv_path) or ".", exist_ok=True)
        np.savetxt(csv_path, y_mat, fmt="%d", delimiter=";")
        print(f"Saved full matrix: {csv_path} ({get_size_kb(csv_path):.2f} KB)")
    return y_mat


def explain_pixel_luminance(input_path: str, x: int = 0, y: int = 0) -> float:
    """Prints a step-by-step luminance calculation for one pixel."""
    rgb = load_rgb_array(input_path)
    h, w = rgb.shape[:2]
    x, y = max(0, min(w - 1, x)), max(0, min(h - 1, y))
    r, g, b = (int(v) for v in rgb[y, x])
    yr, yg, yb = LUMA_R * r, LUMA_G * g, LUMA_B * b
    total = yr + yg + yb
    print(f"  Pixel ({x}, {y}) of '{os.path.basename(input_path)}': R={r}, G={g}, B={b}")
    print(f"  Y = 0.299*{r} + 0.587*{g} + 0.114*{b}")
    print(f"  Y = {yr:.3f} + {yg:.3f} + {yb:.3f} = {total:.3f} -> {int(round(total))}")
    return total


# TASK 3 & 4: HISTOGRAMS
def plot_luminance_histogram(input_path: str, output_path: str | None = None, show: bool = True) -> np.ndarray:
    """
    Builds the brightness histogram of a color image (Y channel) together with
    separate R, G, B channel histograms. Returns the 256-bin brightness histogram.
    """
    plt = _get_pyplot(show)
    rgb = load_rgb_array(input_path)
    y_mat = luminance_to_uint8(compute_luminance_matrix(rgb))
    hist_y = np.bincount(y_mat.ravel(), minlength=256)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    axes[0].bar(np.arange(256), hist_y, width=1.0, color="gray")
    axes[0].set_title("Brightness histogram (Y = 0.299R + 0.587G + 0.114B)")
    axes[0].set_xlabel("Brightness value (0..255)")
    axes[0].set_ylabel("Number of pixels")
    axes[0].set_xlim(0, 255)
    for idx, (name, color) in enumerate((("R", "red"), ("G", "green"), ("B", "blue"))):
        hist_c = np.bincount(rgb[:, :, idx].ravel(), minlength=256)
        axes[1].plot(np.arange(256), hist_c, color=color, label=name, linewidth=1.2)
    axes[1].set_title("Histograms of RGB channels")
    axes[1].set_xlabel("Channel value (0..255)")
    axes[1].set_ylabel("Number of pixels")
    axes[1].set_xlim(0, 255)
    axes[1].legend()
    fig.suptitle(f"{os.path.basename(input_path)}")
    fig.tight_layout()
    if output_path:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        fig.savefig(output_path, dpi=120)
        print(f"Saved: {output_path} ({get_size_kb(output_path):.2f} KB)")
    peak = int(np.argmax(hist_y))
    print(f"  Mean brightness={y_mat.mean():.2f}, std={y_mat.std():.2f}, most frequent value={peak} ({hist_y[peak]} px)")
    if show:
        plt.show()
    plt.close(fig)
    return hist_y


def plot_grayscale_histogram(input_path: str, output_path: str | None = None, show: bool = True) -> np.ndarray:
    """Builds the histogram of the image converted to grayscale (task 4, last item)."""
    plt = _get_pyplot(show)
    gray = luminance_to_uint8(compute_luminance_matrix(load_rgb_array(input_path)))
    hist = np.bincount(gray.ravel(), minlength=256)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    axes[0].imshow(gray, cmap="gray", vmin=0, vmax=255)
    axes[0].set_title("Grayscale image")
    axes[0].axis("off")
    axes[1].bar(np.arange(256), hist, width=1.0, color="dimgray")
    axes[1].set_title("Histogram of the grayscale image")
    axes[1].set_xlabel("Gray level (0..255)")
    axes[1].set_ylabel("Number of pixels")
    axes[1].set_xlim(0, 255)
    fig.tight_layout()
    if output_path:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        fig.savefig(output_path, dpi=120)
        print(f"Saved: {output_path} ({get_size_kb(output_path):.2f} KB)")
    if show:
        plt.show()
    plt.close(fig)
    return hist


# TASK 4: COLOR CHARACTERISTICS CHANGE
def otsu_threshold(gray: np.ndarray) -> int:
    """Finds the binarization threshold automatically (Otsu's method: max between-class variance)."""
    hist = np.bincount(gray.ravel(), minlength=256).astype(np.float64)
    total = hist.sum()
    levels = np.arange(256)
    sum_all = float((hist * levels).sum())
    w_b = 0.0
    sum_b = 0.0
    best_t, best_var = 0, -1.0
    for t in range(256):
        w_b += hist[t]
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += t * hist[t]
        m_b = sum_b / w_b
        m_f = (sum_all - sum_b) / w_f
        var_between = w_b * w_f * (m_b - m_f) ** 2
        if var_between > best_var:
            best_var, best_t = var_between, t
    return best_t


def binarize_image(input_path: str, output_path: str, threshold: int | str = 128) -> Image.Image:
    """
    Binarization: NewY = 0 if OldY <= P else 255 (applied to the full-color pixel brightness).
    threshold: integer 0..255 or 'otsu' (automatic threshold).
    """
    gray = luminance_to_uint8(compute_luminance_matrix(load_rgb_array(input_path)))
    if isinstance(threshold, str) and threshold.strip().lower() == "otsu":
        p = otsu_threshold(gray)
        print(f"  Otsu threshold P = {p}")
    else:
        p = int(threshold)
    bw = np.where(gray > p, 255, 0).astype(np.uint8)
    white_pct = 100.0 * float((bw == 255).sum()) / bw.size
    print(f"  Binarization with P={p}: white={white_pct:.1f}%, black={100 - white_pct:.1f}%")
    result = Image.fromarray(bw, mode="L")
    save_image(result, output_path)
    return result


def to_grayscale(input_path: str, output_path: str) -> Image.Image:
    """Grayscale conversion: Y = 0.299R + 0.587G + 0.114B, then R = G = B = Y."""
    rgb = load_rgb_array(input_path)
    gray = luminance_to_uint8(compute_luminance_matrix(rgb))
    result = Image.fromarray(np.stack([gray, gray, gray], axis=2), mode="RGB")
    save_image(result, output_path)
    print(f"  Grayscale: mean Y={gray.mean():.2f}, min={gray.min()}, max={gray.max()}")
    return result


def negative_image(input_path: str, output_path: str) -> Image.Image:
    """Negative: every channel is replaced with its complement to 255 (R := 255 - R, ...)."""
    rgb = load_rgb_array(input_path)
    neg = (255 - rgb).astype(np.uint8)
    result = Image.fromarray(neg, mode="RGB")
    save_image(result, output_path)
    print(f"  Negative: mean before={rgb.mean():.2f}, after={neg.mean():.2f}")
    return result



# ----------------------------------------------------------------------------------------------------------------------
# LAB 5 (VARIANT 8): THE BEETLE METHOD - CONTOUR TRACING OF OBJECTS
# ----------------------------------------------------------------------------------------------------------------------
# The idea of the method. A virtual "beetle" is put on a border pixel of an object of a
# binarised image and crawls over it according to a very simple rule:
#       * standing on a BLACK pixel (a pixel of the object) it turns LEFT;
#       * standing on a WHITE pixel (a pixel of the background) it turns RIGHT;
#       * after every turn it makes one step forward in the current direction.
# Moving this way the beetle is forced to stay on the border between the object and the
# background, therefore its trace repeats the outline (contour) of the object. The walk stops
# when the beetle returns to the starting pixel with the starting direction (a closed contour)
# or when it reaches the border of the image / the limit of steps (an unclosed contour).
#
# The beetle knows only two states of a point, so the image is first converted to the luminance
# Y = 0.299R + 0.587G + 0.114B (the formula of Lab 4) and binarised by a threshold P: a point
# belongs to an object if Y <= P. The threshold is given by the user or chosen automatically by
# Otsu's method (otsu_threshold, implemented in Lab 4).
#
# Besides the classic rule the implementation supports the mirrored one ("right-handed beetle",
# a simple check of the correctness), tracing of several objects, the minimal length of a
# contour (filters out the traces of noise points) and an animation of the walk.

BEETLE_MOVES = ((-1, 0), (0, 1), (1, 0), (0, -1))   # up, right, down, left (4-connectivity)


# SMALL HELPERS USED BY LABS 5-6
def save_rgb(array: np.ndarray, output_path: str) -> None:
    """Saves a uint8 RGB array as an image file (through save_image of Lab 3)."""
    save_image(Image.fromarray(array, mode="RGB"), output_path)


def mask_to_rgb(mask: np.ndarray) -> np.ndarray:
    """Turns a boolean mask into a black-and-white RGB image: object - black, background - white."""
    gray = np.where(mask, 0, 255).astype(np.uint8)
    return np.dstack([gray, gray, gray])


def save_figure(image_paths: Sequence[str], titles: Sequence[str], output_path: str,
                rows: int = 1, suptitle: str | None = None, show: bool = False) -> None:
    """
    Puts several saved images into one figure - the summary picture used in the report.
    The images are placed row by row; the number of columns is computed from `rows`.
    """
    plt = _get_pyplot(show)
    columns = (len(image_paths) + rows - 1) // rows
    fig, axes = plt.subplots(rows, columns, figsize=(4.3 * columns, 4.0 * rows))
    for ax, path, title in zip(np.ravel(axes), image_paths, titles):
        ax.imshow(np.asarray(Image.open(path)))
        ax.set_title("\n".join(textwrap.wrap(title, 42)), fontsize=10)
        ax.axis("off")
    if suptitle:
        fig.suptitle(suptitle)
        fig.tight_layout(rect=(0, 0, 1, 0.96))   # a free strip for the common title
    else:
        fig.tight_layout()
    fig.savefig(output_path, dpi=110)
    print(f"Saved figure: {output_path}")
    if show:
        plt.show()
    else:
        plt.close(fig)


# THE METHOD ITSELF
def to_binary_mask(rgb: np.ndarray, threshold: int | str = "otsu",
                   invert: bool = False) -> tuple[np.ndarray, int]:
    """
    Converts a colour image into the two-state (binary) form needed by the beetle method.

    The luminance Y of every point is computed first, then the point is treated as a part of an
    object when Y <= P. With threshold="otsu" the value of P is chosen automatically by the
    method of Otsu (Lab 4). The flag `invert` swaps the object and the background, which is
    needed for the images where the objects are lighter than the background.

    Returns the boolean mask (True = object) and the used threshold.
    """
    y = compute_luminance_matrix(rgb)
    if threshold == "otsu":
        thr = otsu_threshold(luminance_to_uint8(y))
    else:
        thr = int(threshold)
    mask = y <= thr
    if invert:
        mask = ~mask
    print(f"  Binarization: P={thr}, object pixels = {100.0 * mask.mean():.2f}% of the image")
    return mask, thr


def trace_one_contour(binary: np.ndarray, start_y: int, start_x: int, turn: str = "left",
                      max_steps: int = 200_000) -> tuple[list, bool]:
    """
    The walk of one beetle - the core of the method.

    Parameters:
        binary - the boolean mask of the image (True = object);
        start_y, start_x - the pixel the beetle is put on;
        turn - "left" for the classic rule (turn left on an object pixel and right on a
               background one) or "right" for the mirrored one;
        max_steps - the limit of steps that protects from an endless walk.

    Returns the list of the visited points [(y, x), ...] - the trace of the beetle, which is
    the contour of the object - and the flag that says whether the contour was closed.

    The state of the walk is the triple (y, x, direction): returning into exactly the same
    state means that the contour is closed, while returning into the same point with another
    direction does not stop the walk.
    """
    height, width = binary.shape
    y, x = start_y, start_x
    direction = 1                               # the beetle starts moving to the right
    start_state = (y, x, direction)
    path = []
    for _ in range(max_steps):
        path.append((y, x))
        # the rule of the beetle: a turn by 90 degrees, its side depends on the colour of the
        # point the beetle stands on (the direction index grows clockwise)
        if binary[y, x]:                        # the beetle is on the object
            step = -1 if turn == "left" else 1
        else:                                   # the beetle is on the background
            step = 1 if turn == "left" else -1
        direction = (direction + step) % 4
        # one step forward in the new direction
        dy, dx = BEETLE_MOVES[direction]
        y, x = y + dy, x + dx
        if not (0 <= y < height and 0 <= x < width):
            return path, False                  # the object touches the border of the image
        if (y, x, direction) == start_state:
            return path, True                   # the contour is closed
    return path, False                          # the limit of steps is exhausted


def find_start_pixel(mask: np.ndarray, traced: np.ndarray, from_y: int = 0) -> tuple[int, int] | None:
    """
    Looks for the pixel to put the next beetle on: scanning the image row by row (top to bottom,
    left to right) it returns the first pixel of an object whose left neighbour is a background
    pixel - that is the left border of a not yet traced object. The outermost rows and columns
    are skipped, because a beetle put there would immediately leave the image.
    """
    height, width = mask.shape
    for y in range(max(from_y, 1), height - 1):
        row = mask[y].tolist()                  # a usual list of True/False is scanned faster
        done = traced[y].tolist()
        for x in range(1, width - 1):
            if row[x] and not row[x - 1] and not done[x]:
                return y, x
    return None


def mark_object(mask: np.ndarray, traced: np.ndarray, start: tuple) -> None:
    """
    Marks the whole object (the connected area of the mask that contains the starting point) as
    already processed, so that the next beetle is not put on another border pixel of the same
    figure. A usual flood fill with a stack and 4-connectivity is used.
    """
    height, width = mask.shape
    stack = [start]
    while stack:
        y, x = stack.pop()
        if not (0 <= y < height and 0 <= x < width):
            continue
        if traced[y, x] or not mask[y, x]:
            continue
        traced[y, x] = True
        stack.extend([(y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)])


def beetle_trace(rgb: np.ndarray, threshold: int | str = "otsu", invert: bool = False,
                 turn: str = "left", max_objects: int = 10, min_length: int = 20,
                 max_steps: int = 200_000) -> dict:
    """
    Applies the beetle method to the whole image: binarises it and then repeats the three steps
    "find the next object - walk around it - mark it as processed".

    Returns the dictionary with
        "mask"      - the binary mask of the image,
        "threshold" - the used binarization threshold,
        "contours"  - the list of the traces (every trace is a list of points),
        "stats"     - the list of tuples (number of the object, start point, number of steps,
                      number of different points of the contour, the contour is closed).
    """
    mask, thr = to_binary_mask(rgb, threshold, invert)
    traced = np.zeros_like(mask)
    contours, stats = [], []
    search_from = 0
    while len(contours) < max_objects:
        start = find_start_pixel(mask, traced, search_from)
        if start is None:
            break
        path, closed = trace_one_contour(mask, start[0], start[1], turn, max_steps)
        if not closed:
            # the beetle has run into the border of the image, so the contour is open; the part
            # of the border that lies on the other side of the starting point is traced by the
            # mirrored rule and the two traces are joined
            mirrored = "right" if turn == "left" else "left"
            back, _ = trace_one_contour(mask, start[0], start[1], mirrored, max_steps)
            path = back[::-1] + path
        mark_object(mask, traced, start)        # the object is processed...
        for y, x in path:
            traced[y, x] = True                 # ...and so is the trace of the beetle
        if len(path) >= min_length:             # a shorter trace is a noise point
            contours.append(path)
            stats.append((len(contours), start, len(path), len(set(path)), closed))
        search_from = start[0]                  # the scan continues from the same row
    total_steps = sum(len(path) for path in contours)
    print(f"  Beetle method ({turn}-handed): traced {len(contours)} contour(s), "
          f"total {total_steps} steps")
    return {"mask": mask, "threshold": thr, "contours": contours, "stats": stats}


def contours_to_image(shape: tuple, contours: list) -> np.ndarray:
    """Draws the traces of the beetle in black on a white background (the contour image)."""
    gray = np.full(shape[:2], 255, dtype=np.uint8)
    for path in contours:
        for y, x in path:
            gray[y, x] = 0
    return np.dstack([gray, gray, gray])


def contours_overlay(rgb: np.ndarray, contours: list, color=(255, 0, 0),
                     thickness: int = 1) -> np.ndarray:
    """Draws the found contours over the original image (by default with a red line)."""
    out = rgb.copy()
    r = thickness - 1                           # a point of the contour is drawn as a square
    for path in contours:
        for y, x in path:
            out[max(y - r, 0):y + r + 1, max(x - r, 0):x + r + 1] = color
    return out


def run_beetle_on_file(input_path: str, output_path: str | None = None, threshold: int | str = "otsu",
                       invert: bool = False, turn: str = "left", max_objects: int = 10,
                       min_length: int = 20, overlay_path: str | None = None,
                       binary_path: str | None = None) -> dict:
    """
    File-level wrapper: reads the image, applies the beetle method, prints the statistics of
    every traced contour and saves the binarised image, the contours and the overlay.
    """
    rgb = load_rgb_array(input_path)
    started = time.perf_counter()
    result = beetle_trace(rgb, threshold, invert, turn, max_objects, min_length)
    print(f"  Processing time: {time.perf_counter() - started:.3f} s")
    print(f"  {'#':>3}{'start (y, x)':>16}{'steps':>8}{'points':>8}{'closed':>8}")
    for number, start, steps, points, closed in result["stats"]:
        print(f"  {number:>3}{str(start):>16}{steps:>8}{points:>8}{'yes' if closed else 'no':>8}")
    if binary_path:
        save_rgb(mask_to_rgb(result["mask"]), binary_path)
    if output_path:
        save_rgb(contours_to_image(rgb.shape, result["contours"]), output_path)
    if overlay_path:
        save_rgb(contours_overlay(rgb, result["contours"], thickness=2), overlay_path)
    return result


def beetle_animation(input_path: str, output_gif: str, threshold: int | str = "otsu",
                     invert: bool = False, frames: int = 12, max_steps: int = 20_000) -> list:
    """
    Builds an animation of the walk of the beetle: the trace is drawn step by step, every next
    frame adds one more part of the path. The frames are glued into a GIF by the function
    create_slideshow_gif() of laboratory work #3.
    """
    rgb = load_rgb_array(input_path)
    mask, _ = to_binary_mask(rgb, threshold, invert)
    start = find_start_pixel(mask, np.zeros_like(mask))
    if start is None:
        print("  No object found - nothing to animate")
        return []
    path, closed = trace_one_contour(mask, start[0], start[1], "left", max_steps)
    steps_per_frame = max(len(path) // frames, 1)
    # the walk is drawn over the binarised image: the object is dark grey and the background is
    # light grey, so the red trace and the green beetle are visible on any picture
    gray = np.where(mask, 70, 225).astype(np.uint8)
    canvas = np.dstack([gray, gray, gray])
    frame_dir = os.path.join(os.path.dirname(output_gif) or ".", "_beetle_frames")
    os.makedirs(frame_dir, exist_ok=True)
    files = []
    for number in range(1, frames + 1):
        walked = path[:number * steps_per_frame]
        frame = contours_overlay(canvas, [walked], thickness=2)
        head_y, head_x = walked[-1]
        frame[max(head_y - 3, 0):head_y + 4, max(head_x - 3, 0):head_x + 4] = (0, 255, 0)
        name = os.path.join(frame_dir, f"frame_{number:03d}.png")
        Image.fromarray(frame, mode="RGB").save(name)
        files.append(name)
    create_slideshow_gif(files, output_gif, duration_sec=0.4)
    print(f"  Animation of the walk: {len(files)} frames, "
          f"contour {'closed' if closed else 'not closed'}")
    return files


def run_lab5_pipeline(input_path: str, out_dir: str = "output_lab5", threshold: int | str = "otsu",
                      invert: bool = False, max_objects: int = 10, min_length: int = 20,
                      show: bool = False) -> None:
    """
    Performs the whole task of laboratory work #5 (variant 8) for one image:
      1) binarises the image (the given threshold or the automatic one of Otsu);
      2) traces the contours of the objects by the beetle method (the classic left-handed rule
         and the mirrored right-handed one);
      3) repeats the tracing for three thresholds to show how the choice of P influences
         the result;
      4) saves the contour images, the overlays over the original, the animation of the walk
         and the two summary figures of the report.
    """
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.splitext(os.path.basename(input_path))[0]
    rgb = load_rgb_array(input_path)

    def out(name: str) -> str:
        """The full path of a result file inside the output directory."""
        return os.path.join(out_dir, f"{base}_{name}")

    save_rgb(rgb, out("00_original.png"))

    print("\n[1] Binarization and tracing (the classic left-handed rule)")
    result = run_beetle_on_file(input_path, out("10_contours.png"), threshold, invert, "left",
                                max_objects, min_length,
                                overlay_path=out("11_overlay.png"),
                                binary_path=out("01_binary.png"))

    print("\n[2] The mirrored rule (the right-handed beetle) - a check of the correctness")
    mirrored = beetle_trace(rgb, result["threshold"], invert, "right", max_objects, min_length)
    save_rgb(contours_to_image(rgb.shape, mirrored["contours"]), out("12_contours_right.png"))

    print("\n[3] Influence of the binarization threshold")
    used = result["threshold"]
    thresholds = [max(used // 2, 5), used, min(used + (255 - used) // 2, 250)]
    threshold_files = []
    print(f"  {'threshold P':>12}{'contours':>10}{'steps':>10}")
    for value in thresholds:
        current = beetle_trace(rgb, value, invert, "left", max_objects, min_length)
        path = out(f"20_contours_p{value}.png")
        save_rgb(contours_to_image(rgb.shape, current["contours"]), path)
        threshold_files.append(path)
        steps = sum(len(contour) for contour in current["contours"])
        print(f"  {value:>12}{len(current['contours']):>10}{steps:>10}")

    print("\n[4] Animation of the walk of the beetle")
    frames = beetle_animation(input_path, out("30_walk.gif"), used, invert, frames=12)

    # the summary figures used as the screenshots of the report
    save_figure([out("00_original.png"), out("01_binary.png"), out("10_contours.png"),
                 out("11_overlay.png"), threshold_files[0], threshold_files[2]],
                ["Оригінал", f"Бінаризація, P = {used}", "Контури (метод жука)",
                 "Контури поверх оригіналу", f"Поріг P = {thresholds[0]}",
                 f"Поріг P = {thresholds[2]}"],
                out("comparison.png"), rows=2, show=show)
    if frames:
        stages = [frames[0], frames[len(frames) // 3], frames[2 * len(frames) // 3], frames[-1]]
        save_figure(stages, [f"етап {i}" for i in (1, 2, 3, 4)], out("31_walk_stages.png"),
                    suptitle="Хід жука: зеленим позначено поточне положення, "
                             "червоним - пройдений слід", show=show)
    print(f"\nAll results are saved into '{out_dir}'")


# INTERACTIVE CLI MENU
def main() -> None:
    while True:
        print("\n" + "=" * 65)
        print("   LABORATORY WORK #5 (VARIANT 8): THE BEETLE METHOD - CONTOUR TRACING")
        print("=" * 65)
        print("--= LAB 1: FORMATS & RESIZING =--")
        print(" 1. Convert image formats (JPG, PNG, BMP, WEBP)")
        print(" 2. Resize images (proportional scaling)")
        print("--= LAB 2: TRANSPARENCY, CROPPING & CONTRAST =--")
        print(" 3. Change transparency (putalpha)")
        print(" 4. Remove background color (Chroma Key)")
        print(" 5. Overlay semi-transparent layer")
        print(" 6. Split image into N parts")
        print(" 7. Crop region (keep or remove)")
        print(" 8. Adjust contrast (NewY formula)")
        print("--= LAB 3: MERGE, WATERMARK & SLIDESHOW =--")
        print(" 9. Merge two images (Horizontal / Vertical)")
        print("10. Add custom watermark (text, position, opacity, color, angle)")
        print("11. Add tiled watermark pattern (security grid)")
        print("12. Launch interactive Slideshow Player (GUI Tkinter)")
        print("13. Export images to animated Slideshow GIF")
        print("--= LAB 4: COLOR IMAGE ANALYSIS =--")
        print("14. Display original color image")
        print("15. Print brightness matrix (fragment + CSV export)")
        print("16. Build brightness histogram (Y and R/G/B channels)")
        print("17. Binarization (black & white, fixed or Otsu threshold)")
        print("18. Convert to grayscale")
        print("19. Create negative")
        print("20. Grayscale histogram")
        print("--= LAB 5 (VARIANT 8): THE BEETLE METHOD =--")
        print("21. Binarize the image for tracing (luminance + threshold P / Otsu)")
        print("22. Trace the contours of the objects (the beetle method)")
        print("23. Trace one object from a given starting point")
        print("24. Compare the binarization thresholds (how P influences the contour)")
        print("25. Build an animation of the walk of the beetle (GIF)")
        print("26. Run the full Lab 5 pipeline (binarization + tracing + thresholds + GIF)")
        print("27. Exit")
        print("-" * 65)

        try:
            choice = input("Select an option (1-27): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting program.")
            break

        # --- LAB 1 ---
        if choice == "1":
            inp = input("Enter input image path(s) (comma-separated): ").strip()
            paths = [p.strip() for p in inp.split(",") if p.strip()]
            fmts = input("Enter target formats (e.g. png, jpg, bmp, webp): ").strip()
            fmt_list = [f.strip() for f in fmts.split(",") if f.strip()]
            out_dir = input("Enter output directory [default 'output_format']: ").strip() or "output_format"
            convert_formats(paths, fmt_list, out_dir)

        elif choice == "2":
            inp = input("Enter input image path(s) (comma-separated): ").strip()
            paths = [p.strip() for p in inp.split(",") if p.strip()]
            out_dir = input("Enter output directory [default 'output_resized']: ").strip() or "output_resized"
            w_str = input("Enter target width (or press Enter to skip): ").strip()
            h_str = input("Enter target height (or press Enter to skip): ").strip()
            resize_images(paths, out_dir, target_w=int(w_str) if w_str else None,
                          target_h=int(h_str) if h_str else None)

        # --- LAB 2 ---
        elif choice == "3":
            inp = input("Enter input image path: ").strip()
            out = input("Enter output image path: ").strip()
            set_transparency(inp, out, int(input("Enter alpha value (0-255): ").strip()))

        elif choice == "4":
            inp = input("Enter input image path: ").strip()
            make_color_transparent(inp, input("Enter output image path: ").strip())

        elif choice == "5":
            base = input("Enter base image path: ").strip()
            over = input("Enter overlay image path: ").strip()
            out = input("Enter output image path: ").strip()
            pos_x = int(input("Enter X coordinate for overlay: ").strip())
            pos_y = int(input("Enter Y coordinate for overlay: ").strip())
            opac = float(input("Enter overlay opacity (0.0..1.0): ").strip())
            overlay_layer(base, over, out, pos=(pos_x, pos_y), opacity=opac)

        elif choice == "6":
            inp = input("Enter input image path: ").strip()
            out_dir = input("Enter output directory for parts: ").strip()
            split_image(inp, out_dir, num_parts=int(input("Enter number of parts: ").strip()))

        elif choice == "7":
            inp = input("Enter input image path: ").strip()
            out = input("Enter output image path: ").strip()
            box = tuple(map(int, input("Enter coordinates X1,Y1,X2,Y2 (comma-separated): ").strip().split(",")))
            if input("Keep region (1) or Remove region (2): ").strip() == "1":
                crop_keep_region(inp, out, box)
            else:
                crop_remove_region(inp, out, box)

        elif choice == "8":
            inp = input("Enter input image path: ").strip()
            out = input("Enter output image path: ").strip()
            adjust_contrast(inp, out, float(input("Enter contrast factor K: ").strip()))

        # --- LAB 3 ---
        elif choice == "9":
            i1 = input("Enter path to first image: ").strip()
            i2 = input("Enter path to second image: ").strip()
            out = input("Enter output path (e.g., output_merge/merged.png): ").strip()
            direction = input("Enter direction (h - horizontal, v - vertical) [default 'h']: ").strip() or "h"
            mode = input("Enter resize mode (fit - rescale, pad - pad canvas) [default 'fit']: ").strip() or "fit"
            merge_images(i1, i2, out, direction=direction, resize_mode=mode)

        elif choice == "10":
            inp = input("Enter input image path: ").strip()
            out = input("Enter output image path: ").strip()
            txt = input("Enter watermark text: ").strip() or "WATERMARK"
            pos = input("Enter position ('center', 'top-left', 'bottom-right' or 'X,Y'): ").strip() or "center"
            if "," in pos:
                pos = tuple(map(int, pos.split(",")))
            opac = float(input("Enter opacity (0.0 .. 1.0 or 0 .. 255) [default 0.5]: ").strip() or "0.5")
            fsize = int(input("Enter font size in px [default 40]: ").strip() or "40")
            color = input("Enter color (name, hex or RGB) [default 'white']: ").strip() or "white"
            angle = float(input("Enter rotation angle in degrees [default 0]: ").strip() or "0")
            add_watermark(inp, out, text=txt, position=pos, opacity=opac, font_size=fsize,
                          font_color=color, angle=angle)

        elif choice == "11":
            inp = input("Enter input image path: ").strip()
            out = input("Enter output image path: ").strip()
            txt = input("Enter pattern text: ").strip() or "CONFIDENTIAL"
            opac = float(input("Enter opacity [default 0.3]: ").strip() or "0.3")
            add_watermark(inp, out, text=txt, opacity=opac, tile=True)

        elif choice == "12":
            folder = input("Enter folder path with images [default 'output_merge']: ").strip() or "output_merge"
            delay = float(input("Enter slide delay in seconds [default 2.0]: ").strip() or "2.0")
            run_slideshow_gui(folder, delay_sec=delay)

        elif choice == "13":
            folder = input("Enter folder path with images [default 'output_watermark']: ").strip() or "output_watermark"
            out = input("Enter output GIF path [default 'output_slideshow/slideshow.gif']: ").strip() or "output_slideshow/slideshow.gif"
            delay = float(input("Enter frame duration in seconds [default 1.5]: ").strip() or "1.5")
            files = []
            for ext in ("*.png", "*.jpg", "*.jpeg", "*.bmp"):
                files.extend(glob.glob(os.path.join(folder, ext)))
            files.sort()
            if files:
                create_slideshow_gif(files, out, duration_sec=delay)
            else:
                print(f"No image files found in '{folder}'")

        # --- LAB 4 ---
        elif choice == "14":
            inp = input("Enter input image path: ").strip()
            out = input("Enter path to save the figure (or press Enter to skip): ").strip() or None
            show_color_image(inp, out, show=True)

        elif choice == "15":
            inp = input("Enter input image path: ").strip()
            x0 = int(input("Enter fragment X0 [default 0]: ").strip() or "0")
            y0 = int(input("Enter fragment Y0 [default 0]: ").strip() or "0")
            fw = int(input("Enter fragment width [default 10]: ").strip() or "10")
            fh = int(input("Enter fragment height [default 10]: ").strip() or "10")
            csv_out = input("Enter CSV path for the full matrix (or press Enter to skip): ").strip() or None
            print_luminance_matrix(inp, x0, y0, fw, fh, csv_path=csv_out)
            explain_pixel_luminance(inp, x0, y0)

        elif choice == "16":
            inp = input("Enter input image path: ").strip()
            out = input("Enter path to save the histogram (or press Enter to skip): ").strip() or None
            plot_luminance_histogram(inp, out, show=True)

        elif choice == "17":
            inp = input("Enter input image path: ").strip()
            out = input("Enter output image path: ").strip()
            thr = input("Enter threshold P (0..255 or 'otsu') [default 128]: ").strip() or "128"
            binarize_image(inp, out, thr if thr.lower() == "otsu" else int(thr))

        elif choice == "18":
            inp = input("Enter input image path: ").strip()
            to_grayscale(inp, input("Enter output image path: ").strip())

        elif choice == "19":
            inp = input("Enter input image path: ").strip()
            negative_image(inp, input("Enter output image path: ").strip())

        elif choice == "20":
            inp = input("Enter input image path (any image; it is converted to grayscale): ").strip()
            out = input("Enter path to save the histogram (or press Enter to skip): ").strip() or None
            plot_grayscale_histogram(inp, out, show=True)

        # --- LAB 5 (VARIANT 8) ---
        elif choice == "21":
            inp = input("Enter input image path: ").strip()
            out = input("Enter output image path: ").strip()
            thr = input("Enter threshold P (0..255 or 'otsu') [default 'otsu']: ").strip() or "otsu"
            inv = (input("Objects are lighter than the background? (y/n) [default 'n']: ").strip() or "n").lower().startswith("y")
            rgb = load_rgb_array(inp)
            mask, used = to_binary_mask(rgb, thr if thr == "otsu" else int(thr), invert=inv)
            save_rgb(mask_to_rgb(mask), out)

        elif choice == "22":
            inp = input("Enter input image path: ").strip()
            out = input("Enter output image path (contours): ").strip()
            overlay = input("Enter path for the overlay over the original (or Enter to skip): ").strip() or None
            thr = input("Enter threshold P (0..255 or 'otsu') [default 'otsu']: ").strip() or "otsu"
            inv = (input("Objects are lighter than the background? (y/n) [default 'n']: ").strip() or "n").lower().startswith("y")
            turn = input("Rule of the beetle (left / right) [default 'left']: ").strip() or "left"
            objects = int(input("Maximal number of objects [default 10]: ").strip() or "10")
            min_len = int(input("Minimal length of a contour [default 20]: ").strip() or "20")
            run_beetle_on_file(inp, out, thr if thr == "otsu" else int(thr), invert=inv, turn=turn,
                               max_objects=objects, min_length=min_len, overlay_path=overlay)

        elif choice == "23":
            inp = input("Enter input image path: ").strip()
            out = input("Enter output image path: ").strip()
            thr = input("Enter threshold P (0..255 or 'otsu') [default 'otsu']: ").strip() or "otsu"
            inv = (input("Objects are lighter than the background? (y/n) [default 'n']: ").strip() or "n").lower().startswith("y")
            rgb = load_rgb_array(inp)
            mask, used = to_binary_mask(rgb, thr if thr == "otsu" else int(thr), invert=inv)
            coords = input("Enter the starting point Y,X (or press Enter for the automatic one): ").strip()
            if coords:
                sy, sx = (int(v) for v in coords.split(","))
            else:
                start = find_start_pixel(mask, np.zeros_like(mask))
                if start is None:
                    print("  No object found")
                    continue
                sy, sx = start
                print(f"  Automatic starting point: ({sy}, {sx})")
            turn = input("Rule of the beetle (left / right) [default 'left']: ").strip() or "left"
            path, closed = trace_one_contour(mask, sy, sx, turn)
            print(f"  Steps: {len(path)}, different points: {len(set(path))}, "
                  f"contour {'closed' if closed else 'NOT closed'}")
            save_rgb(contours_to_image(rgb.shape, [path]), out)

        elif choice == "24":
            inp = input("Enter input image path: ").strip()
            out_dir = input("Enter output directory [default 'output_lab5']: ").strip() or "output_lab5"
            values = input("Enter the thresholds, comma-separated [default '64,128,192']: ").strip() or "64,128,192"
            rgb = load_rgb_array(inp)
            base = os.path.splitext(os.path.basename(inp))[0]
            print(f"  {'threshold P':>12}{'contours':>10}{'steps':>10}")
            for value in [int(v) for v in values.split(",")]:
                result = beetle_trace(rgb, value)
                save_rgb(contours_to_image(rgb.shape, result["contours"]),
                         os.path.join(out_dir, f"{base}_20_contours_p{value}.png"))
                steps = sum(len(contour) for contour in result["contours"])
                print(f"  {value:>12}{len(result['contours']):>10}{steps:>10}")

        elif choice == "25":
            inp = input("Enter input image path: ").strip()
            out = input("Enter output GIF path: ").strip()
            thr = input("Enter threshold P (0..255 or 'otsu') [default 'otsu']: ").strip() or "otsu"
            frames = int(input("Enter the number of frames [default 12]: ").strip() or "12")
            beetle_animation(inp, out, thr if thr == "otsu" else int(thr), frames=frames)

        elif choice == "26":
            inp = input("Enter input image path: ").strip()
            out_dir = input("Enter output directory [default 'output_lab5']: ").strip() or "output_lab5"
            thr = input("Enter threshold P (0..255 or 'otsu') [default 'otsu']: ").strip() or "otsu"
            inv = (input("Objects are lighter than the background? (y/n) [default 'n']: ").strip() or "n").lower().startswith("y")
            objects = int(input("Maximal number of objects [default 10]: ").strip() or "10")
            show = (input("Show the comparison figure? (y/n) [default 'n']: ").strip() or "n").lower().startswith("y")
            run_lab5_pipeline(inp, out_dir, thr if thr == "otsu" else int(thr), invert=inv,
                              max_objects=objects, show=show)

        elif choice == "27":
            print("\nProgram finished!")
            break


if __name__ == "__main__":
    main()
