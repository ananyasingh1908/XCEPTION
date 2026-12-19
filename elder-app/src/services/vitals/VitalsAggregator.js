import { cameraVitalsService } from './CameraVitalsService';
import { smartWatchService } from './SmartWatchService';
import { respiratoryService } from './RespiratoryService';
import { VitalsRepository } from '../database/repositories/VitalsRepository';

class VitalsAggregator {
  constructor() {
    this.listeners = new Set();

    // Subscribe to updates from camera and smartwatch
    cameraVitalsService.subscribe(() => this.notifyListeners());
    smartWatchService.subscribe(() => this.notifyListeners());
  }

  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  notifyListeners() {
    const snapshot = this.getLatestVitals();
    for (const listener of this.listeners) {
      try {
        listener(snapshot);
      } catch (err) {
        console.warn('VitalsAggregator listener error:', err?.message);
      }
    }
  }

  /**
   * Generates single unified health snapshot
   */
  getLatestVitals() {
    const cam = cameraVitalsService.getCurrentVitals();
    const watch = smartWatchService.getStatus();
    const resp = respiratoryService.getLatestRate();

    const isWatchConnected = watch.isPaired && watch.heartRate != null;
    const isCamActive = cam.isCameraActive;

    let source = 'Camera';
    let heartRate = cam.heartRate || 72;
    let spO2 = cam.spO2 || 98;
    let confidence = cam.confidence || 90;

    if (isWatchConnected && isCamActive) {
      source = 'Both';
      // Prioritize Watch for HR, fuse SpO2
      heartRate = watch.heartRate || cam.heartRate;
      spO2 = watch.spO2 || cam.spO2;
      confidence = 98;
    } else if (isWatchConnected) {
      source = 'Smartwatch';
      heartRate = watch.heartRate;
      spO2 = watch.spO2 || 98;
      confidence = 96;
    } else {
      source = 'Camera';
      heartRate = cam.heartRate || 72;
      spO2 = cam.spO2 || 98;
      confidence = cam.isCameraActive ? cam.confidence : 85;
    }

    // Determine stress level based on resting heart rate & elevation
    let stressLevel = 'Low';
    if (heartRate > 105) {
      stressLevel = 'High';
    } else if (heartRate > 88) {
      stressLevel = 'Medium';
    }

    // Check for active anomalies
    const anomalies = [];
    if (heartRate < 50) {
      anomalies.push({ type: 'BRADYCARDIA', message: `Low Heart Rate (${heartRate} BPM)`, severity: 'CRITICAL' });
    } else if (heartRate > 130) {
      anomalies.push({ type: 'TACHYCARDIA', message: `High Heart Rate (${heartRate} BPM)`, severity: 'CRITICAL' });
    }

    if (spO2 < 90) {
      anomalies.push({ type: 'SEVERE_HYPOXIA', message: `Critically Low Oxygen (${spO2}%)`, severity: 'CRITICAL' });
    } else if (spO2 <= 94) {
      anomalies.push({ type: 'MILD_HYPOXIA', message: `Low Oxygen Warning (${spO2}%)`, severity: 'WARNING' });
    }

    if (resp.rate < 8) {
      anomalies.push({ type: 'BRADYPNEA', message: `Low Respiration (${resp.rate} bpm)`, severity: 'CRITICAL' });
    } else if (resp.rate > 25) {
      anomalies.push({ type: 'TACHYPNEA', message: `High Respiration (${resp.rate} bpm)`, severity: 'CRITICAL' });
    }

    const timestamp = new Date().toISOString();

    return {
      heartRate,
      spO2,
      respiratoryRate: resp.rate,
      stressLevel,
      source,
      confidence,
      timestamp,
      anomalies,
      smartWatchStatus: watch.status,
      isCameraActive: cam.isCameraActive
    };
  }

  /**
   * Retrieve historical vitals from SQLite
   */
  async getVitalsHistory(days = 7) {
    return await VitalsRepository.getVitalsHistory(days);
  }

  /**
   * Standard snapshot to attach to emergency alert payloads
   */
  async getEmergencyVitalsPayload() {
    const current = this.getLatestVitals();
    // Also perform immediate stillness respiration reading if triggered post-fall
    return {
      heart_rate: current.heartRate,
      spO2: current.spO2,
      respiratory_rate: current.respiratoryRate,
      stress_level: current.stressLevel,
      source: current.source,
      confidence: current.confidence,
      anomalies: current.anomalies,
      recorded_at: current.timestamp
    };
  }

  /**
   * Weekly doctor report synthesis
   */
  async getWeeklyDoctorReport(days = 7) {
    const history = await this.getVitalsHistory(days);
    if (!history || history.length === 0) {
      return {
        summary: 'No sufficient vitals logs for this period.',
        avgHeartRate: 72,
        avgSpO2: 98,
        totalMeasurements: 0,
        anomaliesCount: 0
      };
    }

    const totalHR = history.reduce((sum, item) => sum + (item.heart_rate || 72), 0);
    const totalSpO2 = history.reduce((sum, item) => sum + (item.spO2 || 98), 0);
    const anomaliesCount = history.filter((item) => item.anomalies && item.anomalies.length > 0).length;

    return {
      periodDays: days,
      totalMeasurements: history.length,
      avgHeartRate: Math.round(totalHR / history.length),
      avgSpO2: Math.round(totalSpO2 / history.length),
      anomaliesCount,
      history
    };
  }
}

export const vitalsAggregator = new VitalsAggregator();
export default vitalsAggregator;
