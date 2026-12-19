import { getDatabase } from '../database';
import { generateId } from '../../../utils/idGenerator';

export const MedicationRepository = {
  /**
   * Add a medication log record
   */
  async addMedicationLog(logData) {
    const db = await getDatabase();
    const id = logData.id || generateId('med');

    const log = {
      id,
      medication_name: logData.medication_name || '',
      scheduled_time: logData.scheduled_time || new Date().toISOString(),
      taken: logData.taken ? 1 : 0,
      taken_at: logData.taken_at || null,
      skipped: logData.skipped ? 1 : 0
    };

    await db.runAsync(
      `INSERT INTO medication_log (
        id, medication_name, scheduled_time, taken, taken_at, skipped
      ) VALUES (?, ?, ?, ?, ?, ?)`,
      [
        log.id,
        log.medication_name,
        log.scheduled_time,
        log.taken,
        log.taken_at,
        log.skipped
      ]
    );

    return log;
  },

  /**
   * Get recent medication logs
   */
  async getMedicationLogs(limit = 50) {
    const db = await getDatabase();
    const results = await db.getAllAsync(
      'SELECT * FROM medication_log ORDER BY scheduled_time DESC LIMIT ?',
      [limit]
    );
    return results || [];
  },

  /**
   * Update medication intake status (taken / skipped)
   */
  async updateMedicationStatus(id, { taken, taken_at, skipped }) {
    const db = await getDatabase();
    const updates = [];
    const values = [];

    if (taken !== undefined) {
      updates.push('taken = ?');
      values.push(taken ? 1 : 0);
    }
    if (taken_at !== undefined) {
      updates.push('taken_at = ?');
      values.push(taken_at);
    }
    if (skipped !== undefined) {
      updates.push('skipped = ?');
      values.push(skipped ? 1 : 0);
    }

    if (updates.length === 0) return null;

    values.push(id);
    await db.runAsync(
      `UPDATE medication_log SET ${updates.join(', ')} WHERE id = ?`,
      values
    );

    return await db.getFirstAsync('SELECT * FROM medication_log WHERE id = ?', [id]);
  }
};

export default MedicationRepository;
