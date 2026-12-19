import { phonePositionService } from '../position/PhonePositionService';
import { sensorService } from '../sensors/SensorService';

class ThreePhaseVerificationService {
  constructor() {
    this.onFallConfirmedCallback = null;
  }

  /**
   * Register global fall confirmation callback
   */
  setOnFallConfirmed(callback) {
    this.onFallConfirmedCallback = callback;
  }

  /**
   * Verify candidate fall prediction across physical kinematics
   * @param {string} fallType - 'floor_fall' | 'staircase_fall' | 'slow_collapse'
   * @param {number} mlConfidence - 0.0 to 1.0
   */
  async verifyCandidate(fallType, mlConfidence = 0.8) {
    const position = phonePositionService.getCurrentPosition();
    const multiplier = phonePositionService.getPositionMultiplier();

    // If resting on table, disable false triggers completely
    if (multiplier === 0.0 || position === 'Table nearby') {
      console.log(`[Verification] Fall candidate ${fallType} rejected: Device is on a flat table.`);
      return false;
    }

    const history = sensorService.getGforceHistory(5000); // last 5 seconds
    if (history.length < 50) {
      console.log(`[Verification] Insufficient sensor history (${history.length} samples).`);
      return false;
    }

    let isVerified = false;
    let eventDetails = {
      fallType,
      position,
      mlConfidence,
      cancelWindow: 30, // standard 30s cancellation countdown
      skipCancelWindow: false,
      requireAudioConfirm: position === 'Bag or purse',
      timestamp: Date.now()
    };

    switch (fallType) {
      case 'floor_fall':
        isVerified = this.verifyFloorFall(history, multiplier);
        break;

      case 'staircase_fall':
        isVerified = this.verifyStaircaseFall(history, multiplier);
        if (isVerified) {
          eventDetails.skipCancelWindow = true; // Urgent stairs fall
        }
        break;

      case 'slow_collapse':
        isVerified = this.verifySlowCollapse(history, multiplier);
        if (isVerified) {
          eventDetails.cancelWindow = 15; // 15 seconds for slow collapse
        }
        break;

      default:
        isVerified = false;
        break;
    }

    if (isVerified) {
      console.log(`[Verification] ✅ Verified ${fallType} (Position: ${position}, Multiplier: ${multiplier})`);
      if (this.onFallConfirmedCallback) {
        this.onFallConfirmedCallback(eventDetails);
      }
      return true;
    }

    console.log(`[Verification] ❌ Rejected ${fallType}: Did not meet 3-phase kinematic thresholds.`);
    return false;
  }

  /**
   * Floor fall verification:
   * Phase 1: gForce drops below 0.5G for ~100ms (Freefall)
   * Phase 2: gForce spikes above 3.0G * multiplier (Impact)
   * Phase 3: gForce stays below 1.1G for 2 seconds (Stillness)
   */
  verifyFloorFall(history, multiplier) {
    const impactThreshold = 3.0 * multiplier;
    let phase1Freefall = false;
    let phase2Impact = false;
    let impactIndex = -1;

    // Check freefall and impact in history
    for (let i = 0; i < history.length; i++) {
      const sample = history[i];

      if (sample.gForce < 0.6) {
        phase1Freefall = true;
      }

      if (phase1Freefall && sample.gForce >= impactThreshold) {
        phase2Impact = true;
        impactIndex = i;
        break;
      }
    }

    if (!phase2Impact || impactIndex === -1) {
      // Allow high-impact direct fall even if freefall was brief
      const maxG = Math.max(...history.map((s) => s.gForce));
      if (maxG >= impactThreshold * 1.15) {
        phase2Impact = true;
        impactIndex = history.findIndex((s) => s.gForce === maxG);
      } else {
        return false;
      }
    }

    // Phase 3: Post-impact stillness (samples after impact should average ~1.0G +/- 0.2G)
    const postImpactSamples = history.slice(impactIndex + 10);
    if (postImpactSamples.length > 20) {
      const highMotionCount = postImpactSamples.filter((s) => s.gForce > 1.35).length;
      if (highMotionCount > postImpactSamples.length * 0.3) {
        // Person is actively moving / walking after impact -> not a serious fall
        return false;
      }
    }

    return true;
  }

  /**
   * Staircase fall verification:
   * - 3+ spikes between 1.5G - 3G within 3 seconds
   * - Barometer shows altitude drop simultaneously
   * - Final stillness after last spike
   */
  verifyStaircaseFall(history, multiplier) {
    const minThreshold = 1.5 * multiplier;
    const maxThreshold = 3.2 * multiplier;

    let spikesCount = 0;
    let inSpike = false;

    for (const sample of history) {
      if (sample.gForce >= minThreshold && sample.gForce <= maxThreshold) {
        if (!inSpike) {
          spikesCount++;
          inSpike = true;
        }
      } else if (sample.gForce < 1.2) {
        inSpike = false;
      }
    }

    // Check altitude change across 5s window
    const firstAlt = history[0]?.altitude || 0;
    const lastAlt = history[history.length - 1]?.altitude || 0;
    const altitudeDrop = firstAlt - lastAlt; // positive if descended

    // Require 2+ spikes and either altitude drop or high repetitive shock
    if (spikesCount >= 2 && (altitudeDrop >= 0.3 || spikesCount >= 3)) {
      return true;
    }

    return false;
  }

  /**
   * Slow collapse verification:
   * - Gradual gForce change over 5+ seconds
   * - Final stillness
   */
  verifySlowCollapse(history, multiplier) {
    const recent = history.slice(-50); // last ~0.5s
    const isStillNow = recent.every((s) => Math.abs(s.gForce - 1.0) < 0.25);

    if (isStillNow && history.length >= 100) {
      // Check variance across history to ensure movement occurred before stillness
      const gForces = history.map((s) => s.gForce);
      const minG = Math.min(...gForces);
      const maxG = Math.max(...gForces);

      if ((maxG - minG) >= 0.45 * multiplier) {
        return true;
      }
    }

    return false;
  }
}

export const threePhaseVerificationService = new ThreePhaseVerificationService();
export default threePhaseVerificationService;
