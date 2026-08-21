# Water IoT LSTM — Website 2

Dashboard prediksi kualitas air menggunakan LSTM.
Menggunakan database `water_iot_angga` yang sama dengan Website 1.

**Standar Kualitas Air (Website 2):** pH 6.5–8.5 | TDS ≤ 500 mg/L

## DEVELOPMENT SETUP & EXECUTION

Proyek ini terbagi menjadi dua bagian: **backend** (FastAPI + Python) dan **frontend** (React + Vite + NPM). Backend tidak membutuhkan Node.js atau package.json.

### A. Bagaimana Menjalankan Backend?

1. Masuk ke direktori `backend`:
   ```powershell
   cd backend
   ```
2. Buat virtual environment Python (jika belum ada):
   ```powershell
   python -m venv .venv
   ```
3. Aktifkan virtual environment:
   - **Windows PowerShell**:
     ```powershell
     .\.venv\Scripts\Activate.ps1
     ```
   - **Windows CMD**:
     ```cmd
     call .venv\Scripts\activate.bat
     ```
4. Install dependency Python:
   ```powershell
   pip install -r requirements.txt
   ```
5. Jalankan FastAPI server menggunakan Uvicorn:
   ```powershell
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
   *Atau, Anda dapat langsung mengklik file helper `backend/run_dev.ps1` atau `backend/run_dev.bat` untuk menjalankan langkah-langkah di atas secara otomatis.*

6. Verifikasi backend berjalan dengan membuka: [http://localhost:8000/api/health](http://localhost:8000/api/health)

### B. Bagaimana Menjalankan Frontend?

1. Buka terminal baru dan masuk ke direktori `frontend`:
   ```powershell
   cd frontend
   ```
2. Install dependency Node.js:
   ```powershell
   npm install
   ```
3. Jalankan server development React/Vite:
   ```powershell
   npm run dev
   ```
4. Buka browser pada alamat: [http://localhost:5173](http://localhost:5173)

### C. Bagaimana Menjalankan Seluruh Aplikasi (Lokal + Simulasi)?

1. **Jalankan Backend** di Terminal 1 (seperti cara di atas).
2. **Jalankan Frontend** di Terminal 2 (seperti cara di atas).
3. **Jalankan IoT Simulator** di Terminal 3 (untuk mensimulasikan data sensor masuk secara otomatis):
   ```powershell
   python iot-simulator/iot_simulator.py
   ```
4. Buka frontend [http://localhost:5173](http://localhost:5173). Simulator akan mulai mengirimkan data sensor, backend memproses otomatis tanpa browser terbuka, dan menampilkan hasil dosing serta notifikasi secara real-time.

---

## LIVE ZEABUR INTEGRATION

Ketika Anda siap mendeploy proyek ke Zeabur dan menghubungkannya dengan database MySQL real-time:

### 1. Tambahkan Website 2 Sebagai Service Baru
- Push folder proyek ke Git repository Anda.
- Di dashboard Zeabur, pilih **Add Service** -> **Git Repository** -> pilih repositori Anda.
- Zeabur akan mendeteksi folder `backend/` (FastAPI) dan `frontend/` (React/Vite). Buat dua service terpisah:
  1. **Backend Service** (Python/FastAPI)
  2. **Frontend Service** (Static / Node.js)

### 2. Hubungkan ke MySQL Service yang Sudah Ada
- Di proyek Zeabur yang sama, pastikan Anda memiliki MySQL service yang berjalan.
- Tambahkan **Service-to-Service Relation** atau inject environment variable dari database MySQL ke service backend Website 2.

### 3. Environment Variables
Konfigurasikan environment variables berikut pada tab **Variables** di service Backend Zeabur:

| Variable | Deskripsi / Nilai |
|---|---|
| `DATA_MODE` | Set ke `LIVE` (Wajib untuk terhubung ke MySQL real-time) |
| `MYSQL_HOST` | Hostname internal service MySQL Zeabur |
| `MYSQL_PORT` | Port MySQL (biasanya `3306`) |
| `MYSQL_DATABASE` | `water_iot_angga` |
| `MYSQL_USER` | `root` (atau username MySQL Zeabur Anda) |
| `MYSQL_PASSWORD` | Password database MySQL Zeabur Anda |
| `MIN_DOSING_INTERVAL_SECS` | `60` (cooldown antar trigger dosing) |

*Catatan: JANGAN memasukkan password database ke dalam source code.*

On the **Frontend Service** Zeabur, set variable berikut:
- `VITE_API_URL` = Domain Publik dari Service Backend Anda (contoh: `https://water-lstm-api.zeabur.app`).

### 4. Cara Memilih DATA_MODE=LIVE
Secara default, jika variable `DATA_MODE` kosong, sistem akan berjalan dalam mode `SIMULATION` (SQLite lokal).
Dengan mengubah `DATA_MODE=LIVE` di tab Variables service backend Zeabur, backend FastAPI secara otomatis berganti menggunakan driver PyMySQL dan terhubung ke MySQL Zeabur.

### 5. Memastikan Database Connected
Buka endpoint `/api/health` pada domain backend publik Anda (contoh: `https://water-lstm-api.zeabur.app/api/health`).
Response sukses:
```json
{
  "success": true,
  "app": "water-iot-lstm",
  "database": "connected",
  "model": "trained",
  "mode": "LIVE"
}
```

### 6. Memastikan Latest Sensor Reading Terbaca
Backend akan otomatis membaca data sensor terbaru yang dimasukkan oleh ESP32 melalui Website 1 `ingest.php`.
Buka endpoint `/api/latest` pada backend untuk memverifikasi data sensor terakhir dari tabel `sensor_readings` terbaca dengan benar.

### 7. Memastikan Automatic Processing Berjalan
Scheduler backend akan berjalan secara background secara independen tanpa browser terbuka. Setiap kali ada sensor reading baru masuk (id sensor_reading bertambah), scheduler backend akan:
- Melakukan quality checking berdasarkan standard (pH 6.5-8.5, TDS ≤ 500).
- Melakukan prediksi LSTM (jika model siap).
- Membuat keputusan dosing secara otomatis.

### 8. Memastikan Prediction Tersimpan
Buka endpoint `/api/predictions/history` untuk memastikan setiap pembacaan sensor menghasilkan baris prediksi baru di tabel `lstm_predictions`.

### 9. Memastikan Dosing Simulation Tersimpan
Jika kualitas air tidak standar, periksa endpoint `/api/dosing/history` untuk memastikan baris simulasi dosing (chemical, dose, duration, trigger) berhasil tersimpan di tabel `dosing_simulations`.

### 10. Cara Melihat Notification
Semua alert (WARNING/NORMAL) tersimpan di tabel `notifications` dan dapat diakses melalui endpoint `/api/notifications`. Frontend akan mengambil data dari endpoint ini secara berkala untuk menampilkan toast alert dan log riwayat notifikasi.

---
---

## Troubleshooting Database

### Error: "Database unavailable"

**Step 1:** Buka `https://your-backend.zeabur.app/api/debug/db`

Response sukses:
```json
{"success": true, "has_sensor_table": true, "database": "water_iot_angga"}
```

Response gagal:
```json
{"success": false, "error_code": "DB_HOST_UNREACHABLE", "mysql_code": 2003}
```

**Step 2:** Cek error code:
- `DB_HOST_UNREACHABLE` (2003) → DB_HOST salah atau service MySQL belum running
- `DB_AUTH_FAILED` (1045) → DB_USER atau DB_PASSWORD salah
- `DB_NOT_FOUND` (1049) → DB_NAME salah, database belum dibuat
- `DB_HOST_UNKNOWN` (2005) → hostname tidak bisa di-resolve

**Step 3:** Di Zeabur, pastikan:
- MySQL service sudah running (status hijau)
- Backend service dan MySQL service ada di project yang sama
- Gunakan hostname internal Zeabur (bukan localhost)
- Cek "Connection" tab di MySQL service Zeabur untuk hostname yang benar

### Error: "Model LSTM belum dilatih"

```bash
curl -X POST https://your-backend.zeabur.app/api/lstm/train
```

Tunggu response (bisa 1-5 menit tergantung jumlah data).

### Tabel lstm_predictions / dosing_simulations tidak ada

Jalankan `sql/setup.sql` di database `water_iot_angga`:
```sql
-- Di phpMyAdmin atau MySQL client
USE water_iot_angga;
source sql/setup.sql;
```

---

## API Endpoints

| Method | Endpoint | Keterangan |
|---|---|---|
| GET | /api/status | Status sistem (DB + Model) |
| GET | /api/debug/db | Diagnostik koneksi DB |
| GET | /api/latest | Data sensor terbaru |
| GET | /api/history | Histori sensor |
| GET | /api/summary | Statistik ringkasan |
| GET | /api/dosing-events | Dosing events dari Website 1 |
| GET | /api/lstm/predict | Prediksi LSTM (auto-save) |
| POST | /api/lstm/train | Training model |
| GET | /api/dosing/latest | Dosing simulation terbaru |
| GET | /api/dosing/history | Histori dosing simulation |
| GET | /api/predictions/history | Histori prediksi |
| GET | /api/notifications | Notifikasi aktif |

---

## Catatan Penting

- **SIMULASI DOSING** — Tidak ada kontrol hardware nyata
- Prediksi otomatis berjalan setiap 30 detik (polling frontend)
- Anti-duplikasi: satu `sensor_reading_id` hanya menghasilkan satu prediksi
- Training hanya perlu dilakukan sekali (atau saat retraining)
