import { getDatabase } from '../database';

const VALID_SOURCES = ['GPS', 'WiFi', 'Cell', 'Fused', 'Cached'];

export const LocationRepository = {
  /**
   * Save a location record to location_cache
   */
  async saveLocation(locationData) {
    const db = await getDatabase();
    const timestamp = locationData.timestamp || Date.now();
    const source = VALID_SOURCES.includes(locationData.source) ? locationData.source : 'Cached';

    const result = await db.runAsync(
      `INSERT INTO location_cache (latitude, longitude, accuracy, source, timestamp)
       VALUES (?, ?, ?, ?, ?)`,
      [
        locationData.latitude,
        locationData.longitude,
        locationData.accuracy !== undefined ? locationData.accuracy : null,
        source,
        timestamp
      ]
    );

    return {
      id: result.lastInsertRowId,
      latitude: locationData.latitude,
      longitude: locationData.longitude,
      accuracy: locationData.accuracy,
      source,
      timestamp
    };
  },

  /**
   * Get the most recent cached location
   */
  async getLatestLocation() {
    const db = await getDatabase();
    const result = await db.getFirstAsync(
      'SELECT * FROM location_cache ORDER BY timestamp DESC LIMIT 1'
    );
    return result || null;
  },

  /**
   * Get recent location history
   */
  async getLocationHistory(limit = 20) {
    const db = await getDatabase();
    const results = await db.getAllAsync(
      'SELECT * FROM location_cache ORDER BY timestamp DESC LIMIT ?',
      [limit]
    );
    return results || [];
  }
};

export default LocationRepository;
