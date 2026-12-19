import { getDatabase } from '../database';
import { generateId } from '../../../utils/idGenerator';

export const VitalsRepository = {
  /**
   * Add a vitals measurement record
   */
  async addVitals(data) {
    const db = await getDatabase();
    const id = data.id || generateId('vital');
    const recordedAt = data.recorded_at || new Date().toISOString();
    const anomaliesStr = typeof data.anomalies === 'object'
      ? JSON.stringify(data.anomalies)
      : (data.anomalies || '[]');

    const record = {
      id,
      heart_rate: data.heart_rate !== undefined ? data.heart_rate : null,
      spO2: data.spO2 !== undefined ? data.spO2 : null,
      respiratory_rate: data.respiratory_rate !== undefined ? data.respiratory_rate : null,
      stress_level: data.stress_level || 'Low',
      source: data.source || 'Camera',
      confidence: data.confidence !== undefined ? data.confidence : 90,
      anomalies: anomaliesStr,
      recorded_at: recordedAt
    };

    await db.runAsync(
      `INSERT INTO vitals_log (
        id, heart_rate, spO2, respiratory_rate, stress_level,
        source, confidence, anomalies, recorded_at
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      [
        record.id,
        record.heart_rate,
        record.spO2,
        record.respiratory_rate,
        record.stress_level,
        record.source,
        record.confidence,
        record.anomalies,
        record.recorded_at
      ]
    );

    return {
      ...record,
      anomalies: Array.isArray(data.anomalies) ? data.anomalies : JSON.parse(anomaliesStr)
    };
  },

  /**
   * Get the most recent vitals measurement
   */
  async getLatestVitals() {
    const db = await getDatabase();
    const row = await db.getFirstAsync(
      'SELECT * FROM vitals_log ORDER BY recorded_at DESC LIMIT 1'
    );
    if (!row) return null;
    return {
      ...row,
      anomalies: (() => {
        try { return JSON.parse(row.anomalies); } catch { return []; }
      })()
    };
  },

  /**
   * Get historical vitals across last N days
   */
  async getVitalsHistory(days = 7) {
    const db = await getDatabase();
    const cutoffDate = new Date(Date.now() - days * 24 * 60 * 60 * 1000).toISOString();
    const results = await db.getAllAsync(
      'SELECT * FROM vitals_log WHERE recorded_at >= ? ORDER BY recorded_at DESC',
      [cutoffDate]
    );
    return results.map((row) => ({
      ...row,
      anomalies: (() => {
        try { return JSON.parse(row.anomalies); } catch { return []; }
      })()
    }));
  }
};

export default VitalsRepository;
