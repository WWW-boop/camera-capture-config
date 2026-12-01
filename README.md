# Camera Capture Config

โปรแกรมถ่ายภาพบน Windows สำหรับเก็บชุดข้อมูล Image Processing ใช้ OpenCV แสดงภาพจากกล้อง ปรับค่ากล้องผ่าน DirectShow และบันทึกภาพเฉพาะพื้นที่ในกรอบสีเขียว

## สิ่งที่ต้องมี

- Windows, กล้อง USB หรือกล้องในเครื่อง และไดรเวอร์กล้อง
- Python 3 พร้อม Tkinter ซึ่งมากับตัวติดตั้ง Python สำหรับ Windows โดยทั่วไป

## ติดตั้งและเปิดโปรแกรม

เปิด PowerShell แล้วรัน

```powershell
git clone https://github.com/WWW-boop/camera-capture-config.git
cd camera-capture-config
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe camera_test.py
```

หากเครื่องใช้คำสั่ง Python Launcher ให้ใช้ `py -m venv .venv` ตอนสร้าง virtual environment โปรแกรมเปิดกล้องหมายเลข **0** ด้วย DirectShow และขอ **1920 × 1080 ที่ 60 FPS** ดูค่าจริงที่แถบชื่อหน้าพรีวิว

ถ้าเปิดผิดกล้อง ให้ปิดโปรแกรมแล้วลองเปิดหมายเลข **1** ถ้าภาพสะดุด ให้ลองขอ **30 FPS** ด้วย

```powershell
.\.venv\Scripts\python.exe camera_test.py --camera 1 --fps 30
```

## ถ่ายและบันทึกภาพ

1. จัดวัตถุให้อยู่ในกรอบสีเขียวในหน้าพรีวิว
2. เลือกหรือพิมพ์ชื่อใน **Class / หมวดภาพ** ที่หน้าต่าง **Camera tuning**
3. กด **Save image** หรือคลิกหน้าพรีวิวแล้วกด **S**
4. ภาพจะถูกบันทึกเป็น **PNG 900 × 850** ใน `snapshots/<หมวดภาพ>/` กด **Open folder** เพื่อเปิดโฟลเดอร์ของหมวดที่เลือก

| ปุ่มในพรีวิว | การทำงาน |
|---|---|
| **1**, **2**, **3** | ขอความละเอียด 640 × 480, 1280 × 720 หรือ 1920 × 1080 ตามลำดับ |
| **T** | เปิดหน้าต่าง Camera tuning |
| **D** | เปิดหน้าตั้งค่าของไดรเวอร์ ถ้ากล้องรองรับ |
| **Q** หรือ **Esc** | ปิดโปรแกรม |

## ใช้โปรไฟล์กล้อง

เลือกโปรไฟล์ใน **Settings profile** แล้วกด **Load settings** โปรไฟล์ **real** ขอเปิด Auto Exposure, Autofocus และ Auto White Balance ส่วน **Old** ใช้โทนภาพสำหรับชุดกล้องอ้างอิง ตรวจค่าที่กล้องอ่านกลับและดูภาพหลังโหลด เพราะค่าที่รองรับขึ้นกับไดรเวอร์

เมื่อปรับค่าเสร็จ กด **Save settings** เพื่อบันทึกลงช่องที่เลือก ควรเลือกหมวดภาพอีกครั้งก่อนถ่าย เพราะบางโปรไฟล์มีหมวดภาพที่บันทึกไว้ โฟลเดอร์ภาพ **snapshots** อยู่ในเครื่องและถูกกันออกจาก Git
