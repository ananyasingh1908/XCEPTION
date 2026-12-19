import { getDatabase } from '../database';

export const SensorRepository = {
  /**
   * Insert a single sensor reading
   */
  async insertSensorReading(sensorData) {
    const db = await getDatabase();
    const timestamp = sensorData.timestamp || Date.now();

    const result = await db.runAsync(
      `INSERT INTO sensor_data (
        timestamp, accX, accY, accZ, gyrX, gyrY, gyrZ, barometer
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
      [
        timestamp,
        sensorData.accX !== undefined ? sensorData.accX : null,
        sensorData.accY !== undefined ? sensorData.accY : null,
        sensorData.accZ !== undefined ? sensorData.accZ : null,
        sensorData.gyrX !== undefined ? sensorData.gyrX : null,
        sensorData.gyrY !== undefined ? sensorData.gyrY : null,
        sensorData.gyrZ !== undefined ? sensorData.gyrZ : null,
        sensorData.barometer !== undefined ? sensorData.barometer : null
      ]
    );

    return { id: result.lastInsertRowId, timestamp, ...sensorData };
  },

  /**
   * Delete sensor data older than specified retention window (default: 300 seconds / 5 mins)
   * Prevents high-frequency sensor readings from exhausting storage.
   */
  async deleteOldSensorData(retentionSeconds = 300) {
    const db = await getDatabase();
    const cutoffTimestamp = Date.now() - retentionSeconds * 1000;
    const result = await db.runAsync(
      'DELETE FROM sensor_data WHERE timestamp < ?',
      [cutoffTimestamp]
    );
    return result.changes;
  },

  /**
   * Get recent readings for analysis
   */
  async getRecentSensorReadings(limit = 100) {
    const db = await getDatabase();
    const results = await db.getAllAsync(
      'SELECT * FROM sensor_data ORDER BY timestamp DESC LIMIT ?',
      [limit]
    );
    return results || [];
  }
};

export default SensorRepository;
