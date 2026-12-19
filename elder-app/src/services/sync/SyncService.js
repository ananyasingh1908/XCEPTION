import NetInfo from '@react-native-community/netinfo';
import { doc, setDoc, updateDoc, collection, addDoc } from 'firebase/firestore';
import { db } from '../firebase';
import { SyncQueueRepository } from '../database/repositories/SyncQueueRepository';
import { ElderProfileRepository } from '../database/repositories/ElderProfileRepository';

class SyncService {
  constructor() {
    this.isSyncing = false;
    this.isOnline = false;
    this.listeners = new Set();
    this.unsubscribeNetInfo = null;
  }

  /**
   * Initialize sync service, start network monitoring and attempt initial sync
   */
  init() {
    if (this.unsubscribeNetInfo) {
      return;
    }

    this.unsubscribeNetInfo = NetInfo.addEventListener((state) => {
      const online = Boolean(state.isConnected && state.isInternetReachable !== false);
      const prevOnline = this.isOnline;
      this.isOnline = online;

      this.notifyListeners({
        type: 'CONNECTIVITY_CHANGED',
        isOnline: online,
        details: state
      });

      // Auto-trigger sync when connectivity is restored
      if (online && !prevOnline) {
        this.processSyncQueue().catch((err) => {
          console.warn('Background sync on network recovery failed:', err?.message || err);
        });
      }
    });

    // Check initial state
    NetInfo.fetch().then((state) => {
      this.isOnline = Boolean(state.isConnected && state.isInternetReachable !== false);
      this.notifyListeners({
        type: 'INITIAL_STATE',
        isOnline: this.isOnline
      });
      if (this.isOnline) {
        this.processSyncQueue().catch(() => {});
      }
    });
  }

  /**
   * Subscribe to sync and connectivity status updates
   */
  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  notifyListeners(event) {
    for (const listener of this.listeners) {
      try {
        listener(event);
      } catch (err) {
        console.error('Error in sync listener:', err);
      }
    }
  }

  /**
   * Check if device currently has active internet
   */
  async checkConnectivity() {
    const state = await NetInfo.fetch();
    this.isOnline = Boolean(state.isConnected && state.isInternetReachable !== false);
    return this.isOnline;
  }

  /**
   * High-level method: Save elder profile offline-first, queue sync, and sync if online
   */
  async saveElderProfile(profileData) {
    // 1. Save to SQLite FIRST (Source of truth)
    const savedProfile = await ElderProfileRepository.createProfile(profileData);

    // 2. Add synchronization task to sync_queue
    const queueItem = await SyncQueueRepository.addToQueue({
      entity_type: 'elder_profile',
      entity_id: savedProfile.id,
      operation: 'UPSERT',
      payload: savedProfile
    });

    this.notifyListeners({
      type: 'QUEUE_UPDATED',
      action: 'ADD',
      item: queueItem
    });

    // 3. Attempt immediate sync if online (non-blocking)
    this.processSyncQueue().catch((err) => {
      console.warn('Sync attempt failed, item remains safely in offline queue:', err?.message || err);
    });

    return savedProfile;
  }

  /**
   * Process all pending items in sync_queue sequentially
   */
  async processSyncQueue() {
    if (this.isSyncing) {
      return { status: 'in_progress' };
    }

    const isConnected = await this.checkConnectivity();
    if (!isConnected) {
      this.notifyListeners({ type: 'SYNC_SKIPPED_OFFLINE' });
      return { status: 'offline' };
    }

    this.isSyncing = true;
    this.notifyListeners({ type: 'SYNC_STARTED' });

    try {
      const pendingItems = await SyncQueueRepository.getPendingItems();

      for (const item of pendingItems) {
        let payload = null;
        try {
          payload = typeof item.payload === 'string' ? JSON.parse(item.payload) : item.payload;
        } catch {
          payload = item.payload;
        }

        try {
          // Synchronize specific entity to Firestore
          await this.syncEntityToFirestore(item.entity_type, item.entity_id, item.operation, payload);
          await SyncQueueRepository.markAsSynced(item.id);
        } catch (itemError) {
          console.warn(`Failed to sync item ${item.id} (${item.entity_type}):`, itemError?.message || itemError);
          await SyncQueueRepository.incrementRetry(item.id);
        }
      }

      await SyncQueueRepository.cleanSyncedItems();
      const remainingCount = await SyncQueueRepository.getPendingCount();

      this.notifyListeners({
        type: 'SYNC_COMPLETED',
        remainingCount,
        timestamp: Date.now()
      });

      return { status: 'success', remainingCount };
    } catch (globalError) {
      console.error('Fatal error during sync process:', globalError?.message || globalError);
      this.notifyListeners({
        type: 'SYNC_ERROR',
        error: globalError?.message || 'Synchronization failed'
      });
      return { status: 'error', error: globalError?.message };
    } finally {
      this.isSyncing = false;
    }
  }

  /**
   * Push an individual entity to its corresponding Firestore collection
   */
  async syncEntityToFirestore(entityType, entityId, operation, payload) {
    if (!db) {
      throw new Error('Firestore is not initialized');
    }

    switch (entityType) {
      case 'elder_profile': {
        const elderDocRef = doc(db, 'elders', entityId);
        // Sanitize payload for Firestore
        const firestoreData = {
          ...payload,
          updatedAtFirestore: new Date().toISOString()
        };
        await setDoc(elderDocRef, firestoreData, { merge: true });
        break;
      }

      case 'fall_events': {
        const fallDocRef = doc(db, 'fallEvents', entityId);
        await setDoc(fallDocRef, { ...payload, syncedAt: new Date().toISOString() }, { merge: true });
        break;
      }

      case 'medication_log': {
        const medDocRef = doc(db, 'medicationLogs', entityId);
        await setDoc(medDocRef, { ...payload, syncedAt: new Date().toISOString() }, { merge: true });
        break;
      }

      case 'meal_log': {
        const mealDocRef = doc(db, 'mealLogs', entityId);
        await setDoc(mealDocRef, { ...payload, syncedAt: new Date().toISOString() }, { merge: true });
        break;
      }

      case 'water_log': {
        const waterDocRef = doc(db, 'waterLogs', entityId);
        await setDoc(waterDocRef, { ...payload, syncedAt: new Date().toISOString() }, { merge: true });
        break;
      }

      case 'room_fingerprints': {
        const roomDocRef = doc(db, 'roomFingerprints', entityId);
        await setDoc(roomDocRef, { ...payload, syncedAt: new Date().toISOString() }, { merge: true });
        break;
      }

      default:
        console.warn(`Unrecognized entity type for synchronization: ${entityType}`);
        break;
    }
  }

  destroy() {
    if (this.unsubscribeNetInfo) {
      this.unsubscribeNetInfo();
      this.unsubscribeNetInfo = null;
    }
    this.listeners.clear();
  }
}

export const syncService = new SyncService();
export default syncService;
