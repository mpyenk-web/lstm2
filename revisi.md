REVISI PROJECT YANG SUDAH ADA — JANGAN BUILD DARI NOL

Saya sudah melihat hasil implementasi Website 2 saat ini.

Saya ingin Anda melakukan REVIEW + REFACTOR terhadap project yang sudah ada.

JANGAN membuat project baru.
JANGAN menghapus architecture yang sudah bekerja.
JANGAN mengganti database.
JANGAN membuat ulang frontend dari awal.

Fokus revisi:
1. Automatic dosing benar-benar otomatis.
2. LSTM tidak menjadi blocker untuk dosing.
3. Notification lebih smooth dan tidak berkedip/keluar-masuk.
4. UI lebih fokus pada monitoring + automatic dosing.
5. Website siap nanti langsung dihubungkan ke MySQL Zeabur real-time.
6. Mode sekarang tetap dapat digunakan sebagai simulasi/testing lokal.

====================================================
A. TUJUAN UTAMA PROJECT
====================================================

Tujuan Website 2:

REAL SENSOR DATA
→ QUALITY CHECK
→ LSTM PREDICTION
→ DOSING DECISION
→ AUTOMATIC DOSING SIMULATION
→ NOTIFICATION
→ HISTORY

User TIDAK boleh harus menekan tombol untuk menjalankan dosing.

User TIDAK boleh harus menekan tombol setiap kali ada data sensor baru.

Training LSTM juga bukan proses manual setiap kali ada data baru.

====================================================
B. PERAN LSTM
====================================================

LSTM adalah predictive layer.

LSTM bertugas:

historical sensor data
→ sequence
→ LSTM
→ predicted pH
→ predicted TDS

LSTM BUKAN controller dosing secara langsung.

LSTM juga BUKAN syarat agar real-time quality engine bekerja.

Jika LSTM belum tersedia:

REAL-TIME QUALITY ENGINE harus tetap aktif.

Jika LSTM gagal:

AUTOMATIC DOSING berdasarkan DATA AKTUAL tetap dapat bekerja.

====================================================
C. LOGIKA AUTOMATIC DOSING
====================================================

Gunakan dua sumber keputusan:

1. ACTUAL SENSOR
2. LSTM PREDICTION jika model tersedia

STANDARD:

pH 6.5–8.5
TDS <300 mg/L

REAL-TIME QUALITY RULE:

IF pH < 6.5:
    NOT STANDARD
    DOSING REQUIRED

IF pH > 8.5:
    NOT STANDARD
    DOSING REQUIRED

IF TDS >= 300:
    NOT STANDARD
    DOSING REQUIRED

IF:
6.5 <= pH <= 8.5
AND
TDS < 300

THEN:
STANDARD
NO DOSING


====================================================
D. PREDICTIVE DOSING
====================================================

Jika kondisi aktual masih standard tetapi LSTM memprediksi kondisi akan keluar standard:

CURRENT:
STANDARD

PREDICTION:
NOT STANDARD

maka tampilkan:

PREDICTIVE WARNING

dan:

PREDICTIVE DOSING REQUIRED

Jika project simulation rule memang mengaktifkan dosing pada predictive warning, buat:

DOSING SIMULATION

Tetapi label trigger harus:

LSTM PREDICTION

Jika actual sudah tidak standard:

trigger:

ACTUAL SENSOR

Actual violation harus memiliki prioritas lebih tinggi daripada prediction.

====================================================
E. AUTOMATIC DOSING SIMULATION
====================================================

Dosing hanya SIMULASI.

Tidak boleh:

- mengontrol ESP32
- mengontrol relay
- mengontrol pompa
- mengirim command ke hardware

Gunakan:

DOSING REQUIRED
DOSING SIMULATED
NO DOSING

Chemical, dose, dan duration hanyalah parameter simulasi.

Jangan mengarang klaim kimia nyata.

Tambahkan disclaimer kecil:

SIMULATION ONLY — NO REAL HARDWARE CONTROL

Jangan jadikan disclaimer ini sebagai isi utama dosing card.

====================================================
F. PERBAIKI AUTOMATIC DOSING CARD
====================================================

Tampilan sekarang:

Automatic Dosing Simulation
Model belum tersedia
SIMULASI DOSING — BUKAN KONTROL POMPA AKTUAL

Ini harus diubah.

Jangan tampilkan "Model belum tersedia" sebagai alasan utama dosing tidak bekerja.

Gunakan:

AUTOMATIC DOSING

STATUS:
NO DOSING

atau:

STATUS:
DOSING REQUIRED

atau:

STATUS:
DOSING SIMULATED

Jika required:

Reason:
TDS exceeds standard

Trigger:
ACTUAL SENSOR

atau:

Trigger:
LSTM PREDICTION

Simulated Chemical:
PAC / KAPORIT

Simulated Dose:
XX mL

Simulated Duration:
XX sec

Di bagian bawah card:

SIMULATION ONLY
NO REAL HARDWARE CONTROL

Jika LSTM belum tersedia tetapi kondisi aktual buruk, card tetap harus menampilkan:

DOSING REQUIRED

====================================================
G. TRAIN LSTM
====================================================

Jangan menempatkan:

TRAIN LSTM

sebagai action utama dashboard.

Training adalah:

initial training
atau
retraining model

Setelah model tersedia:

READY

Data baru tidak memerlukan training ulang.

User tidak perlu klik Train untuk menjalankan automatic dosing.

Jika tombol training masih dipertahankan, ubah menjadi:

RETRAIN MODEL

dan letakkan di:

Model Management / Settings

atau bagian kecil pada halaman LSTM.

Dashboard utama harus fokus pada:

Water Quality
Prediction
Automatic Dosing
Notification

====================================================
H. HAPUS FITUR SIMULATOR ESP32 DARI HEADER
====================================================

Header sekarang menampilkan:

SIMULATOR_ESP32 OFFLINE
Simulator Status: STOPPED

Saya tidak ingin simulator ESP32 menjadi fitur utama.

Hapus dari header utama.

Ganti menjadi:

DEVICE STATUS

ONLINE
atau
OFFLINE

Status device harus berasal dari timestamp sensor:

created_at

Gunakan threshold 90 detik sesuai Website 1.

Jika data terbaru lebih dari 90 detik:

DEVICE OFFLINE

Tampilkan:

Last Sensor Update:
17:45:46
5h 20m ago

Jika real-time sudah terhubung dan data baru masuk:

DEVICE ONLINE

====================================================
I. PERBAIKI NOTIFICATION
====================================================

Notification saat ini tidak smooth dan sering keluar-masuk cepat.

Ini harus diperbaiki.

Jangan render notification baru setiap polling.

Notification harus memiliki:

notification_id
prediction_id / sensor_reading_id
type
timestamp
status
message

Gunakan state yang stabil.

Satu event dosing:

maksimal satu notification.

Ketika notification baru muncul:

animasi masuk hanya sekali.

Setelah itu:

notification tetap berada di panel notification.

Jangan:

mount
unmount
mount
unmount

setiap 5 detik.

Notification boleh hilang dari "active toast" setelah beberapa detik, tetapi harus tetap masuk ke:

Notification History / Notification Center.

Jika kondisi belum berubah:

JANGAN membuat notification baru.

Jika kondisi berubah dari:

NORMAL
→
DOSING REQUIRED

buat notification baru.

Jika tetap:

DOSING REQUIRED

jangan spam notification.

Jika berubah:

DOSING REQUIRED
→
NORMAL

buat notification:

Water quality returned to standard.

====================================================
J. NOTIFICATION UI
====================================================

Buat dua level:

1. Active alert/toast
2. Notification history/panel

Active alert:

⚠ AUTOMATIC DOSING REQUIRED

Reason:
Predicted TDS exceeds standard.

atau:

⚠ WATER QUALITY OUT OF STANDARD

Reason:
Current pH below 6.5.

Toast hanya muncul satu kali saat event baru.

Notification panel menyimpan histori.

====================================================
K. DASHBOARD INFORMATION
====================================================

Website 2 tetap harus menampilkan informasi utama Website 1.

Tetap tampilkan:

- pH
- TDS
- Temperature
- Turbidity
- Distance
- Water Level
- Water Volume
- Pump status jika tersedia
- Existing dosing information
- Device status
- Water status

Kemudian tambahan Website 2:

- Predicted pH
- Predicted TDS
- Prediction status
- Automatic dosing status
- Simulated dose
- Simulated duration
- Trigger reason
- Notifications
- Prediction history
- Dosing simulation history

Website 2 adalah:

WEBSITE 1 MONITORING
+
LSTM
+
AUTOMATIC DOSING SIMULATION
+
NOTIFICATION

====================================================
L. PRIORITAS UI
====================================================

Dashboard utama:

1. Current Water Quality
2. Water Status
3. Automatic Dosing
4. Notification
5. LSTM Prediction
6. Chart
7. History

Jangan membuat halaman utama terlalu fokus pada:

Train LSTM
Model architecture
Sequence length

Hal tersebut adalah informasi teknis tambahan.

====================================================
M. CURRENT DATA + PREDICTION
====================================================

Tampilkan side-by-side:

CURRENT:

pH
TDS

PREDICTION:

Predicted pH
Predicted TDS

Contoh:

CURRENT
pH 7.2
TDS 250
STANDARD

PREDICTION
pH 6.3
TDS 315
NOT STANDARD

Kemudian:

AUTOMATIC DOSING:
DOSING REQUIRED

====================================================
N. REAL-TIME PIPELINE
====================================================

Pastikan architecture saat ini bisa digunakan nanti dengan MySQL Zeabur real-time.

Target final:

ESP32
↓
Website 1 ingest.php
↓
water_iot_angga.sensor_readings
↓
Website 2 backend worker
↓
deteksi sensor reading baru
↓
current quality check
↓
LSTM prediction jika tersedia
↓
dosing decision
↓
dosing simulation
↓
notification
↓
database history
↓
frontend polling

PENTING:

Business logic harus berada pada BACKEND.

Jangan membuat automation bergantung pada browser yang sedang terbuka.

Frontend hanya membaca hasil backend.

====================================================
O. DATA BARU HARUS HANYA DIPROSES SEKALI
====================================================

Setiap sensor_reading memiliki:

id

Gunakan id tersebut sebagai unique processed reference.

Contoh:

sensor_reading_id = 123

Setelah diproses:

jangan diproses lagi.

Jangan menghasilkan:

prediction duplicate
dosing duplicate
notification duplicate

====================================================
P. CURRENT POLLING
====================================================

Frontend polling boleh tetap:

5–10 detik

Namun polling hanya:

GET /api/dashboard

atau endpoint sesuai architecture.

Polling tidak boleh langsung membuat dosing.

Backend scheduler/worker yang memproses data.

====================================================
Q. REAL-TIME MYSQL ZEABUR
====================================================

Arsitektur saat ini harus disiapkan untuk data real.

Besok saya akan menghubungkan Website 2 dengan database MySQL yang sedang berjalan di Zeabur.

JANGAN ubah architecture agar membutuhkan dummy data.

Backend harus dapat menggunakan:

MYSQL_HOST
MYSQL_PORT
MYSQL_DATABASE
MYSQL_USER
MYSQL_PASSWORD

melalui environment variables.

Database:

water_iot_angga

Jangan hardcode credentials.

Jangan gunakan localhost.

Jika Website 2 dan MySQL berada pada project Zeabur yang sama, gunakan service-to-service networking/environment variable Zeabur.

Pastikan backend dapat melakukan:

SELECT latest sensor_reading
FROM sensor_readings
ORDER BY created_at DESC, id DESC
LIMIT 1

kemudian mendeteksi apakah id tersebut sudah diproses.

====================================================
R. DATA SENSOR YANG TERUS MASUK
====================================================

Sistem harus mendukung kondisi:

sensor_readings:

id 100
↓
id 101
↓
id 102
↓
id 103
↓
...

Setiap id baru:

diproses satu kali.

Contoh:

id 103
→ quality check
→ prediction
→ dosing decision
→ notification jika perlu

Kemudian id 104 masuk:

→ proses lagi.

Jangan melakukan full retraining LSTM pada setiap sensor reading.

Model tetap digunakan sampai retraining diperlukan.

====================================================
S. MODEL PERSISTENCE
====================================================

Pastikan model LSTM tidak hilang saat service restart/redeploy.

Jangan mengandalkan local filesystem tanpa persistence.

Gunakan persistence yang sesuai untuk Zeabur:

- database storage
atau
- persistent volume
atau
- object storage jika diperlukan.

Model dan scaler harus berada pada versi yang sama.

====================================================
T. MODE SIMULASI SEKARANG
====================================================

Untuk development lokal saat ini:

SIMULATION / TEST MODE boleh digunakan.

Tetapi jangan memalsukan seolah-olah data tersebut berasal dari ESP32 nyata.

Tampilkan:

DATA MODE:
SIMULATION

Ketika nanti dihubungkan ke Zeabur:

DATA MODE:
LIVE

Dengan demikian UI dan backend yang sama dapat digunakan untuk:

LOCAL SIMULATION

dan:

LIVE MYSQL DATA

====================================================
U. LIVE MODE
====================================================

Ketika:

DATA_MODE=LIVE

backend:

- connect MySQL
- read sensor_readings
- process new readings
- create prediction
- dosing decision
- save history
- notification

Ketika:

DATA_MODE=SIMULATION

gunakan simulator internal untuk development.

Jangan mencampur data simulation dan live.

====================================================
V. DUAL MODE
====================================================

Pastikan architecture dapat digunakan:

LOCAL:
SIMULATION MODE

PRODUCTION:
LIVE MODE

Tanpa mengubah code utama secara manual.

Gunakan environment variable:

DATA_MODE=SIMULATION

atau:

DATA_MODE=LIVE

====================================================
W. DOSING HISTORY
====================================================

History harus menunjukkan:

Time
Trigger
Actual pH
Actual TDS
Predicted pH
Predicted TDS
Chemical
Dose
Duration
Reason
Status

Contoh:

18/08/2026 17:45

Trigger:
LSTM_PREDICTION

Actual pH:
7.1

Predicted pH:
6.3

Actual TDS:
280

Predicted TDS:
315

Chemical:
SIMULATED PAC

Dose:
XX mL

Duration:
XX sec

Status:
SIMULATED

====================================================
X. SUMMARY DOSING
====================================================

Summary hari ini:

Total Dosing PAC
Total Volume PAC

Total Dosing Kaporit
Total Volume Kaporit

Total Simulated Dosing

Tetapi summary hanya menghitung:

dosing simulation

dan jangan mencampurkan event simulation dengan dosing event nyata dari Website 1 kecuali memang sengaja dipisahkan pada UI.

====================================================
Y. HILANGKAN TEKS YANG TIDAK BERFUNGSI
====================================================

Jangan tampilkan:

Model belum tersedia

sebagai isi utama Automatic Dosing.

Jangan tampilkan:

SIMULATOR_ESP32 OFFLINE

di header jika simulator tidak lagi digunakan.

Jangan tampilkan:

Auto Predict Every 2s

jika implementasi sebenarnya berdasarkan new sensor reading.

Ganti menjadi:

AUTOMATIC PROCESSING
ACTIVE

atau:

LIVE PROCESSING
ACTIVE

====================================================
Z. LSTM PAGE
====================================================

Tetap pertahankan LSTM Prediction page.

Isinya:

Model Status
Model Version
Sequence Length
Last Training
Prediction Status

Actual vs Predicted chart.

Tetapi jangan memberikan kesan bahwa user harus melakukan training untuk mengaktifkan dosing.

====================================================
AA. ACCEPTANCE TEST
====================================================

TEST 1:

Current:

pH = 7.2
TDS = 250

Expected:

STANDARD
NO DOSING

TEST 2:

Current:

pH = 6.2
TDS = 250

LSTM unavailable.

Expected:

NOT STANDARD
DOSING REQUIRED
Notification appears

Ini harus tetap bekerja walaupun LSTM belum tersedia.

TEST 3:

Current:

pH = 7.2
TDS = 250

Prediction:

pH = 6.3
TDS = 315

Expected:

CURRENT STANDARD
PREDICTED NOT STANDARD
PREDICTIVE DOSING WARNING

TEST 4:

Current:

pH = 7.2
TDS = 250

Prediction:

pH = 7.2
TDS = 250

Expected:

STANDARD
NO DOSING
NO WARNING

TEST 5:

Current condition remains bad for 5 scheduler cycles.

Expected:

Tidak membuat 5 dosing events.
Hanya satu event sampai MIN_DOSING_INTERVAL terpenuhi.

TEST 6:

Same event polled repeatedly.

Expected:

Notification tidak berkedip.
Tidak ada duplicate notification.

TEST 7:

New sensor reading id muncul.

Expected:

Backend memproses otomatis tanpa klik.

====================================================
AB. VERIFICATION LIVE ZEABUR
====================================================

Setelah implementation selesai, buat README bagian:

LIVE ZEABUR INTEGRATION

Tuliskan:

1. Cara menambahkan Website 2 sebagai service baru.
2. Cara menghubungkan ke MySQL service yang sudah ada.
3. Environment variables.
4. Cara memilih DATA_MODE=LIVE.
5. Cara memastikan database connected.
6. Cara memastikan latest sensor reading terbaca.
7. Cara memastikan automatic processing berjalan.
8. Cara memastikan prediction tersimpan.
9. Cara memastikan dosing simulation tersimpan.
10. Cara melihat notification.

Jangan meminta saya memasukkan password database ke source code.

====================================================
ACCEPTANCE CRITERIA FINAL
====================================================

Saya anggap revisi berhasil jika:

[ ] Website 2 tetap menggunakan project/code sekarang.
[ ] Data sensor existing tetap tampil.
[ ] Website 1 tidak dirusak.
[ ] Simulator ESP32 tidak lagi menjadi fitur utama.
[ ] Device status menggunakan data sensor aktual.
[ ] Automatic Dosing menjadi fitur utama.
[ ] Dosing tidak membutuhkan klik manual.
[ ] LSTM tidak menjadi blocker.
[ ] LSTM tetap digunakan sebagai prediction layer.
[ ] Train LSTM tidak menjadi tombol utama.
[ ] Notification tidak berkedip.
[ ] Notification tidak duplicate.
[ ] Dosing simulation tidak duplicate.
[ ] pH standard = 6.5–8.5.
[ ] TDS standard = <300 mg/L.
[ ] Backend dapat mendeteksi sensor reading baru.
[ ] Backend memproses setiap reading hanya satu kali.
[ ] Backend dapat berjalan tanpa browser.
[ ] Architecture dapat menggunakan MySQL Zeabur.
[ ] Simulation mode tetap tersedia untuk development.
[ ] Live mode dapat menggunakan real MySQL.
[ ] SIMULATION ONLY tetap tampil sebagai disclaimer kecil.
[ ] History tetap tersedia.
[ ] Summary dosing tetap tersedia.

SETELAH SELESAI, JANGAN HANYA MENULIS "DONE".

Laporkan:

1. Apa yang diubah.
2. Apa yang dihapus.
3. Apa yang dipertahankan.
4. Bagaimana automatic dosing sekarang bekerja.
5. Bagaimana notification sekarang bekerja.
6. Bagaimana simulation mode bekerja.
7. Bagaimana live MySQL mode akan bekerja.
8. Apakah backend automation benar-benar berjalan tanpa browser.
9. Test apa saja yang berhasil.
10. Masalah apa yang masih belum terverifikasi.

====================================================
ADDITIONAL REVISION — DEVELOPMENT COMMAND & BACKEND
====================================================

Saya menemukan masalah saat menjalankan project saat development.

Saya menjalankan:

cd backend
npm run dev

dan mendapatkan:

npm error code ENOENT
npm error syscall open
npm error path C:\Users\ASUS\Downloads\LSTM - Copy\water-iot-lstm\backend\package.json
npm error enoent Could not read package.json

Perbaiki architecture dan developer experience project agar masalah ini tidak terjadi lagi.

====================================================
1. JANGAN PAKAI NPM UNTUK BACKEND PYTHON
====================================================

Backend project menggunakan:

Python + FastAPI + Uvicorn

Jadi backend TIDAK membutuhkan:

backend/package.json

Jangan membuat package.json hanya untuk menghilangkan error npm.

Backend harus mempunyai:

backend/
├── app/
├── requirements.txt
├── Dockerfile
└── README.md

Jika menggunakan virtual environment:

backend/
├── .venv/
├── app/
├── requirements.txt
└── ...

====================================================
2. DEVELOPMENT COMMAND YANG BENAR
====================================================

Dokumentasikan dengan jelas command development backend.

Windows PowerShell:

cd backend

Buat virtual environment jika belum ada:

python -m venv .venv

Aktifkan:

.\.venv\Scripts\Activate.ps1

Install dependency:

pip install -r requirements.txt

Jalankan FastAPI:

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

Jika menggunakan script/helper, boleh tambahkan:

backend/run_dev.ps1

atau:

backend/run_dev.bat

Tetapi jangan memaksa npm untuk backend Python.

====================================================
3. FRONTEND TETAP MENGGUNAKAN NPM
====================================================

Frontend React/Vite memang menggunakan npm.

Struktur harus jelas:

frontend/
├── package.json
├── src/
└── ...

Development:

cd frontend
npm install
npm run dev

Jika menggunakan monorepo dan ingin satu command dari root, boleh tambahkan root package.json dengan script:

npm run dev

yang menjalankan frontend dan backend secara bersamaan.

Tetapi jika tidak diperlukan, jangan menambah kompleksitas.

====================================================
4. ROOT README HARUS MENJELASKAN INI
====================================================

README harus memiliki bagian:

DEVELOPMENT

Backend:

cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

Frontend:

cd frontend
npm install
npm run dev

Jelaskan dengan jelas:

- npm digunakan untuk frontend
- pip digunakan untuk backend
- uvicorn menjalankan FastAPI

====================================================
5. JANGAN MEMBUAT BACKEND BERGANTUNG PADA NODE.JS
====================================================

Backend FastAPI harus dapat berjalan tanpa:

Node.js
npm
package.json

Node.js hanya diperlukan untuk build/development frontend.

Production:

Dockerfile harus menjalankan FastAPI menggunakan uvicorn.

Contoh konsep:

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

Port harus mengikuti environment PORT jika Zeabur menyediakannya.

====================================================
6. HEALTH CHECK WAJIB
====================================================

Tambahkan endpoint:

GET /api/health

Response minimal:

{
  "success": true,
  "app": "water-iot-lstm",
  "database": "connected",
  "model": "trained/not_trained",
  "mode": "SIMULATION/LIVE"
}

Jika database gagal:

{
  "success": false,
  "database": "disconnected"
}

Jangan membuat aplikasi crash hanya karena database belum tersedia saat development lokal.

====================================================
7. DEVELOPMENT TANPA MYSQL LIVE
====================================================

Saya ingin dapat menjalankan frontend + backend secara lokal terlebih dahulu.

Jika:

DATA_MODE=SIMULATION

backend harus dapat berjalan walaupun MySQL Zeabur belum dapat diakses.

Jangan memaksa developer memasukkan credential database hanya untuk membuka dashboard.

Gunakan simulation provider/mock data jika mode SIMULATION.

Namun ketika:

DATA_MODE=LIVE

backend wajib menggunakan:

MYSQL_HOST
MYSQL_PORT
MYSQL_DATABASE
MYSQL_USER
MYSQL_PASSWORD

dan membaca database MySQL sebenarnya.

====================================================
8. PISAHKAN SIMULATION DAN LIVE
====================================================

Pastikan:

DATA_MODE=SIMULATION

tidak pernah mengubah database produksi.

Simulation hanya digunakan untuk:

- testing LSTM
- testing dosing logic
- testing notification
- testing UI
- testing chart

Sedangkan:

DATA_MODE=LIVE

digunakan untuk:

ESP32
→ Website 1
→ MySQL
→ Website 2

====================================================
9. AUTOMATIC PROCESSING TETAP BACKEND
====================================================

Jangan menjalankan automatic dosing hanya dari:

React
setInterval()
browser

Frontend hanya melakukan polling untuk menampilkan data.

Backend yang menjalankan:

sensor reading detection
→ quality check
→ LSTM prediction
→ dosing decision
→ save prediction
→ save dosing simulation
→ notification

Dengan demikian jika browser ditutup:

backend automation tetap berjalan.

====================================================
10. LOCAL DEVELOPMENT FLOW
====================================================

Pastikan setelah revisi saya dapat melakukan:

TERMINAL 1:

cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000

TERMINAL 2:

cd frontend
npm run dev

Kemudian frontend mengakses:

http://localhost:8000

atau API:

http://localhost:8000/api/health

sesuai architecture yang dibuat.

Jika frontend dan backend menggunakan port berbeda saat development:

Frontend:
http://localhost:5173

Backend:
http://localhost:8000

konfigurasikan Vite proxy atau CORS dengan benar.

Jangan membuat user menebak-nebak endpoint.

====================================================
11. JIKA MEMANG INGIN npm run dev DARI ROOT
====================================================

Opsional.

Jika ingin developer cukup menjalankan:

npm run dev

dari root project, buat root package.json khusus sebagai DEVELOPMENT ORCHESTRATOR.

Tetapi:

backend tetap Python/FastAPI.

Contoh:

root/
├── package.json
├── backend/
└── frontend/

Root npm script boleh menjalankan frontend dan backend secara bersamaan menggunakan tool yang sesuai.

Namun ini hanya convenience.

Jangan mengubah backend menjadi Node.js hanya karena ingin menggunakan:

npm run dev

====================================================
12. PERBAIKI DOKUMENTASI
====================================================

README harus menjawab tiga hal secara eksplisit:

"Bagaimana menjalankan backend?"

"Bagaimana menjalankan frontend?"

"Bagaimana menjalankan seluruh aplikasi?"

Jangan hanya menulis:

npm run dev

karena itu ambigu dan menyebabkan error seperti yang saya alami.

====================================================
13. VERIFICATION
====================================================

Setelah melakukan revisi, lakukan pengecekan:

1. backend Python dapat start.
2. /api/health dapat diakses.
3. frontend dapat start dengan npm run dev.
4. frontend dapat mengakses backend.
5. simulation mode dapat berjalan tanpa MySQL live.
6. live mode dapat menggunakan MySQL Zeabur.
7. automatic processing tetap berada di backend.
8. Docker production dapat menjalankan FastAPI.
9. Tidak ada requirement package.json di backend.
10. Tidak ada proses automation yang hanya berjalan ketika browser terbuka.

====================================================
14. JANGAN MERUSAK IMPLEMENTASI YANG SUDAH ADA
====================================================

Ini adalah REVISI terhadap project yang sudah dibuat.

Jangan:

- membuat ulang project dari nol
- mengganti FastAPI menjadi Express
- mengganti Python menjadi Node.js
- membuat database baru
- menghapus tabel existing
- menghapus LSTM
- menghapus automatic dosing
- menghapus simulation mode

Yang diperbaiki adalah:

development workflow
backend startup
README
simulation/live separation
health check
dan integrasi frontend ↔ backend.

====================================================
FINAL DEVELOPMENT STANDARD
====================================================

Project harus mengikuti standard:

Frontend:
React + Vite
npm

Backend:
Python + FastAPI
pip
uvicorn

Database:
MySQL
water_iot_angga

ML:
LSTM
TensorFlow/Keras

Production:
Docker + Zeabur

Development:

Frontend:
npm run dev

Backend:
uvicorn app.main:app --reload

Production:

FastAPI + built React static files
dijalankan melalui Docker.

Pastikan setelah revisi saya tidak lagi mendapatkan error:

"Could not read package.json"

ketika menjalankan backend dengan command yang benar.