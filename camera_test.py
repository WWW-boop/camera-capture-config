"""Local webcam preview. No recording unless S is pressed."""
import argparse
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
from camera_controls import CameraControls
from snapshots import dataset_image_count, save_snapshot

MODES = {ord('1'): (640, 480), ord('2'): (1280, 720), ord('3'): (1920, 1080)}
WINDOW = 'Camera test'
SNAPSHOT_SIZE = (900, 850)
# shortcut: calibrated on the LRCP camera with Old's 4100 K settings and the reference image.
OLD_TONE_CURVES = (
    ((0, 0), (50, 0), (55, 10), (60, 42), (75, 87), (100, 134),
     (125, 174), (140, 193), (255, 255)),  # Blue
    ((0, 0), (30, 2), (46, 3), (50, 6), (55, 12), (60, 32), (70, 65),
     (90, 104), (110, 148), (140, 202), (160, 232), (255, 255)),  # Green
    ((0, 0), (18, 0), (24, 4), (30, 20), (40, 68), (55, 106),
     (70, 128), (100, 200), (125, 237), (255, 255)),  # Red
)
OLD_TONE_LUT = np.stack(
    [np.interp(np.arange(256), *zip(*curve)) for curve in OLD_TONE_CURVES], axis=-1
).round().astype(np.uint8).reshape(1, 256, 3)


def apply_old_tone(frame):
    toned = cv2.LUT(frame, OLD_TONE_LUT)
    gray = cv2.cvtColor(toned, cv2.COLOR_BGR2GRAY)
    return cv2.addWeighted(toned, 0.78, cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), 0.22, 0)


def find_cameras(backend):
    available = []
    # shortcut: scan indexes 0-5; use --camera for devices beyond this range.
    for index in range(6):
        cap = cv2.VideoCapture(index, backend)
        try:
            if cap.isOpened():
                ok, frame = cap.read()
                if ok and frame is not None:
                    available.append(index)
        finally:
            cap.release()
    return available


def select_camera(backend):
    print('Searching cameras 0-5...')
    available = find_cameras(backend)
    if not available:
        raise RuntimeError('No camera found. Close other camera apps or try --backend msmf.')
    print(f'Available camera indexes: {available}')
    window = 'Select camera: N next / Enter select / Esc cancel'
    cv2.namedWindow(window, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window, 800, 600)
    position = 0
    cap = None
    try:
        while True:
            index = available[position]
            if cap is None:
                cap = cv2.VideoCapture(index, backend)
            ok, frame = cap.read()
            if not ok or frame is None:
                raise RuntimeError(f'Cannot preview camera {index}. Try --camera with another index.')
            cv2.putText(frame, f'Camera {index} | N next | Enter select | Esc cancel',
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
            cv2.putText(frame, f'Camera {index} | N next | Enter select | Esc cancel',
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 1)
            cv2.imshow(window, frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (10, 13):
                return index
            if key in (27, ord('q')) or cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1:
                return None
            if key in (ord('n'), ord('N')):
                cap.release()
                cap = None
                position = (position ) % len(available)
    finally:
        if cap is not None:
            cap.release()
        cv2.destroyWindow(window)


def open_camera(index, backend, size, fps, codec):
    cap = cv2.VideoCapture(index, backend)
    try:
        if not cap.isOpened():
            raise RuntimeError(f'Cannot open camera {index}. Try --camera 1 or --backend msmf.')
        settings = [(cv2.CAP_PROP_FRAME_WIDTH, size[0]),
                    (cv2.CAP_PROP_FRAME_HEIGHT, size[1]),
                    (cv2.CAP_PROP_FPS, fps)]
        if codec != 'default':
            settings.insert(0, (cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*codec)))
        for prop, value in settings:
            if not cap.set(prop, value):
                print(f'Warning: driver did not accept property {prop} = {value}')
        print(f'Requested {size[0]}x{size[1]} @ {fps} FPS; backend {cap.getBackendName()}')
        print(f'Driver-reported FPS: {cap.get(cv2.CAP_PROP_FPS):.1f}')
        return cap
    except Exception:
        cap.release()
        raise


def paper_bounds(width, height):
    # shortcut: calibrated to the reference photo; recalibrate if the camera or tray moves.
    scale = min(width / 1920, height / 1080)
    crop_width = max(1, round(SNAPSHOT_SIZE[0] * scale))
    crop_height = max(1, round(SNAPSHOT_SIZE[1] * scale))
    left = round(width * 1030 / 1920 - crop_width / 2)
    top = round(height * 528 / 1080 - crop_height / 2)
    return left, top, left + crop_width, top + crop_height


def fit_preview(frame, width, height):
    longest_edge = max(width, height)
    if longest_edge > 960:
        # Let the window scale the preview without processing a full-size canvas per frame.
        width = max(1, round(width * 960 / longest_edge))
        height = max(1, round(height * 960 / longest_edge))
    frame_height, frame_width = frame.shape[:2]
    scale = min(width / frame_width, height / frame_height)
    image_width = max(1, round(frame_width * scale))
    image_height = max(1, round(frame_height * scale))
    image = cv2.resize(frame, (image_width, image_height), interpolation=cv2.INTER_LINEAR)
    left, top, right, bottom = paper_bounds(frame_width, frame_height)
    x1, x2 = (round(x * image_width / frame_width) for x in (left, right))
    y1, y2 = (round(y * image_height / frame_height) for y in (top, bottom))
    cv2.rectangle(image, (x1, y1), (max(x1, x2 - 1), max(y1, y2 - 1)), (0, 255, 0), 1)
    center = (image_width // 2, image_height // 2)
    cv2.drawMarker(image, center, (0, 0, 0), cv2.MARKER_CROSS, 24, 3)
    cv2.drawMarker(image, center, (0, 255, 255), cv2.MARKER_CROSS, 24, 1)
    if (image_width, image_height) == (width, height):
        return image
    left = (width - image_width) // 2
    top = (height - image_height) // 2
    return cv2.copyMakeBorder(image, top, height - image_height - top,
                              left, width - image_width - left, cv2.BORDER_CONSTANT, value=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--camera', type=int, default=0, help='Camera index (default: 0)')
    parser.add_argument('--category', default='', help='Snapshot category; editable in Camera tuning')
    parser.add_argument('--backend', choices=['dshow', 'msmf'], default='dshow')
    parser.add_argument('--fps', type=int, default=60)
    parser.add_argument('--codec', choices=['default', 'MJPG', 'YUY2'], default='default')
    args = parser.parse_args()
    if (args.camera is not None and args.camera < 0) or args.fps <= 0:
        parser.error('Camera must be >= 0 and FPS must be > 0.')
    backend = cv2.CAP_DSHOW if args.backend == 'dshow' else cv2.CAP_MSMF
    size = MODES[ord('3')]
    cap = None
    controls = None
    try:
        if args.camera is None:
            args.camera = select_camera(backend)
            if args.camera is None:
                return
        cap = open_camera(args.camera, backend, size, args.fps, args.codec)
        if backend == cv2.CAP_DSHOW:
            controls = CameraControls(cap)
            controls.category.set(args.category)
        else:
            print('Quick tuning requires --backend dshow.')
        cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL | cv2.WINDOW_FREERATIO)
        cv2.resizeWindow(WINDOW, 960, 540)
        start, count, read_total = perf_counter(), 0, 0.0
        measured_fps, read_ms = 0.0, 0.0
        print('1: VGA | 2: 720p | 3: 1080p | T: tuning | D: driver settings (DirectShow) | S: snapshot | Q/Esc: quit')
        while True:
            if controls is not None:
                controls.update()
            before = perf_counter()
            ok, frame = cap.read()
            read_total += perf_counter() - before
            if not ok or frame is None:
                raise RuntimeError('No frame received. Close other camera apps or try another backend/codec.')
            if controls is not None and controls.old_tone:
                frame = apply_old_tone(frame)
            count += 1
            elapsed = perf_counter() - start
            if elapsed >= 1:
                measured_fps, read_ms = count / elapsed, read_total * 1000 / count
                cv2.setWindowTitle(WINDOW, f'{WINDOW} | {frame.shape[1]}x{frame.shape[0]} | '
                                           f'{measured_fps:.1f} FPS | read {read_ms:.1f} ms')
                if controls is not None:
                    controls.video_status.set(f'Actual {frame.shape[1]}x{frame.shape[0]} | Measured {measured_fps:.1f} FPS | Driver {cap.get(cv2.CAP_PROP_FPS):g} FPS')
                print(f'Actual {frame.shape[1]}x{frame.shape[0]} | preview {measured_fps:.1f} FPS | read {read_ms:.1f} ms')
                start, count, read_total = perf_counter(), 0, 0.0
            _, _, width, height = cv2.getWindowImageRect(WINDOW)
            if width > 0 and height > 0:
                cv2.imshow(WINDOW, fit_preview(frame, width, height))
            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord('q')) or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                break
            if key in MODES:
                cap.release()
                size = MODES[key]
                cap = open_camera(args.camera, backend, size, args.fps, args.codec)
                if controls is not None:
                    controls.cap = cap
                    controls.refresh(reset=True)
                start, count, read_total = perf_counter(), 0, 0.0
                measured_fps, read_ms = 0.0, 0.0
            elif key == ord('d') or (controls is not None and controls.driver_requested):
                if controls is not None:
                    controls.driver_requested = False
                print('Opening driver settings (DirectShow only; driver support required).')
                cap.set(cv2.CAP_PROP_SETTINGS, 1)
                if controls is not None:
                    controls.refresh(reset=True)
                start, count, read_total = perf_counter(), 0, 0.0
                measured_fps, read_ms = 0.0, 0.0
            elif key == ord('t') and controls is not None:
                controls.root.deiconify()
                controls.root.lift()
                controls.refresh()
            if key == ord('s') or (controls is not None and controls.save_requested):
                category = controls.category.get() if controls is not None else args.category
                if controls is not None:
                    controls.save_requested = False
                try:
                    tag = controls.save_tag if controls is not None else ''
                    left, top, right, bottom = paper_bounds(frame.shape[1], frame.shape[0])
                    snapshot = frame[top:bottom, left:right]
                    if snapshot.shape[1::-1] != SNAPSHOT_SIZE:
                        interpolation = cv2.INTER_AREA if snapshot.shape[1] > SNAPSHOT_SIZE[0] else cv2.INTER_LINEAR
                        snapshot = cv2.resize(snapshot, SNAPSHOT_SIZE, interpolation=interpolation)
                    target = save_snapshot(snapshot, Path(__file__).resolve().parent / 'snapshots', category, tag)
                    if controls is not None:
                        controls.save_tag = ''
                    message = f'Saved {target}'
                except (ValueError, OSError, RuntimeError, cv2.error) as exc:
                    message = f'Not saved: {exc}'
                else:
                    try:
                        count_in_class = dataset_image_count(target.parent)
                    except OSError:
                        message += ' | Class count unavailable'
                    else:
                        message += f' | {target.parent.name}: {count_in_class} dataset images'
                print(message)
                if controls is not None:
                    controls.status.set(message)
    finally:
        if controls is not None:
            controls.close()
        if cap is not None:
            cap.release()
        cv2.destroyAllWindows()


if __name__ == '__main__':
    try:
        main()
    except (RuntimeError, cv2.error) as exc:
        raise SystemExit(str(exc)) from exc
