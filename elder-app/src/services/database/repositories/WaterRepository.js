import { getDatabase } from '../database';
import { generateId } from '../../../utils/idGenerator';

export const WaterRepository = {
  /**
   * Add a water intake log record
   */
  async addWaterLog(waterData = {}) {
    const db = await getDatabase();
    const id = waterData.id || generateId('water');
    const loggedAt = waterData.logged_at || new Date().toISOString();

    const log = {
      id,
      logged_at: loggedAt
    };

    await db.runAsync(
      'INSERT INTO water_log (id, logged_at) VALUES (?, ?)',
      [log.id, log.logged_at]
    );

    return log;
  },

  /**
   * Get recent water intake logs
   */
  async getWaterLogs(limit = 50) {
    const db = await getDatabase();
    const results = await db.getAllAsync(
      'SELECT * FROM water_log ORDER BY logged_at DESC LIMIT ?',
      [limit]
    );
    return results || [];
  }
};

export default WaterRepository;
