from datetime import datetime
from pathlib import Path
import time
import tkinter as tk
from tkinter import filedialog

import cv2 as cv
import numpy as np


CAMERA_INDEX = 0
BACKGROUND_FRAME_COUNT = 20
MOTION_WARNING_THRESHOLD = 8.0
OUTPUT_WINDOW = "Invisibility Cloak"

PRESETS_RGB = {
    "Original (green + pink)": ((0, 180, 0), (220, 40, 180)),
    "Green": ((0, 180, 0),),
    "Pink": ((220, 40, 180),),
    "Blue": ((30, 90, 220),),
    "Red": ((220, 30, 30),),
}
PRESET_NAMES = tuple(PRESETS_RGB) + ("Custom RGB",)
DEFAULT_RGB = (0, 180, 0)
DEFAULT_TOLERANCE = 70
VIDEO_EXTENSIONS = {".avi", ".m4v", ".mkv", ".mov", ".mp4", ".wmv"}


def _update_color_swatch(swatch, color):
    red, green, blue = color
    swatch.configure(
        background=f"#{red:02x}{green:02x}{blue:02x}",
        text=f"Selected RGB: ({red}, {green}, {blue})",
    )


def _set_control_status(state, message):
    state["status"].set(message)
    if "captured successfully" in message.lower():
        state["status_label"].configure(background="#d5f5e3", foreground="#145a32")
    elif "movement" in message.lower() or "capturing" in message.lower():
        state["status_label"].configure(background="#fcf3cf", foreground="#7d6608")
    else:
        state["status_label"].configure(background="#d6eaf8", foreground="#154360")
    state["root"].update_idletasks()
    state["root"].update()


def _create_control_panel():
    """Create the color controls and status panel used alongside the video."""
    root = tk.Tk()
    root.title("Cloak Controls")
    root.geometry("390x590")
    root.resizable(False, False)

    state = {
        "root": root,
        "preset": tk.StringVar(value="Green"),
        "red": tk.IntVar(value=DEFAULT_RGB[0]),
        "green": tk.IntVar(value=DEFAULT_RGB[1]),
        "blue": tk.IntVar(value=DEFAULT_RGB[2]),
        "tolerance": tk.IntVar(value=DEFAULT_TOLERANCE),
        "status": tk.StringVar(value="Starting camera..."),
        "status_label": None,
        "running": True,
        "loading_preset": False,
    }

    def update_swatch(*_args):
        _update_color_swatch(
            swatch,
            (state["red"].get(), state["green"].get(), state["blue"].get()),
        )

    def use_custom_color(_value=None):
        if not state["loading_preset"]:
            state["preset"].set("Custom RGB")
        update_swatch()

    def apply_preset(_event=None):
        name = state["preset"].get()
        if name not in PRESETS_RGB:
            return
        rgb = PRESETS_RGB[name][0]
        state["loading_preset"] = True
        try:
            state["red"].set(rgb[0])
            state["green"].set(rgb[1])
            state["blue"].set(rgb[2])
            state["tolerance"].set(DEFAULT_TOLERANCE)
        finally:
            state["loading_preset"] = False
        update_swatch()

    def close_controls():
        state["running"] = False
        root.withdraw()

    root.protocol("WM_DELETE_WINDOW", close_controls)
    padding = {"padx": 16, "pady": 5}
    tk.Label(
        root,
        text="Choose the cloak color",
        font=("Segoe UI", 15, "bold"),
    ).pack(anchor="w", **padding)
    state["status_label"] = tk.Label(
        root,
        textvariable=state["status"],
        wraplength=350,
        justify="left",
        anchor="w",
        font=("Segoe UI", 11, "bold"),
        background="#fcf3cf",
        foreground="#7d6608",
        relief="solid",
        padx=10,
        pady=12,
    )
    state["status_label"].pack(fill="x", **padding)
    tk.Label(
        root,
        text="Choose a preset, or adjust the RGB sliders to match your fabric.",
        wraplength=350,
        justify="left",
    ).pack(anchor="w", **padding)

    preset_box = tk.Frame(root)
    preset_box.pack(fill="x", **padding)
    tk.Label(preset_box, text="Color preset:").pack(side="left")
    from tkinter import ttk

    preset_menu = ttk.Combobox(
        preset_box,
        textvariable=state["preset"],
        values=PRESET_NAMES,
        state="readonly",
        width=25,
    )
    preset_menu.pack(side="right")
    preset_menu.bind("<<ComboboxSelected>>", apply_preset)

    swatch = tk.Label(
        root,
        text="",
        height=2,
        relief="sunken",
        font=("Segoe UI", 10, "bold"),
    )
    swatch.pack(fill="x", **padding)

    for label, variable in (
        ("Red (0-255)", state["red"]),
        ("Green (0-255)", state["green"]),
        ("Blue (0-255)", state["blue"]),
    ):
        tk.Scale(
            root,
            label=label,
            variable=variable,
            from_=0,
            to=255,
            orient="horizontal",
            command=use_custom_color,
            length=340,
        ).pack(fill="x", **padding)

    tk.Scale(
        root,
        label="Color tolerance (higher = match more shades)",
        variable=state["tolerance"],
        from_=10,
        to=140,
        orient="horizontal",
        command=use_custom_color,
        length=340,
    ).pack(fill="x", **padding)

    tk.Label(
        root,
        text="Click the video window before using keys:\n"
             "B recapture | F choose background | S save snapshot\n"
             "V show mask | Q quit",
        justify="left",
        relief="groove",
        padx=8,
        pady=8,
    ).pack(fill="x", **padding)

    update_swatch()
    root.update_idletasks()
    root.update()
    return state


def _get_cloak_mask(frame, preset_name, color_rgb, tolerance):
    """Return a binary mask for pixels near the selected RGB color(s).

    Presets and UI values are RGB, while OpenCV camera frames are BGR.
    Tolerance is applied independently to each channel, forming a color box
    rather than a perceptual color-distance threshold.
    """
    if preset_name in PRESETS_RGB:
        colors = PRESETS_RGB[preset_name]
    else:
        colors = (color_rgb,)

    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    for red, green, blue in colors:
        lower = np.array(
            (
                max(0, blue - tolerance),
                max(0, green - tolerance),
                max(0, red - tolerance),
            ),
            dtype=np.uint8,
        )
        upper = np.array(
            (
                min(255, blue + tolerance),
                min(255, green + tolerance),
                min(255, red + tolerance),
            ),
            dtype=np.uint8,
        )
        # OpenCV frames and inRange bounds use BGR channel order.
        mask = cv.bitwise_or(mask, cv.inRange(frame, lower, upper))
    return mask


def _capture_background(cap, frame_size):
    """Capture a mean background frame and estimate motion during capture.

    The returned motion score is the mean absolute difference between
    consecutive grayscale frames; it is a simple warning signal, not a
    camera-motion compensation algorithm.
    """
    background_sum = None
    frame_count = 0
    motion_scores = []
    previous_gray = None

    for _ in range(BACKGROUND_FRAME_COUNT):
        ret, frame = cap.read()
        if not ret:
            continue

        frame = cv.flip(frame, 1)
        if frame_size is not None and (frame.shape[1], frame.shape[0]) != frame_size:
            frame = cv.resize(frame, frame_size)

        gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
        if previous_gray is not None:
            motion_scores.append(float(cv.absdiff(gray, previous_gray).mean()))
        previous_gray = gray
        if background_sum is None:
            background_sum = np.zeros(frame.shape, dtype=np.float32)
        background_sum += frame
        frame_count += 1

    if background_sum is None:
        raise RuntimeError("The camera did not provide frames for background capture.")

    # Averaging reduces brief sensor noise but can blur objects that move.
    background = np.clip(background_sum / frame_count, 0, 255).astype(np.uint8)
    motion_score = float(np.mean(motion_scores)) if motion_scores else 0.0
    return background, motion_score


def _choose_background_file(root):
    """Open a file picker parented to the existing controls window."""
    return filedialog.askopenfilename(
        parent=root,
        title="Choose a replacement background",
        filetypes=(
            ("Image and video files", "*.bmp *.jpeg *.jpg *.png *.tif *.tiff *.avi *.m4v *.mkv *.mov *.mp4 *.wmv"),
            ("Image files", "*.bmp *.jpeg *.jpg *.png *.tif *.tiff"),
            ("Video files", "*.avi *.m4v *.mkv *.mov *.mp4 *.wmv"),
            ("All files", "*.*"),
        ),
    )


def _load_background(path):
    """Load an image or open a video and return its kind with its content."""
    if Path(path).suffix.lower() in VIDEO_EXTENSIONS:
        video = cv.VideoCapture(path)
        if not video.isOpened():
            video.release()
            raise RuntimeError(f"Could not open background video: {path}")
        return "video", video

    image = cv.imread(path)
    if image is None:
        raise RuntimeError(f"Could not read background image: {path}")
    return "image", image


def _read_video_background(video):
    """Read the next replacement-video frame, looping at the end."""
    ret, frame = video.read()
    if not ret:
        video.set(cv.CAP_PROP_POS_FRAMES, 0)
        ret, frame = video.read()
    if not ret:
        raise RuntimeError("Could not read a frame from the selected background video.")
    return frame


def _fit_background(background, frame_size):
    """Resize a replacement background to the camera frame dimensions."""
    if (background.shape[1], background.shape[0]) != frame_size:
        return cv.resize(background, frame_size, interpolation=cv.INTER_AREA)
    return background


def main():
    """Run camera capture, cloak masking, compositing, and keyboard controls."""
    cap = cv.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        print("Error: Could not open camera.")
        cap.release()
        return

    background_video = None
    show_mask = False
    controls = None

    try:
        time.sleep(2)
        controls = _create_control_panel()
        _set_control_status(
            controls,
            "Capturing the empty-room background now. Step out of view and keep the camera still...",
        )
        # Tkinter and OpenCV have separate event loops; status updates explicitly
        # process Tk events so the control panel remains responsive and visible.
        background, motion_score = _capture_background(cap, None)
        frame_size = (background.shape[1], background.shape[0])
        cv.namedWindow(OUTPUT_WINDOW, cv.WINDOW_NORMAL)

        background_kind = "camera"
        selected_background_kind = None
        selected_background = None
        kernel = np.ones((3, 3), dtype=np.uint8)
        if motion_score <= MOTION_WARNING_THRESHOLD:
            _set_control_status(
                controls,
                "Background captured successfully. Step into view and hold up your cloak.",
            )
        else:
            _set_control_status(
                controls,
                "Background captured, but movement was detected. Press B while the scene is still to recapture.",
            )

        while cap.isOpened() and controls["running"]:
            controls["root"].update()
            ret, frame = cap.read()
            if not ret:
                print("Error: Camera stopped providing frames.")
                break

            frame = cv.flip(frame, 1)
            if (frame.shape[1], frame.shape[0]) != frame_size:
                frame = cv.resize(frame, frame_size)

            preset_name = controls["preset"].get()
            color_rgb = (
                controls["red"].get(),
                controls["green"].get(),
                controls["blue"].get(),
            )
            tolerance = controls["tolerance"].get()
            cloak_mask = _get_cloak_mask(frame, preset_name, color_rgb, tolerance)
            # Opening removes small specks; dilation expands the detected cloak
            # region slightly to reduce uncovered fabric pixels.
            cloak_mask = cv.morphologyEx(cloak_mask, cv.MORPH_OPEN, kernel, iterations=2)
            cloak_mask = cv.dilate(cloak_mask, kernel, iterations=1)

            if background_kind == "camera":
                replacement = background
            elif selected_background_kind == "video":
                replacement = _read_video_background(background_video)
                replacement = _fit_background(replacement, frame_size)
            else:
                replacement = selected_background

            cloak_area = cv.bitwise_and(replacement, replacement, mask=cloak_mask)
            visible_area = cv.bitwise_and(frame, frame, mask=cv.bitwise_not(cloak_mask))
            final_output = cv.add(cloak_area, visible_area)
            cv.imshow(OUTPUT_WINDOW, final_output)
            if show_mask:
                cv.imshow("Cloak mask", cloak_mask)

            key = cv.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("v"):
                show_mask = not show_mask
                if not show_mask:
                    cv.destroyWindow("Cloak mask")
            elif key == ord("b"):
                _set_control_status(
                    controls,
                    "Capturing background. Step out of view and keep the camera still...",
                )
                cv.waitKey(1)
                background, motion_score = _capture_background(cap, frame_size)
                background_kind = "camera"
                if background_video is not None:
                    background_video.release()
                    background_video = None
                selected_background_kind = None
                selected_background = None
                if motion_score <= MOTION_WARNING_THRESHOLD:
                    _set_control_status(
                        controls,
                        "Background recaptured successfully. Step back into view.",
                    )
                else:
                    _set_control_status(
                        controls,
                        "Movement was detected during capture. Keep the scene still and press B to try again.",
                    )
            elif key == ord("f"):
                selected_path = _choose_background_file(controls["root"])
                if selected_path:
                    new_kind, new_background = _load_background(selected_path)
                    if background_video is not None:
                        background_video.release()
                        background_video = None
                    selected_background_kind = new_kind
                    selected_background = new_background
                    if new_kind == "video":
                        background_video = new_background
                    background_kind = "selected"
                    _set_control_status(
                        controls,
                        f"Using selected {new_kind} background: {Path(selected_path).name}",
                    )
            elif key == ord("s"):
                output_path = Path.cwd() / f"cloak_snapshot_{datetime.now():%Y%m%d_%H%M%S_%f}.png"
                if cv.imwrite(str(output_path), final_output):
                    _set_control_status(controls, f"Snapshot saved: {output_path.name}")
                else:
                    _set_control_status(controls, f"Could not save snapshot: {output_path.name}")
    finally:
        cap.release()
        if background_video is not None:
            background_video.release()
        cv.destroyAllWindows()
        if controls is not None:
            controls["root"].destroy()


if __name__ == "__main__":
    main()
