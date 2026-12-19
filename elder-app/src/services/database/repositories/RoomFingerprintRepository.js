import { getDatabase } from '../database';
import { generateId } from '../../../utils/idGenerator';

export const RoomFingerprintRepository = {
  /**
   * Save or update a room RF fingerprint
   */
  async saveFingerprint(fingerprintData) {
    const db = await getDatabase();
    const id = fingerprintData.id || generateId('rf');
    const roomName = fingerprintData.room_name || '';
    const rssiData = typeof fingerprintData.rssi_data === 'object'
      ? JSON.stringify(fingerprintData.rssi_data)
      : (fingerprintData.rssi_data || '{}');

    await db.runAsync(
      `INSERT OR REPLACE INTO room_fingerprints (id, room_name, rssi_data)
       VALUES (?, ?, ?)`,
      [id, roomName, rssiData]
    );

    return {
      id,
      room_name: roomName,
      rssi_data: rssiData
    };
  },

  /**
   * Get all registered room fingerprints
   */
  async getFingerprints() {
    const db = await getDatabase();
    const results = await db.getAllAsync(
      'SELECT * FROM room_fingerprints ORDER BY room_name ASC'
    );
    return results.map(row => ({
      ...row,
      rssi_data: (() => {
        try {
          return JSON.parse(row.rssi_data);
        } catch {
          return {};
        }
      })()
    }));
  },

  /**
   * Get fingerprint for specific room
   */
  async getFingerprintByRoom(roomName) {
    const db = await getDatabase();
    const row = await db.getFirstAsync(
      'SELECT * FROM room_fingerprints WHERE room_name = ?',
      [roomName]
    );
    if (!row) return null;
    return {
      ...row,
      rssi_data: (() => {
        try {
          return JSON.parse(row.rssi_data);
        } catch {
          return {};
        }
      })()
    };
  }
};

export default RoomFingerprintRepository;
