import { getDatabase } from '../database';
import { generateId } from '../../../utils/idGenerator';

export const FallEventRepository = {
  /**
   * Create a new fall event
   */
  async createFallEvent(eventData) {
    const db = await getDatabase();
    const id = eventData.id || generateId('fall');
    const timestamp = eventData.timestamp || Date.now();

    const event = {
      id,
      timestamp,
      fall_type: eventData.fall_type || 'unclassified',
      cancelled: eventData.cancelled ? 1 : 0,
      latitude: eventData.latitude !== undefined ? eventData.latitude : null,
      longitude: eventData.longitude !== undefined ? eventData.longitude : null,
      room_name: eventData.room_name || null,
      location_source: eventData.location_source || null,
      caregiver_notified: eventData.caregiver_notified ? 1 : 0,
      resolved_at: eventData.resolved_at || null
    };

    await db.runAsync(
      `INSERT INTO fall_events (
        id, timestamp, fall_type, cancelled, latitude, longitude,
        room_name, location_source, caregiver_notified, resolved_at
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      [
        event.id,
        event.timestamp,
        event.fall_type,
        event.cancelled,
        event.latitude,
        event.longitude,
        event.room_name,
        event.location_source,
        event.caregiver_notified,
        event.resolved_at
      ]
    );

    return event;
  },

  /**
   * Get recent fall events
   */
  async getFallEvents(limit = 50) {
    const db = await getDatabase();
    const results = await db.getAllAsync(
      'SELECT * FROM fall_events ORDER BY timestamp DESC LIMIT ?',
      [limit]
    );
    return results || [];
  },

  /**
   * Update fall event status (e.g. cancelled, resolved, caregiver_notified)
   */
  async updateFallEvent(id, updates) {
    const db = await getDatabase();
    const fields = [];
    const values = [];

    for (const [key, val] of Object.entries(updates)) {
      if (key !== 'id') {
        fields.push(`${key} = ?`);
        values.push(typeof val === 'boolean' ? (val ? 1 : 0) : val);
      }
    }

    if (fields.length === 0) return null;

    values.push(id);
    await db.runAsync(
      `UPDATE fall_events SET ${fields.join(', ')} WHERE id = ?`,
      values
    );

    return await db.getFirstAsync('SELECT * FROM fall_events WHERE id = ?', [id]);
  }
};

export default FallEventRepository;
