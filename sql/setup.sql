-- ============================================================
-- WATER IOT LSTM - DATABASE SETUP
-- Jalankan file ini HANYA jika tabel belum ada
-- JANGAN jalankan jika tabel sudah ada (akan merusak data)
-- ============================================================

-- Gunakan database existing
USE water_iot_angga;

-- ============================================================
-- TABLE: sensor_readings
-- ============================================================
CREATE TABLE IF NOT EXISTS `sensor_readings` (
  `id` bigint UNSIGNED NOT NULL AUTO_INCREMENT,
  `device_id` varchar(50) DEFAULT 'ESP32',
  `ph` decimal(5,2) DEFAULT NULL,
  `tds` decimal(8,2) DEFAULT NULL,
  `temperature` decimal(5,2) DEFAULT NULL,
  `turbidity` decimal(5,2) DEFAULT NULL,
  `distance_cm` decimal(5,2) DEFAULT NULL,
  `water_level_cm` decimal(5,2) DEFAULT NULL,
  `water_volume_liter` decimal(10,2) DEFAULT NULL,
  `pac_pump_status` tinyint DEFAULT 0,
  `kaporit_pump_status` tinyint DEFAULT 0,
  `pac_pump_duration_sec` decimal(8,2) DEFAULT 0.00,
  `kaporit_pump_duration_sec` decimal(8,2) DEFAULT 0.00,
  `pac_dose_ml` decimal(10,2) DEFAULT 0.00,
  `kaporit_dose_ml` decimal(10,2) DEFAULT 0.00,
  `pac_dose_mg_l` decimal(10,2) DEFAULT 0.00,
  `kaporit_dose_mg_l` decimal(10,2) DEFAULT 0.00,
  `water_status` varchar(50) DEFAULT 'STANDAR',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- TABLE: dosing_events
-- ============================================================
CREATE TABLE IF NOT EXISTS `dosing_events` (
  `id` bigint UNSIGNED NOT NULL AUTO_INCREMENT,
  `event_uid` varchar(100) DEFAULT NULL,
  `device_id` varchar(50) DEFAULT 'ESP32',
  `chemical` enum('PAC','KAPORIT') DEFAULT NULL,
  `duration_sec` decimal(8,2) DEFAULT NULL,
  `dose_ml` decimal(10,2) DEFAULT NULL,
  `dose_mg_l` decimal(10,2) DEFAULT NULL,
  `ph_at_event` decimal(5,2) DEFAULT NULL,
  `tds_at_event` decimal(8,2) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- TABLE: lstm_predictions
-- Simpan di water_iot_angga (bukan water_iot_angga_lstm)
-- Sesuaikan dengan struktur yang terlihat di phpMyAdmin
-- ============================================================
CREATE TABLE IF NOT EXISTS `lstm_predictions` (
  `id` bigint UNSIGNED NOT NULL AUTO_INCREMENT,
  `sensor_reading_id` bigint UNSIGNED DEFAULT NULL,
  `predicted_ph` decimal(5,2) DEFAULT NULL,
  `predicted_tds` decimal(8,2) DEFAULT NULL,
  `actual_ph` decimal(5,2) DEFAULT NULL,
  `actual_tds` decimal(8,2) DEFAULT NULL,
  `model_version` varchar(50) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT 'LSTM-v1',
  `predicted_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_sensor_reading_id` (`sensor_reading_id`),
  KEY `idx_predicted_at` (`predicted_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- TABLE: dosing_simulations
-- ============================================================
CREATE TABLE IF NOT EXISTS `dosing_simulations` (
  `id` bigint UNSIGNED NOT NULL AUTO_INCREMENT,
  `prediction_id` bigint UNSIGNED DEFAULT NULL,
  `chemical` enum('PAC','KAPORIT') CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `trigger_reason` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci NOT NULL,
  `predicted_ph` decimal(5,2) DEFAULT NULL,
  `predicted_tds` decimal(8,2) DEFAULT NULL,
  `target_ph` decimal(5,2) DEFAULT NULL,
  `target_tds` decimal(8,2) DEFAULT NULL,
  `dose_ml` decimal(10,2) DEFAULT 0.00,
  `dose_mg_l` decimal(10,2) DEFAULT 0.00,
  `duration_sec` decimal(8,2) DEFAULT 0.00,
  `simulation_status` enum('SIMULATED','NO_DOSING','CANCELLED') CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci DEFAULT 'SIMULATED',
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_prediction_id` (`prediction_id`),
  KEY `idx_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================
-- CATATAN:
-- Jika Anda menggunakan database water_iot_angga_lstm yang terpisah,
-- ganti "USE water_iot_angga" di atas dengan database yang sesuai
-- dan pastikan env DB_NAME_LSTM diset dengan benar
-- ============================================================

