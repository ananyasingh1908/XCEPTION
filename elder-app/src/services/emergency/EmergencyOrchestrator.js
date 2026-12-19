import { FallEventRepository } from '../database/repositories/FallEventRepository';
import { SyncQueueRepository } from '../database/repositories/SyncQueueRepository';
import { syncService } from '../sync/SyncService';
import { getEmergencyLocationPayload } from './EmergencyLocationHelper';
import { threePhaseVerificationService } from '../ml/ThreePhaseVerificationService';
import { postFallVoiceAnalysis } from '../voice/PostFallVoiceAnalysis';
import { vitalsAggregator } from '../vitals/VitalsAggregator';
import { respiratoryService } from '../vitals/RespiratoryService';

class EmergencyOrchestrator {
  constructor() {
    this.activeAlarm = null;
    this.listeners = new Set();
  }

  init() {
    threePhaseVerificationService.setOnFallConfirmed((eventDetails) => {
      this.handleConfirmedFall(eventDetails);
    });
  }

  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  notifyListeners(data) {
    for (const listener of this.listeners) {
      try {
        listener(data);
      } catch (err) {
        console.warn('Alarm listener error:', err?.message);
      }
    }
  }

  async handleConfirmedFall(eventDetails) {
    console.log('🚨 [EmergencyOrchestrator] Fall Confirmed! Assembling payload & saving to SQLite...');

    // 1. Gather fused location & in-room detection
    const locationData = await getEmergencyLocationPayload();

    // 2. Gather latest vitals snapshot
    const vitalsSnapshot = await vitalsAggregator.getEmergencyVitalsPayload();

    // 3. Save event in local SQLite fall_events table
    const fallRecord = {
      timestamp: Date.now(),
      fall_type: eventDetails.fallType,
      cancelled: 0,
      latitude: locationData.latitude,
      longitude: locationData.longitude,
      room_name: locationData.room,
      location_source: locationData.source,
      caregiver_notified: 0,
      resolved_at: null
    };

    const savedEvent = await FallEventRepository.createFallEvent(fallRecord);

    // 4. Queue for offline-first sync to Firestore with fused location and vitals payload
    await SyncQueueRepository.addToQueue({
      entity_type: 'fall_events',
      entity_id: savedEvent.id,
      operation: 'CREATE',
      payload: {
        ...savedEvent,
        mapsLink: locationData.mapsLink,
        accuracy: locationData.accuracy,
        positionPreference: eventDetails.position,
        vitals: vitalsSnapshot
      }
    });

    // 5. Trigger cloud sync if online
    syncService.processSyncQueue().catch(() => {});

    // 6. Schedule post-fall voice analysis & stillness respiration assessment
    postFallVoiceAnalysis.scheduleAnalysis(savedEvent);
    respiratoryService.assessPostFallRespiration(15000).catch(() => {});

    this.activeAlarm = {
      event: savedEvent,
      location: locationData,
      vitals: vitalsSnapshot,
      details: eventDetails
    };

    this.notifyListeners(this.activeAlarm);

    return this.activeAlarm;
  }

  getActiveAlarm() {
    return this.activeAlarm;
  }

  clearActiveAlarm() {
    this.activeAlarm = null;
    this.notifyListeners(null);
  }
}

export const emergencyOrchestrator = new EmergencyOrchestrator();
export default emergencyOrchestrator;
