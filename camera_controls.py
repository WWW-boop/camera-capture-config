import cv2
import math
import os
from pathlib import Path
from time import perf_counter
from profiles import save_profile, load_profile, PAIRS, ANTI_FLICKER
from snapshots import DATASET_CLASSES, snapshot_folder


def change_value(cap, prop, value):
    accepted = cap.set(prop, value)
    actual = cap.get(prop)
    return actual, accepted and abs(actual - value) < 0.01


class CameraControls:
    def __init__(self, cap):
        import tkinter as tk
        from tkinter import ttk

        self.cap = cap
        self.root = tk.Tk()
        self.root.title('Camera tuning')
        self.root.protocol('WM_DELETE_WINDOW', self.root.withdraw)
        self.values = []
        self.requested = {}
        self.next_update = 0.0
        self.poll_index = 0
        self.category = tk.StringVar()
        self.snapshot_root = Path(__file__).resolve().parent / 'snapshots'
        self.save_requested = False
        self.save_tag = ''
        self.driver_requested = False
        self.resolution = tk.StringVar(value='1920x1080')
        self.fps_input = tk.StringVar(value='60')
        self.video_status = tk.StringVar(value='Waiting for frames')
        self.profile = tk.StringVar(value='1')
        self.old_tone = False
        self.anti_flicker = tk.StringVar()
        self.exposure_mode = tk.StringVar()
        self.status = tk.StringVar(value='Read-back values depend on the camera driver.')
        controls = [
            ('Exposure', cv2.CAP_PROP_EXPOSURE, 1, cv2.CAP_PROP_AUTO_EXPOSURE),
            ('Gain', cv2.CAP_PROP_GAIN, 1, None),
            ('Focus', cv2.CAP_PROP_FOCUS, 1, cv2.CAP_PROP_AUTOFOCUS),
            ('White balance', cv2.CAP_PROP_WB_TEMPERATURE, 100, cv2.CAP_PROP_AUTO_WB),
            ('Brightness', cv2.CAP_PROP_BRIGHTNESS, 1, None),
            ('Contrast', cv2.CAP_PROP_CONTRAST, 1, None),
            ('Saturation', cv2.CAP_PROP_SATURATION, 1, None),
            ('Sharpness', cv2.CAP_PROP_SHARPNESS, 1, None),
            ('Gamma', cv2.CAP_PROP_GAMMA, 1, None),
        ]
        for row, (name, prop, step, auto) in enumerate(controls):
            ttk.Label(self.root, text=name).grid(row=row, column=0, padx=8, pady=8)
            value = tk.StringVar()
            self.values.append((value, prop))
            ttk.Label(self.root, textvariable=value, width=26).grid(row=row, column=2)
            entry = ttk.Entry(self.root, width=8)
            entry.grid(row=row, column=7, padx=4)
            ttk.Button(self.root, text='Apply',
                       command=lambda p=prop, a=auto, e=entry: self.enter_value(p, a, e.get())).grid(row=row, column=8)
            for column, delta, label in [(1, -step, '-'), (3, step, '+')]:
                ttk.Button(self.root, text=label, width=4,
                           command=lambda p=prop, d=delta, a=auto: self.adjust(p, d, a)).grid(row=row, column=column)
            if auto is not None:
                for column, enabled in [(4, 1), (5, 0)]:
                    ttk.Button(self.root, text='Auto ON' if enabled else 'Auto OFF',
                               command=lambda p=auto, v=enabled: self.set_value(p, v)).grid(row=row, column=column, padx=4)
                auto_text = tk.StringVar()
                self.values.append((auto_text, auto))
                ttk.Label(self.root, textvariable=auto_text, width=24).grid(row=row, column=6)
        ttk.Label(self.root, text='Auto: current driver-reported value. +/- switches to manual.').grid(
            row=9, column=0, columnspan=9, padx=8, pady=4)
        ttk.Label(self.root, textvariable=self.status, wraplength=580).grid(
            row=10, column=0, columnspan=9, padx=8, pady=4)
        ttk.Label(self.root, text='Class / หมวดภาพ').grid(row=11, column=0, padx=8, pady=4)
        self.class_picker = ttk.Combobox(self.root, textvariable=self.category, width=55,
                                         postcommand=self.refresh_classes)
        self.class_picker.grid(row=11, column=1, columnspan=3)
        ttk.Button(self.root, text='Save image / บันทึกภาพ',
                   command=self.request_save).grid(row=11, column=4, columnspan=3, padx=8, pady=4)
        ttk.Button(self.root, text='Open folder / เปิดโฟลเดอร์',
                   command=self.open_class_folder).grid(row=11, column=7, columnspan=2)
        ttk.Label(self.root, text='Settings profile / แบบ').grid(row=12, column=0, padx=8, pady=4)
        profile_names = ['1', '2', '3', '4', 'Old']
        if (Path(__file__).parent / 'profile_MK2.json').is_file():
            profile_names.append('MK2')
        profile_names.append('real')
        ttk.Combobox(self.root, textvariable=self.profile, values=profile_names,
                     state='readonly', width=5).grid(row=12, column=1)
        ttk.Button(self.root, text='Save settings', command=self.save_settings).grid(row=12, column=2)
        ttk.Button(self.root, text='Load settings', command=self.load_settings).grid(row=12, column=3, columnspan=2)
        ttk.Button(self.root, text='Sync / อ่านจากกล้อง',
                   command=self.sync).grid(row=12, column=5, columnspan=2)
        ttk.Combobox(self.root, textvariable=self.resolution, state='readonly', width=13,
                     values=['640x480', '1280x720', '1920x1080']).grid(row=13, column=0, pady=4)
        ttk.Label(self.root, text='FPS').grid(row=13, column=1)
        ttk.Entry(self.root, textvariable=self.fps_input, width=8).grid(row=13, column=2)
        ttk.Button(self.root, text='Apply video', command=self.apply_video).grid(row=13, column=3, columnspan=2)
        ttk.Label(self.root, textvariable=self.video_status).grid(row=14, column=0, columnspan=9)
        ttk.Button(self.root, text='Before / ก่อน', command=lambda: self.request_save('before')).grid(row=15, column=0, pady=6)
        ttk.Button(self.root, text='After / หลัง', command=lambda: self.request_save('after')).grid(row=15, column=2)
        ttk.Button(self.root, text='Anti-flicker / Low light (driver)',
                   command=self.request_driver).grid(row=15, column=3, columnspan=4)
        ttk.Label(self.root, text='Anti-flicker (จดค่าจาก D)').grid(row=16, column=0, padx=8, pady=4)
        ttk.Combobox(self.root, textvariable=self.anti_flicker, values=ANTI_FLICKER,
                     state='readonly', width=8).grid(row=16, column=1)
        ttk.Label(self.root, text='Exposure mode (ยืนยันจาก D)').grid(row=16, column=2, columnspan=2)
        ttk.Combobox(self.root, textvariable=self.exposure_mode, values=('', 'Auto', 'Manual'),
                     state='readonly', width=8).grid(row=16, column=4)
        self.refresh()
        self.root.after(100, self.poll)

    def set_value(self, prop, value):
        accepted = self.cap.set(prop, value)
        actual = self.cap.get(prop)
        if accepted:
            self.requested[prop] = value
            for manual, auto in PAIRS:
                if prop == auto and value == 1:
                    self.requested.pop(manual, None)
        self.status.set(f'Requested {value:g}; read back {actual:g}. ' +
                        ('Command accepted; verify read-back and image.' if accepted else 'Driver rejected command.'))
        self.refresh()

    def enter_value(self, prop, auto, text):
        try:
            value = float(text)
            if not math.isfinite(value):
                raise ValueError()
        except ValueError:
            self.status.set('Enter a finite number.')
            return
        if auto is not None:
            if not self.cap.set(auto, 0):
                self.status.set('Cannot disable Auto. Use driver settings.')
                return
            self.requested[auto] = 0
        self.set_value(prop, value)

    def apply_video(self):
        try:
            width, height = map(int, self.resolution.get().split('x'))
            fps = float(self.fps_input.get())
            if (width, height) not in [(640, 480), (1280, 720), (1920, 1080)] or not 0 < fps <= 240:
                raise ValueError()
        except ValueError:
            self.status.set('Choose a listed resolution and FPS > 0, <= 240.')
            return
        failed = []
        for prop, value in [(3, width), (4, height), (5, fps)]:
            if not self.cap.set(prop, value):
                failed.append(prop)
        self.status.set(f'Video requested {width}x{height} @ {fps:g}. Rejected: {failed}. Check actual video below.')

    def request_driver(self):
        self.driver_requested = True

    def refresh_classes(self):
        existing = sorted(folder.name for folder in self.snapshot_root.glob('*')
                          if folder.is_dir() and not folder.is_symlink() and folder.name not in ('MA2', 'MB1', 'MI3'))
        self.class_picker['values'] = (*DATASET_CLASSES, *existing)

    def open_class_folder(self):
        try:
            folder = snapshot_folder(self.snapshot_root, self.category.get())
            if not folder.is_dir():
                raise FileNotFoundError(folder)
            os.startfile(folder)
        except FileNotFoundError:
            self.status.set('บันทึกภาพแรกของคลาสนี้ก่อนเปิดโฟลเดอร์')
        except (ValueError, OSError) as exc:
            self.status.set(f'Cannot open folder: {exc}')

    def request_save(self, tag=''):
        self.save_tag = tag
        self.save_requested = True

    def save_settings(self):
        try:
            self.refresh()
            path = Path(__file__).parent / f'profile_{self.profile.get()}.json'
            unknown = save_profile(path, self.cap, {}, self.category.get(),
                                   anti_flicker=self.anti_flicker.get(), exposure_mode=self.exposure_mode.get(),
                                   old_tone=self.profile.get() == 'Old')
            message = f'Saved profile {self.profile.get()} using camera read-back values.'
            if self.requested:
                message += ' ค่ารอยืนยันใช้ค่าที่อ่านกลับได้'
            if unknown:
                message += ' บางโหมด Auto อ่านไม่ได้ ให้ตรวจจาก D'
            if self.anti_flicker.get():
                message += f' | Anti-flicker {self.anti_flicker.get()} (บันทึกเป็นข้อมูลอ้างอิง)'
            self.status.set(message)
        except (OSError, ValueError, cv2.error) as exc:
            self.status.set(f'Could not save profile: {exc}')

    def load_settings(self):
        try:
            path = Path(__file__).parent / f'profile_{self.profile.get()}.json'
            category, requested, failed, anti_flicker, unknown, old_tone, report = load_profile(
                path, self.cap, include_driver_note=True)
            if self.profile.get() != 'real' or category:
                self.category.set(category)
            self.old_tone = old_tone
            self.anti_flicker.set(anti_flicker)
            self.exposure_mode.set('')
            self.requested = requested
            self.refresh()
            changed, unchanged, unconfirmed, has_tone_settings = report
            message = (f'Loaded profile {self.profile.get()} | '
                       f'เปลี่ยน {len(changed)} ค่า | ตรงอยู่แล้ว {len(unchanged)} ค่า')
            if unconfirmed:
                message += f' | อ่านกลับยังไม่ตรงหรืออ่านไม่ได้ {len(unconfirmed)} ค่า'
            if failed:
                message += f' | ไดรเวอร์ปฏิเสธ {len(failed)} ค่า'
            if old_tone:
                message += ' | เปิดโทนภาพ Old'
            elif not has_tone_settings:
                message += ' | โปรไฟล์นี้ไม่มี Brightness / Contrast / Gamma'
            if unknown:
                message += ' บางโหมด Auto ไม่มีค่าที่บันทึกยืนยัน ตรวจใน D'
            if anti_flicker:
                message += f' ตั้ง Anti-flicker {anti_flicker} ใน D'
            self.status.set(message)
        except (OSError, ValueError, cv2.error) as exc:
            self.status.set(f'Could not load profile: {exc}')

    def adjust(self, prop, delta, auto):
        if auto is not None:
            if not self.cap.set(auto, 0):
                self.status.set('Cannot disable Auto. Use D for driver settings.')
                return
            self.requested[auto] = 0
        self.set_value(prop, self.requested.get(prop, self.cap.get(prop)) + delta)

    def refresh(self, reset=False, values=None):
        if reset:
            self.requested.clear()
            self.exposure_mode.set('')
        for variable, prop in self.values if values is None else values:
            actual = self.cap.get(prop)
            # DirectShow returns CameraControl_Flags_Manual (2) for autofocus.
            if prop == cv2.CAP_PROP_AUTOFOCUS and actual == 2:
                actual = 0
            requested = self.requested.get(prop)
            if requested is not None and abs(actual - requested) < 0.01:
                self.requested.pop(prop)
                requested = None
            auto_prop = dict(PAIRS).get(prop)
            if prop in {auto for _, auto in PAIRS}:
                text = 'Auto ON' if actual == 1 else 'Auto OFF' if actual == 0 else 'Auto: อ่านสถานะไม่ได้'
            elif auto_prop is not None:
                mode = self.cap.get(auto_prop)
                if mode == 1:
                    text = ('Auto: ไม่ยืนยันค่าปัจจุบัน' if prop == cv2.CAP_PROP_EXPOSURE
                            else f'Auto: {actual:g}')
                elif mode == 0 or (auto_prop == cv2.CAP_PROP_AUTOFOCUS and mode == 2):
                    text = f'Read: {actual:g}'
                else:
                    text = ('Auto: ไม่รายงานค่าปัจจุบัน' if self.requested.get(auto_prop) == 1
                            else f'Read: {actual:g} (โหมดไม่ทราบ)')
            else:
                text = f'Read: {actual:g}'
            if requested is not None:
                text += (f' | สั่ง: {requested:g}' if prop in {auto for _, auto in PAIRS} and actual not in (0, 1)
                         else f' | รอยืนยัน: {requested:g}')
            if variable.get() != text:
                variable.set(text)

    def sync(self):
        self.refresh(reset=True)
        self.status.set('ใช้ค่าที่กล้องรายงานแล้ว และยกเลิกค่ารอยืนยัน ตรวจภาพประกอบด้วย')

    def poll(self):
        if self.root.state() == 'normal':
            self.refresh(values=[self.values[self.poll_index]])
            self.poll_index = (self.poll_index + 1) % len(self.values)
        self.root.after(100, self.poll)

    def update(self):
        now = perf_counter()
        if now >= self.next_update:
            self.root.update()
            self.next_update = perf_counter() + 0.03

    def close(self):
        self.root.destroy()
