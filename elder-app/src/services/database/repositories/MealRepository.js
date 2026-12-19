import { getDatabase } from '../database';
import { generateId } from '../../../utils/idGenerator';

export const MealRepository = {
  /**
   * Add a meal log record
   */
  async addMealLog(mealData) {
    const db = await getDatabase();
    const id = mealData.id || generateId('meal');
    const loggedAt = mealData.logged_at || new Date().toISOString();

    const log = {
      id,
      meal_type: mealData.meal_type || 'meal',
      logged_at: loggedAt,
      voice_logged: mealData.voice_logged ? 1 : 0
    };

    await db.runAsync(
      `INSERT INTO meal_log (id, meal_type, logged_at, voice_logged)
       VALUES (?, ?, ?, ?)`,
      [log.id, log.meal_type, log.logged_at, log.voice_logged]
    );

    return log;
  },

  /**
   * Get recent meal logs
   */
  async getMealLogs(limit = 50) {
    const db = await getDatabase();
    const results = await db.getAllAsync(
      'SELECT * FROM meal_log ORDER BY logged_at DESC LIMIT ?',
      [limit]
    );
    return results || [];
  }
};

export default MealRepository;
