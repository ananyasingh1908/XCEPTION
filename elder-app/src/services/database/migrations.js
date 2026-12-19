/**
 * Database Migrations for FallGuardian Elder App
 * Ensures schema versioning and safe iterative updates without data loss.
 */

export const MIGRATIONS = [
  {
    version: 1,
    name: 'initial_schema',
    up: async (db) => {
      // 1. elder_profile table
      await db.execAsync(`
        CREATE TABLE IF NOT EXISTS elder_profile (
          id TEXT PRIMARY KEY,
          name TEXT NOT NULL,
          age INTEGER,
          blood_group TEXT,
          weight REAL,
          height REAL,
          conditions TEXT,
          medications TEXT,
          allergies TEXT,
          doctor_name TEXT,
          doctor_phone TEXT,
          doctor_email TEXT,
          created_at TEXT NOT NULL,
          updated_at TEXT
        );
      `);

      // 2. sensor_data table (with timestamp index for fast retention cleanup)
      await db.execAsync(`
        CREATE TABLE IF NOT EXISTS sensor_data (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          timestamp INTEGER NOT NULL,
          accX REAL,
          accY REAL,
          accZ REAL,
          gyrX REAL,
          gyrY REAL,
          gyrZ REAL,
          barometer REAL
        );
        CREATE INDEX IF NOT EXISTS idx_sensor_data_timestamp ON sensor_data(timestamp);
      `);

      // 3. fall_events table
      await db.execAsync(`
        CREATE TABLE IF NOT EXISTS fall_events (
          id TEXT PRIMARY KEY,
          timestamp INTEGER NOT NULL,
          fall_type TEXT,
          cancelled INTEGER DEFAULT 0,
          latitude REAL,
          longitude REAL,
          room_name TEXT,
          location_source TEXT,
          caregiver_notified INTEGER DEFAULT 0,
          resolved_at INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_fall_events_timestamp ON fall_events(timestamp);
      `);

      // 4. medication_log table
      await db.execAsync(`
        CREATE TABLE IF NOT EXISTS medication_log (
          id TEXT PRIMARY KEY,
          medication_name TEXT NOT NULL,
          scheduled_time TEXT NOT NULL,
          taken INTEGER DEFAULT 0,
          taken_at TEXT,
          skipped INTEGER DEFAULT 0
        );
      `);

      // 5. meal_log table
      await db.execAsync(`
        CREATE TABLE IF NOT EXISTS meal_log (
          id TEXT PRIMARY KEY,
          meal_type TEXT NOT NULL,
          logged_at TEXT NOT NULL,
          voice_logged INTEGER DEFAULT 0
        );
      `);

      // 6. water_log table
      await db.execAsync(`
        CREATE TABLE IF NOT EXISTS water_log (
          id TEXT PRIMARY KEY,
          logged_at TEXT NOT NULL
        );
      `);

      // 7. room_fingerprints table
      await db.execAsync(`
        CREATE TABLE IF NOT EXISTS room_fingerprints (
          id TEXT PRIMARY KEY,
          room_name TEXT NOT NULL,
          rssi_data TEXT NOT NULL
        );
      `);

      // 8. location_cache table
      await db.execAsync(`
        CREATE TABLE IF NOT EXISTS location_cache (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          latitude REAL NOT NULL,
          longitude REAL NOT NULL,
          accuracy REAL,
          source TEXT NOT NULL CHECK(source IN ('GPS', 'WiFi', 'Cell', 'Fused', 'Cached')),
          timestamp INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_location_cache_timestamp ON location_cache(timestamp);
      `);

      // 9. sync_queue table for offline-first architecture
      await db.execAsync(`
        CREATE TABLE IF NOT EXISTS sync_queue (
          id TEXT PRIMARY KEY,
          entity_type TEXT NOT NULL,
          entity_id TEXT NOT NULL,
          operation TEXT NOT NULL,
          payload TEXT NOT NULL,
          created_at INTEGER NOT NULL,
          retry_count INTEGER DEFAULT 0,
          synced INTEGER DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_sync_queue_synced ON sync_queue(synced);
      `);
    }
  },
  {
    version: 2,
    name: 'vitals_schema',
    up: async (db) => {
      // 10. vitals_log table for camera rPPG, BLE smartbands, and respiratory rate
      await db.execAsync(`
        CREATE TABLE IF NOT EXISTS vitals_log (
          id TEXT PRIMARY KEY,
          heart_rate REAL,
          spO2 REAL,
          respiratory_rate REAL,
          stress_level TEXT,
          source TEXT NOT NULL,
          confidence REAL,
          anomalies TEXT,
          recorded_at TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_vitals_log_recorded ON vitals_log(recorded_at);
      `);
    }
  }
];

export const CURRENT_DB_VERSION = MIGRATIONS[MIGRATIONS.length - 1].version;
