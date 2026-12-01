# Camera Capture Config

A Windows camera tool for collecting image datasets. Preview and tune a camera through OpenCV and DirectShow, then save the region inside the green frame.

## Requirements

- Windows and a built-in or USB camera with a working driver.
- Python 3 with Tkinter, which is normally included with the Windows Python installer.

## Install and run

Open PowerShell and run:

```powershell
git clone https://github.com/WWW-boop/camera-capture-config.git
cd camera-capture-config
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe camera_test.py
```

If you use the Python Launcher, run `py -m venv .venv` to create the virtual environment. By default, the program opens camera **0** through DirectShow and requests **1920 × 1080 at 60 FPS**. Check the preview title bar for the actual resolution and measured preview FPS.

If the wrong camera opens, close the program and try `--camera 1`. If the preview stutters, try `--fps 30`. This example applies both options:

```powershell
.\.venv\Scripts\python.exe camera_test.py --camera 1 --fps 30
```

## Capture an image

1. Position the subject inside the green frame in the preview.
2. Select an existing class or type a new one in the **Class** field in **Camera tuning**.
3. Click **Save image**, or focus the preview window and press **S**.
4. The program saves a **900 × 850 PNG** in `snapshots/<class>/`. Select **Open folder** to view the saved images for that class.

| Preview shortcut | Action |
| --- | --- |
| **1**, **2**, **3** | Request 640 × 480, 1280 × 720, or 1920 × 1080, respectively. |
| **T** | Show the Camera tuning window. |
| **D** | Open camera driver settings when supported. |
| **Q** or **Esc** | Close the program. |

## Camera profiles

Choose a profile under **Settings profile** and click **Load settings**. **real** requests auto exposure, autofocus, and auto white balance. **Old** applies a tone calibrated to the reference camera setup. Check the preview and the values reported by the driver after loading, since camera support varies.

To save your adjustments, select a slot and click **Save settings**. Some profiles also restore a saved class, so check the **Class** field before capturing. Captured images stay in the local `snapshots` folder, which Git ignores.
