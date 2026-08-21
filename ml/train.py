"""
Standalone LSTM Training Script
Jalankan: python ml/train.py
"""
import os
import sys
import numpy as np
import pandas as pd
import joblib
import pymysql
import pymysql.cursors
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", "backend", ".env"))

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_NAME = os.getenv("DB_NAME", "water_iot_angga")
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

# ===== LSTM CODE: KONFIGURASI SEQUENCE DAN FITUR =====
# SEQUENCE_LEN = 10: panjang window/timestep yang digunakan sebagai input LSTM
# FEATURES = ["ph", "tds"]: dua kolom dari sensor_readings yang menjadi fitur input
SEQUENCE_LEN = 10
FEATURES = ["ph", "tds"]
SAVE_DIR = os.path.join(os.path.dirname(__file__), "saved_model")
MODEL_PATH = os.path.join(SAVE_DIR, "lstm_model.keras")
SCALER_PATH = os.path.join(SAVE_DIR, "scaler.pkl")


# ===== LSTM CODE: PENGAMBILAN DATA INPUT DARI DATABASE =====
# Mengambil kolom ph dan tds dari tabel sensor_readings
# Filter: ph IS NOT NULL AND tds IS NOT NULL
# ORDER BY created_at ASC agar urutan time-series benar (oldest→newest)
# Maksimum 5000 baris
def fetch_data():
    conn = pymysql.connect(
        host=DB_HOST, port=DB_PORT, user=DB_USER,
        password=DB_PASSWORD, database=DB_NAME,
        charset="utf8mb4", cursorclass=pymysql.cursors.DictCursor,
    )
    with conn.cursor() as cur:
        cur.execute(
            "SELECT ph, tds FROM sensor_readings "
            "WHERE ph IS NOT NULL AND tds IS NOT NULL "
            "ORDER BY created_at ASC LIMIT 5000"
        )
        rows = cur.fetchall()
    conn.close()
    return rows


def main():
    print("=== LSTM Training Script ===")
    print("Mengambil data dari database...")
    rows = fetch_data()
    print(f"Data ditemukan: {len(rows)} baris")

    # ===== LSTM CODE: PREPROCESSING DATA =====
    # Membuat DataFrame dari rows, memilih hanya kolom FEATURES = ["ph", "tds"]
    # dropna() membuang baris yang masih mengandung nilai NULL
    df = pd.DataFrame(rows)[FEATURES].dropna()
    print(f"Data valid: {len(df)} baris")

    if len(df) < SEQUENCE_LEN + 5:
        print(f"ERROR: Data tidak cukup. Minimal {SEQUENCE_LEN + 5} baris diperlukan.")
        sys.exit(1)

    from sklearn.preprocessing import MinMaxScaler
    from tensorflow import keras

    # ===== LSTM CODE: NORMALISASI / SCALING DATA =====
    # MinMaxScaler memetakan setiap fitur (ph, tds) ke rentang [0, 1]
    # fit_transform() menghitung min/max dari data training dan langsung mentransformasi
    # scaler disimpan ke disk agar bisa digunakan saat prediksi (inverse_transform)
    scaler = MinMaxScaler()
    scaled = scaler.fit_transform(df.values)

    # ===== LSTM CODE: PEMBENTUKAN SEQUENCE / TIMESTEP =====
    # Sliding window: setiap X[i] adalah SEQUENCE_LEN baris berurutan (window)
    # y[i] adalah baris berikutnya setelah window (target prediksi)
    # Contoh: X[0] = scaled[0:10], y[0] = scaled[10]
    X, y = [], []
    for i in range(len(scaled) - SEQUENCE_LEN):
        X.append(scaled[i: i + SEQUENCE_LEN])
        y.append(scaled[i + SEQUENCE_LEN])

    # ===== LSTM CODE: PEMBENTUKAN DATASET INPUT DAN TARGET =====
    # X.shape = (n_samples, SEQUENCE_LEN, n_features) = (n, 10, 2)
    # y.shape = (n_samples, n_features) = (n, 2)
    # Split 80% train, 20% validasi (tidak diacak, urutan time-series dipertahankan)
    X, y = np.array(X), np.array(y)
    split = int(len(X) * 0.8)
    X_train, X_val = X[:split], X[split:]
    y_train, y_val = y[:split], y[split:]

    print(f"Train: {len(X_train)}, Val: {len(X_val)}")

    # ===== LSTM CODE: PEMBUATAN ARSITEKTUR MODEL LSTM =====
    # Sequential model:
    #   Layer 1: LSTM(64, return_sequences=True) — input_shape=(10, 2)
    #   Layer 2: Dropout(0.2)
    #   Layer 3: LSTM(32)
    #   Layer 4: Dropout(0.2)
    #   Layer 5: Dense(2) — output predicted_ph dan predicted_tds
    model = keras.Sequential([
        keras.layers.LSTM(64, input_shape=(SEQUENCE_LEN, len(FEATURES)), return_sequences=True),
        keras.layers.Dropout(0.2),
        keras.layers.LSTM(32),
        keras.layers.Dropout(0.2),
        keras.layers.Dense(len(FEATURES)),
    ])

    # ===== LSTM CODE: KOMPILASI MODEL =====
    # optimizer: Adam
    # loss: MSE (Mean Squared Error)
    # metrics: MAE (Mean Absolute Error)
    model.compile(optimizer="adam", loss="mse", metrics=["mae"])
    model.summary()

    # ===== LSTM CODE: TRAINING MODEL LSTM =====
    # EarlyStopping: berhenti jika val_loss tidak membaik selama 10 epoch
    # restore_best_weights=True: kembalikan bobot terbaik
    # epochs=100 (maksimum), batch_size=32
    early_stop = keras.callbacks.EarlyStopping(patience=10, restore_best_weights=True)
    history = model.fit(
        X_train, y_train,
        validation_data=(X_val, y_val),
        epochs=100, batch_size=32,
        callbacks=[early_stop],
    )

    # ===== LSTM CODE: PENYIMPANAN MODEL DAN SCALER KE DISK =====
    # Model disimpan sebagai lstm_model.keras di ml/saved_model/
    # Scaler disimpan sebagai scaler.pkl menggunakan joblib
    os.makedirs(SAVE_DIR, exist_ok=True)
    model.save(MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)

    print(f"\n✓ Model disimpan: {MODEL_PATH}")
    print(f"✓ Scaler disimpan: {SCALER_PATH}")
    print(f"✓ Epochs: {len(history.history['loss'])}")
    print(f"✓ Val Loss: {history.history['val_loss'][-1]:.6f}")


if __name__ == "__main__":
    main()
