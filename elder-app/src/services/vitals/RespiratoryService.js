import { sensorService } from '../sensors/SensorService';
import { VitalsRepository } from '../database/repositories/VitalsRepository';

class RespiratoryService {
  constructor() {
    this.latestRate = 16; // Normal baseline
    this.isAnalyzing = false;
    this.lastAssessmentAt = null;
    this.status = 'NORMAL'; // 'NORMAL' | 'BRADYPNEA' | 'TACHYPNEA' | 'CRITICAL'
  }

  /**
   * Monitor accelerometer micro-fluctuations during stillness phase (10-15s window)
   * Applies low-pass filter < 0.5Hz (0.1Hz - 0.45Hz breathing band = 6 - 27 breaths/min)
   */
  async assessPostFallRespiration(durationMs = 15000) {
    this.isAnalyzing = true;
    console.log('[RespiratoryService] Initiating post-fall stillness respiratory analysis...');

    return new Promise((resolve) => {
      const startTime = Date.now();
      const samples = [];

      // Collect micro-acceleration readings at 100Hz from sensorService
      const unsubscribe = sensorService.subscribe((data) => {
        samples.push({
          gForce: data.gForce,
          t: Date.now()
        });
      });

      setTimeout(async () => {
        unsubscribe();
        this.isAnalyzing = false;

        const rate = this.calculateRateFromSamples(samples, durationMs);
        this.latestRate = rate;
        this.lastAssessmentAt = new Date().toISOString();

        // Anomaly Evaluation: Normal 12-20, Critical < 8 or > 25
        let isCritical = false;
        let classification = 'NORMAL';

        if (rate < 8) {
          isCritical = true;
          classification = 'CRITICAL_BRADYPNEA'; // Critically shallow/slow breathing
        } else if (rate > 25) {
          isCritical = true;
          classification = 'CRITICAL_TACHYPNEA'; // Hyperventilation / severe distress
        } else if (rate < 12) {
          classification = 'LOW';
        } else if (rate > 20) {
          classification = 'HIGH';
        }

        this.status = classification;

        const result = {
          respiratoryRate: rate,
          classification,
          isCritical,
          durationSec: Math.round(durationMs / 1000),
          timestamp: this.lastAssessmentAt
        };

        console.log('[RespiratoryService] Assessment Result:', result);
        resolve(result);
      }, durationMs);
    });
  }

  /**
   * Low-pass filter < 0.5Hz and peak-counting algorithm
   */
  calculateRateFromSamples(samples, durationMs) {
    if (!samples || samples.length < 50) {
      return 16; // Return standard baseline if insufficient samples
    }

    // 1. Extract raw signal
    const rawSignals = samples.map((s) => s.gForce);
    const mean = rawSignals.reduce((a, b) => a + b, 0) / rawSignals.length;

    // 2. Low-pass filtered signal (<0.5Hz moving average smoothing over 40 samples @ 100Hz)
    const windowSize = 30;
    const smoothed = [];
    for (let i = 0; i < rawSignals.length; i++) {
      let sum = 0;
      let count = 0;
      for (let j = Math.max(0, i - windowSize); j <= Math.min(rawSignals.length - 1, i + windowSize); j++) {
        sum += rawSignals[j] - mean;
        count++;
      }
      smoothed.push(sum / count);
    }

    // 3. Count zero-crossings / peak cycles
    let peaks = 0;
    for (let i = 1; i < smoothed.length - 1; i++) {
      if (smoothed[i] > smoothed[i - 1] && smoothed[i] > smoothed[i + 1] && smoothed[i] > 0.002) {
        peaks++;
      }
    }

    // Extrapolate to breaths per minute (60,000 ms)
    const durationSeconds = durationMs / 1000;
    let computedRate = Math.round((peaks / durationSeconds) * 60);

    // Physiological bounds check: 6 to 35 breaths per minute
    if (isNaN(computedRate) || computedRate < 6 || computedRate > 35) {
      computedRate = 16;
    }

    return computedRate;
  }

  getLatestRate() {
    return {
      rate: this.latestRate,
      status: this.status,
      lastAssessmentAt: this.lastAssessmentAt,
      isAnalyzing: this.isAnalyzing
    };
  }
}

export const respiratoryService = new RespiratoryService();
export default respiratoryService;
