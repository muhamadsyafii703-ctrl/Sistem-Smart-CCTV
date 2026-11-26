# AI Vehicle Monitor

Prototype akademik untuk mendeteksi, mengklasifikasi, dan menghitung mobil, motor, bus, dan truk dari stream CCTV menggunakan YOLO + OpenCV, dengan dashboard Flask dan database SQLite.

## 1. Persiapan
- Python 3.10 atau 3.11 disarankan untuk memulai.
- CCTV dan komputer harus berada di jaringan yang dapat saling mengakses.
- Pastikan Anda memiliki izin untuk mengakses stream CCTV.

## 2. Instalasi (Windows PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```
Jika PowerShell menolak aktivasi, jalankan perintah berikut pada terminal Command Prompt:
```bat
.venv\Scripts\activate.bat
```

## 3. Konfigurasi sumber CCTV
Salin `.env.example` menjadi `.env` sebagai catatan konfigurasi, lalu edit URL CCTV Anda. Untuk aplikasi ini, variabel lingkungan harus diatur di terminal sebelum menjalankan program.

PowerShell:
```powershell
$env:CCTV_URL="rtsp://USERNAME:PASSWORD@192.168.1.100:554/stream-path"
$env:YOLO_MODEL="yolo11n.pt"
$env:COUNT_LINE_RATIO="0.55"
python app.py
```

Untuk menguji dengan webcam terlebih dahulu:
```powershell
$env:CCTV_URL="0"
python app.py
```

Untuk Command Prompt (CMD):
```bat
set CCTV_URL=rtsp://USERNAME:PASSWORD@192.168.1.100:554/stream-path
set YOLO_MODEL=yolo11n.pt
set COUNT_LINE_RATIO=0.55
python app.py
```

`stream-path` di atas hanya contoh placeholder. Periksa dokumentasi kamera atau NVR Anda untuk path stream yang benar. Jangan membagikan URL yang berisi username/password.

## 4. Menjalankan dashboard
Buka browser ke:
http://127.0.0.1:5000

Pada proses pertama, Ultralytics dapat mengunduh model YOLO jika belum tersedia, jadi internet diperlukan. Setelah model tersedia, kebutuhan internet bergantung pada stream dan konfigurasi jaringan.

## 5. Struktur proyek
```text
ai_vehicle_counter/
├── app.py
├── requirements.txt
├── .env.example
├── vehicles.db          # dibuat otomatis
├── templates/
│   └── index.html
└── static/
    ├── app.js
    └── style.css
```

## 6. Cara penghitungan
- Program membuat garis horizontal pada 55% tinggi frame.
- Kendaraan dihitung ketika titik tengahnya melintasi garis.
- Event disimpan ke SQLite.
- Dashboard mengambil statistik melalui `/api/stats`.
- Video dipancarkan sebagai MJPEG melalui `/video_feed`.

## 7. Pengujian
1. Mulai dengan webcam atau video uji yang diarahkan melalui konfigurasi yang sesuai.
2. Pastikan bounding box dan label kendaraan muncul.
3. Gerakkan kendaraan melintasi garis virtual.
4. Pastikan statistik sesi bertambah satu dan riwayat muncul.
5. Hentikan lalu jalankan lagi; total database tetap tersimpan.
6. Putuskan stream sementara untuk memastikan status koneksi berubah.

## 8. Batasan prototipe
- Garis menghitung lintasan naik/turun pada gambar, bukan arah geografis sebenarnya.
- ID tracker bisa berubah saat kendaraan tertutup atau koneksi terputus, sehingga hitungan dapat meleset.
- Database saat ini menyimpan total kumulatif tanpa filter tanggal.
- Model COCO umum belum tentu akurat untuk semua sudut CCTV, malam hari, hujan, atau kamera yang tinggi.
- Jika CCTV menggunakan codec/protokol yang tidak didukung build OpenCV, gunakan FFmpeg/GStreamer atau stream alternatif yang didukung.

## 9. Catatan lisensi
Periksa lisensi Ultralytics dan semua komponen sebelum distribusi atau penggunaan komersial. Proyek ini adalah contoh pendidikan, bukan sistem keselamatan lalu lintas tersertifikasi.
