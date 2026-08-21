"""
LSTM Engine - Training & Prediction
Handles model loading, training, and inference.
"""
import os
import numpy as np
import pandas as pd
import joblib
from datetime import datetime
from typing import Optional

from app.config import MODEL_PATH, SCALER_PATH, MODEL_DIR, SEQUENCE_LEN

# ===== LSTM CODE: PEMILIHAN FITUR INPUT =====
# Hanya dua kolom dari tabel sensor_readings yang digunakan sebagai fitur LSTM: ph dan tds
FEATURES = ["ph", "tds"]
MODEL_VERSION = "LSTM-v1"

_model = None
_scaler = None


# ===== LSTM CODE: LOADING MODEL DAN SCALER =====
# Memuat model LSTM (.keras) dan scaler MinMaxScaler (.pkl) dari disk jika belum dimuat ke memori
def _load_artifacts():
    global _model, _scaler
    if _model is None and os.path.exists(MODEL_PATH):
        from tensorflow import keras
        _model = keras.models.load_model(MODEL_PATH)
    if _scaler is None and os.path.exists(SCALER_PATH):
        _scaler = joblib.load(SCALER_PATH)


def is_model_ready() -> bool:
    _load_artifacts()
    return _model is not None and _scaler is not None


def predict(rows: list[dict]) -> Optional[dict]:
    """
    rows: list of dicts with keys ph, tds (sorted oldest→newest)
    Returns dict with predicted_ph, predicted_tds or None
    """
    # ===== LSTM CODE: LOADING MODEL DAN SCALER (saat predict dipanggil) =====
    _load_artifacts()

    # ===== LSTM CODE: PENGAMBILAN DATA INPUT UNTUK PREDIKSI =====
    # rows berisi data historis sensor (ph, tds) yang dikirim dari scheduler atau API
    # Hanya kolom FEATURES = ["ph", "tds"] yang diambil, baris dengan nilai NULL di-drop
    df = pd.DataFrame(rows)[FEATURES].dropna()
    if len(df) < SEQUENCE_LEN:
        return None

    if not is_model_ready():
        # Model is not ready/trained yet. Return None without blocking or generating fake predictions.
        return None

    # ===== LSTM CODE: PEMBENTUKAN SEQUENCE / TIMESTEP =====
    # Mengambil SEQUENCE_LEN (10) data terakhir dari df sebagai window input LSTM
    # seq.shape = (SEQUENCE_LEN, 2) → (10, 2) untuk fitur [ph, tds]
    seq = df.values[-SEQUENCE_LEN:]

    # ===== LSTM CODE: NORMALISASI / SCALING DATA (saat prediksi) =====
    # Menggunakan scaler MinMaxScaler yang sudah di-fit saat training
    # Setiap nilai ph dan tds di-transform ke rentang [0, 1]
    scaled = _scaler.transform(seq)

    # ===== LSTM CODE: PEMBENTUKAN INPUT TENSOR LSTM =====
    # Reshape menjadi (1, SEQUENCE_LEN, n_features) = (1, 10, 2)
    # sesuai format input LSTM: (batch_size, timesteps, features)
    X = scaled.reshape(1, SEQUENCE_LEN, len(FEATURES))

    # ===== LSTM CODE: PREDICTION / INFERENCE =====
    # Model LSTM melakukan forward pass dan menghasilkan output scaled
    # pred_scaled.shape = (1, 2) → nilai ph dan tds yang masih dalam skala [0, 1]
    pred_scaled = _model.predict(X, verbose=0)
    # pred_scaled shape: (1, 2)

    # ===== LSTM CODE: INVERSE TRANSFORM HASIL PREDIKSI =====
    # Mengembalikan nilai prediksi dari skala [0, 1] ke skala asli (ph dan tds)
    # menggunakan scaler.inverse_transform()
    pred = _scaler.inverse_transform(pred_scaled)[0]

    # ===== LSTM CODE: HASIL PREDIKSI =====
    # pred[0] = predicted_ph, pred[1] = predicted_tds dalam skala asli
    return {
        "predicted_ph": round(float(pred[0]), 2),
        "predicted_tds": round(float(pred[1]), 2),
        "model_version": MODEL_VERSION,
    }



def train(rows: list[dict]) -> dict:
    """
    Train LSTM on historical sensor data.
    rows: list of dicts with ph, tds (sorted oldest→newest)
    Returns training result summary.
    """
    from tensorflow import keras
    from sklearn.preprocessing import MinMaxScaler

    # ===== LSTM CODE: PENGAMBILAN DATA INPUT UNTUK TRAINING =====
    # rows berisi data historis dari tabel sensor_readings (kolom ph, tds)
    # Baris dengan nilai NULL di-drop menggunakan dropna()
    df = pd.DataFrame(rows)[FEATURES].dropna()
    if len(df) < SEQUENCE_LEN + 5:
        return {"success": False, "message": f"Data tidak cukup: {len(df)} baris (minimal {SEQUENCE_LEN + 5})"}

    # ===== LSTM CODE: NORMALISASI / SCALING DATA (saat training) =====
    # MinMaxScaler memetakan setiap fitur (ph, tds) ke rentang [0, 1]
    # scaler di-fit pada seluruh data training, lalu disimpan ke disk untuk digunakan saat prediksi
    scaler = MinMaxScaler()
    scaled = scaler.fit_transform(df.values)

    # ===== LSTM CODE: PEMBENTUKAN SEQUENCE / TIMESTEP =====
    # Membentuk pasangan (X, y) dengan sliding window sepanjang SEQUENCE_LEN (10)
    # X[i] = data dari indeks i sampai i+SEQUENCE_LEN-1 → shape (SEQUENCE_LEN, 2)
    # y[i] = data pada indeks i+SEQUENCE_LEN → nilai target berikutnya (ph, tds)
    X, y = [], []
    for i in range(len(scaled) - SEQUENCE_LEN):
        X.append(scaled[i: i + SEQUENCE_LEN])
        y.append(scaled[i + SEQUENCE_LEN])

    # ===== LSTM CODE: PEMBENTUKAN DATASET INPUT DAN TARGET =====
    # X.shape = (n_samples, SEQUENCE_LEN, n_features) = (n, 10, 2)
    # y.shape = (n_samples, n_features) = (n, 2)
    # Split 80% train, 20% validasi
    X, y = np.array(X), np.array(y)
    split = int(len(X) * 0.8)
    X_train, X_val = X[:split], X[split:]
    y_train, y_val = y[:split], y[split:]

    # ===== LSTM CODE: PEMBUATAN ARSITEKTUR MODEL LSTM =====
    # Sequential model dengan:
    #   - LSTM layer 1: 64 unit, return_sequences=True (output ke layer berikutnya)
    #   - Dropout 0.2 (regularisasi)
    #   - LSTM layer 2: 32 unit
    #   - Dropout 0.2 (regularisasi)
    #   - Dense layer: output 2 neuron (predicted_ph, predicted_tds)
    # input_shape = (SEQUENCE_LEN, len(FEATURES)) = (10, 2)
    model = keras.Sequential([
        keras.layers.LSTM(64, input_shape=(SEQUENCE_LEN, len(FEATURES)), return_sequences=True),
        keras.layers.Dropout(0.2),
        keras.layers.LSTM(32),
        keras.layers.Dropout(0.2),
        keras.layers.Dense(len(FEATURES)),
    ])

    # ===== LSTM CODE: KOMPILASI MODEL =====
    # Optimizer: Adam
    # Loss function: MSE (Mean Squared Error)
    # Metrik evaluasi: MAE (Mean Absolute Error)
    model.compile(optimizer="adam", loss="mse", metrics=["mae"])

    # ===== LSTM CODE: TRAINING MODEL LSTM =====
    # EarlyStopping: berhenti jika val_loss tidak membaik selama 10 epoch berturut-turut
    # restore_best_weights=True: kembalikan bobot terbaik setelah training selesai
    # epochs=100 (maksimum), batch_size=32
    early_stop = keras.callbacks.EarlyStopping(patience=10, restore_best_weights=True)
    history = model.fit(
        X_train, y_train,
        validation_data=(X_val, y_val),
        epochs=100,
        batch_size=32,
        callbacks=[early_stop],
        verbose=0,
    )

    # ===== LSTM CODE: PENYIMPANAN MODEL DAN SCALER KE DISK =====
    # Model disimpan sebagai lstm_model.keras
    # Scaler disimpan sebagai scaler.pkl menggunakan joblib
    os.makedirs(MODEL_DIR, exist_ok=True)
    model.save(MODEL_PATH)
    joblib.dump(scaler, SCALER_PATH)

    # Reload
    global _model, _scaler
    _model = model
    _scaler = scaler

    val_loss = float(history.history["val_loss"][-1])
    epochs_run = len(history.history["loss"])
    return {
        "success": True,
        "message": f"Training selesai. Epochs: {epochs_run}, Val Loss: {val_loss:.6f}",
        "epochs": epochs_run,
        "val_loss": val_loss,
        "data_points": len(df),
        "model_version": MODEL_VERSION,
    }
