import { SecureStorageService } from '../secureStorage';

export const POSITION_OPTIONS = [
  'Hip pocket',
  'Leg pocket',
  'Shirt pocket',
  'Bag or purse',
  'Table nearby',
  'Varies'
];

class PhonePositionService {
  constructor() {
    this.currentPosition = 'Hip pocket';
    this.isAutoDetectEnabled = true;
    this.stationaryCount = 0;
    this.listeners = new Set();
  }

  async init() {
    try {
      const saved = await SecureStorageService.getItem('PHONE_POSITION_PREF');
      if (saved && POSITION_OPTIONS.includes(saved)) {
        this.currentPosition = saved;
      }
    } catch {
      this.currentPosition = 'Hip pocket';
    }
  }

  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  notifyListeners() {
    for (const listener of this.listeners) {
      try {
        listener(this.currentPosition);
      } catch (err) {
        console.warn('Position listener error:', err?.message);
      }
    }
  }

  async setPositionPreference(position) {
    if (!POSITION_OPTIONS.includes(position)) {
      throw new Error(`Invalid position: ${position}`);
    }
    this.currentPosition = position;
    await SecureStorageService.setItem('PHONE_POSITION_PREF', position);
    this.notifyListeners();
    return position;
  }

  getCurrentPosition() {
    return this.currentPosition;
  }

  /**
   * Position Multiplier for Impact Threshold Tuning
   */
  getPositionMultiplier() {
    switch (this.currentPosition) {
      case 'Hip pocket':
        return 1.0;
      case 'Leg pocket':
        return 0.85;
      case 'Shirt pocket':
        return 0.95;
      case 'Bag or purse':
        return 0.75;
      case 'Table nearby':
        return 0.0; // Disable motion trigger when resting on table
      case 'Varies':
      default:
        return 0.9;
    }
  }

  /**
   * Auto-detect position from orientation & motion signatures
   */
  autoDetectPosition(acc, angularVelocity, isStill) {
    if (!this.isAutoDetectEnabled) return this.currentPosition;

    const { x = 0, y = 0, z = 1 } = acc || {};

    // 1. Stationary on flat surface (Table nearby)
    if (isStill && Math.abs(z) > 0.9 && angularVelocity < 0.05) {
      this.stationaryCount++;
      if (this.stationaryCount > 30) { // ~3 seconds still
        if (this.currentPosition !== 'Table nearby') {
          this.currentPosition = 'Table nearby';
          this.notifyListeners();
        }
      }
    } else {
      this.stationaryCount = 0;

      // 2. Vertical orientation while walking/moving -> Pocket
      if (Math.abs(y) > 0.75 && angularVelocity > 0.1) {
        if (this.currentPosition === 'Table nearby' || this.currentPosition === 'Bag or purse') {
          this.currentPosition = 'Hip pocket';
          this.notifyListeners();
        }
      }
      // 3. Horizontal orientation with movement -> Bag/purse
      else if (Math.abs(z) > 0.6 && angularVelocity > 0.3) {
        if (this.currentPosition === 'Table nearby') {
          this.currentPosition = 'Bag or purse';
          this.notifyListeners();
        }
      }
    }

    return this.currentPosition;
  }

  /**
   * Process natural voice commands in English / Hindi
   */
  handleVoiceCommand(transcript) {
    if (!transcript) return false;
    const lower = transcript.toLowerCase();

    if (lower.includes('in my bag') || lower.includes('bag mein') || lower.includes('purse')) {
      this.setPositionPreference('Bag or purse');
      return true;
    }
    if (lower.includes('pocket') || lower.includes('jeb mein')) {
      this.setPositionPreference('Hip pocket');
      return true;
    }
    if (lower.includes('table') || lower.includes('table par')) {
      this.setPositionPreference('Table nearby');
      return true;
    }
    return false;
  }
}

export const phonePositionService = new PhonePositionService();
export default phonePositionService;
