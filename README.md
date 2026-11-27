# ChromaCloak

A real-time, webcam-based invisibility-cloak effect built with Python, OpenCV, and NumPy. The application detects a selected fabric color and replaces those pixels with a captured camera background or a user-selected image/video.

## Features

- Real-time webcam processing.
- Color presets for green, pink, blue, red, and the original green-and-pink combination.
- Custom RGB color selection with adjustable per-channel tolerance.
- Background capture and recapture, with a basic warning when the scene changes during capture.
- Replacement backgrounds from an image or looping video.
- Optional mask preview for inspecting color detection.
- Snapshot saving.
- Separate Tkinter controls window; the video output is kept free of instructional text.

## Requirements

- Python 3.9 or later recommended.
- A webcam.
- A desktop session that supports OpenCV windows and Tkinter.
- Python packages:
  - `opencv-python`
  - `numpy`
- Tkinter, usually included with the standard Python installation. Some Linux distributions package it separately.

This project currently has no dependency lockfile or automated test suite.

## Setup

Open a terminal in the project directory, then install the Python dependencies:

```powershell
python -m pip install opencv-python numpy
```

Run the application:

```powershell
python main.py
```

On Windows, if `python` is not recognized, try:

```powershell
py main.py
```

The application opens the default camera (`CAMERA_INDEX = 0`). If you have multiple cameras, change `CAMERA_INDEX` near the top of `main.py` to the appropriate device index.

## Using the application

### 1. Capture the camera background

After startup, the app waits briefly and attempts to collect up to 20 frames for the background. Step out of the camera view and keep the camera and scene still. The **Cloak Controls** window shows the capture status and tells you when it is ready.

Keep the camera in the same position after capture. The replacement is based on the captured scene, so camera movement can make the effect look incorrect.

### 2. Choose and tune the cloak color

In **Cloak Controls**:

- Choose **Green**, **Pink**, **Blue**, **Red**, or **Original (green + pink)** from **Color preset**.
- If none matches your fabric, adjust the **Red**, **Green**, and **Blue** sliders. Adjusting a slider selects **Custom RGB**.
- Increase **Color tolerance** to include more shades around the selected color. Decrease it if similarly colored objects elsewhere in the scene are also detected.

The mask preview is a separate window. Use it to see which pixels the color detector currently selects.

### 3. Keyboard controls

Click the **Invisibility Cloak** video window before using these keys:

| Key | Action |
| --- | --- |
| `B` | Capture the camera background again. Step out of view and keep the scene still. |
| `F` | Choose an image or video file as the replacement background. |
| `S` | Save the current composited frame as a PNG snapshot. |
| `V` | Show or hide the detected-color mask. |
| `Q` | Quit the application. |

Snapshots are written to the current working directory with a name like `cloak_snapshot_20261127_142800_123456.png`.

Pressing `B` returns the app to using the camera-captured background, even if a replacement image or video was previously selected.

## How it works

1. OpenCV reads frames from the webcam and flips them horizontally.
2. The selected RGB preset or custom color and tolerance define lower and upper color bounds. These bounds are reordered to BGR because OpenCV camera frames use BGR channel order.
3. `cv.inRange` creates a binary mask of pixels within the color bounds. For the original green-and-pink preset, the individual masks are combined.
4. Morphological opening removes some small mask specks, and dilation expands detected regions slightly.
5. The mask selects pixels from the replacement background; its inverse selects pixels from the live camera frame.
6. OpenCV combines those two regions and displays the result.

Background capture averages the frames successfully read during capture. It also calculates the average difference between consecutive grayscale frames as a simple motion warning. This is not a camera stabilization or motion compensation system.

## Project structure

```text
.
├── main.py       # Application, UI, camera capture, segmentation, and compositing
└── README.md     # Setup, usage, design notes, and troubleshooting
```

## Troubleshooting

### Camera does not open

- Close other applications that might be using the camera.
- Check that the operating system grants Python access to the camera.
- Try a different `CAMERA_INDEX` in `main.py`.

### The cloak is not being replaced

- Select the closest color preset, then tune the RGB sliders.
- Increase tolerance if the fabric has shadows or different shades.
- Press `V` to inspect the mask. White areas are selected for replacement.
- Improve lighting and avoid strong color casts where possible.

### Unrelated objects are being replaced

- Lower the color tolerance.
- Choose a more accurate custom RGB color.
- Keep other objects of the selected color out of the camera view.

### The captured background looks wrong

- Press `B`, step out of view, and keep the camera still while it captures.
- Avoid moving the camera or changing the scene after capture.
- Treat the motion warning as a rough indicator only; lighting changes can also affect it.

### The file picker or windows do not appear

- Run the app from a desktop session rather than a headless terminal or service.
- Ensure the Python installation includes Tkinter.

## Limitations

- Segmentation is based on color thresholds, not semantic understanding. It may also select other objects with similar colors.
- Per-channel RGB tolerance forms a simple box around the selected color; it is not a perceptual color-distance metric and may behave differently under changing light.
- The camera should remain stationary after background capture. The app does not estimate or compensate for camera movement.
- The motion warning is a basic frame-difference heuristic, not a robust stability detector.
- Morphology can remove small valid regions or expand the mask beyond the fabric.
- The background video is resized to the camera frame dimensions and loops when it reaches the end.
- Performance depends on the camera, frame size, and computer.

## Privacy

Camera frames are processed locally by this application. The code does not upload frames or snapshots to a remote service.