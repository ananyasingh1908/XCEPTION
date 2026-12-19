import { getDatabase } from '../database';
import { generateId } from '../../../utils/idGenerator';

export const SyncQueueRepository = {
  /**
   * Add a synchronization task to sync_queue
   */
  async addToQueue({ entity_type, entity_id, operation, payload }) {
    const db = await getDatabase();
    const id = generateId('sync');
    const createdAt = Date.now();
    const payloadStr = typeof payload === 'object' ? JSON.stringify(payload) : String(payload);

    await db.runAsync(
      `INSERT INTO sync_queue (
        id, entity_type, entity_id, operation, payload, created_at, retry_count, synced
      ) VALUES (?, ?, ?, ?, ?, ?, 0, 0)`,
      [id, entity_type, entity_id, operation, payloadStr, createdAt]
    );

    return {
      id,
      entity_type,
      entity_id,
      operation,
      payload: payloadStr,
      created_at: createdAt,
      retry_count: 0,
      synced: 0
    };
  },

  /**
   * Retrieve all unsynced items sorted by creation time
   */
  async getPendingItems() {
    const db = await getDatabase();
    const results = await db.getAllAsync(
      'SELECT * FROM sync_queue WHERE synced = 0 ORDER BY created_at ASC'
    );
    return results || [];
  },

  /**
   * Mark an item as successfully synchronized
   */
  async markAsSynced(id) {
    const db = await getDatabase();
    await db.runAsync(
      'UPDATE sync_queue SET synced = 1 WHERE id = ?',
      [id]
    );
  },

  /**
   * Increment retry count and keep in queue
   */
  async incrementRetry(id) {
    const db = await getDatabase();
    await db.runAsync(
      'UPDATE sync_queue SET retry_count = retry_count + 1 WHERE id = ?',
      [id]
    );
  },

  /**
   * Get count of pending sync items
   */
  async getPendingCount() {
    const db = await getDatabase();
    const result = await db.getFirstAsync(
      'SELECT COUNT(*) as count FROM sync_queue WHERE synced = 0'
    );
    return result?.count || 0;
  },

  /**
   * Clean up already synced records older than 24 hours
   */
  async cleanSyncedItems() {
    const db = await getDatabase();
    const oneDayAgo = Date.now() - 24 * 60 * 60 * 1000;
    await db.runAsync(
      'DELETE FROM sync_queue WHERE synced = 1 AND created_at < ?',
      [oneDayAgo]
    );
  }
};

export default SyncQueueRepository;
