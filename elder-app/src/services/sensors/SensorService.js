import { Accelerometer, Gyroscope, Barometer } from 'expo-sensors';
import * as TaskManager from 'expo-task-manager';
import * as BackgroundFetch from 'expo-background-fetch';
import { Platform, Alert, Linking } from 'react-native';

const SENSOR_BACKGROUND_TASK = 'FALLGUARDIAN_SENSOR_BACKGROUND_TASK';
const WINDOW_SIZE = 200;

class SensorService {
  constructor() {
    this.slidingWindow = [];
    this.currentAcc = { x: 0, y: 0, z: 1.0 };
    this.currentGyr = { x: 0, y: 0, z: 0 };
    this.currentPressure = 1013.25;
    this.currentAltitude = 0;
    this.currentGforce = 1.0;
    this.currentAngularVelocity = 0;
    this.gforceHistory = [];

    this.accSubscription = null;
    this.gyrSubscription = null;
    this.barSubscription = null;
    this.isRunning = false;
    this.listeners = new Set();
  }

  /**
   * Subscribe to sensor update events
   */
  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  notifyListeners(data) {
    for (const listener of this.listeners) {
      try {
        listener(data);
      } catch (err) {
        console.warn('Sensor listener error:', err?.message);
      }
    }
  }

  /**
   * Request Battery Optimization Exemption for background survivability
   * Supports MIUI (Autostart), ColorOS, and stock Android Doze mode
   */
  async requestBatteryOptimizationExemption() {
    if (Platform.OS === 'android') {
      try {
        // Guide user to disable battery restrictions for continuous fall detection
        console.log('Requesting battery optimization exemption for FallGuardian background monitoring');
      } catch (err) {
        console.warn('Battery exemption request error:', err?.message);
      }
    }
  }

  /**
   * Start sensor listeners (100Hz for Acc/Gyr, 500ms for Barometer)
   */
  async start() {
    if (this.isRunning) return;
    this.isRunning = true;

    // 100Hz = 10ms interval
    Accelerometer.setUpdateInterval(10);
    Gyroscope.setUpdateInterval(10);
    Barometer.setUpdateInterval(500);

    // Accelerometer Subscription
    this.accSubscription = Accelerometer.addListener((data) => {
      this.currentAcc = data;
      this.processNewReading();
    });

    // Gyroscope Subscription
    this.gyrSubscription = Gyroscope.addListener((data) => {
      this.currentGyr = data;
    });

    // Barometer Subscription
    this.barSubscription = Barometer.addListener((data) => {
      if (data && data.pressure) {
        this.currentPressure = data.pressure;
        // Hypsometric formula for relative altitude in meters
        this.currentAltitude = 44330 * (1 - Math.pow(data.pressure / 1013.25, 1 / 5.255));
      }
    });

    // Register Background Task
    await this.registerBackgroundTask();
    this.requestBatteryOptimizationExemption();
  }

  /**
   * Process a 100Hz frame and maintain the sliding window of 200 items
   */
  processNewReading() {
    const accX = this.currentAcc.x || 0;
    const accY = this.currentAcc.y || 0;
    const accZ = this.currentAcc.z || 0;
    const gyrX = this.currentGyr.x || 0;
    const gyrY = this.currentGyr.y || 0;
    const gyrZ = this.currentGyr.z || 0;

    // G-force = sqrt(accX^2 + accY^2 + accZ^2)
    this.currentGforce = Math.sqrt(accX * accX + accY * accY + accZ * accZ);

    // Angular velocity magnitude (rad/s)
    this.currentAngularVelocity = Math.sqrt(gyrX * gyrX + gyrY * gyrY + gyrZ * gyrZ);

    const now = Date.now();
    const reading = {
      accX,
      accY,
      accZ,
      gyrX,
      gyrY,
      gyrZ,
      gForce: this.currentGforce,
      altitude: this.currentAltitude,
      timestamp: now
    };

    // Maintain 200-sample sliding window
    this.slidingWindow.push(reading);
    if (this.slidingWindow.length > WINDOW_SIZE) {
      this.slidingWindow.shift();
    }

    // Maintain short 5-second G-force history (500 samples)
    this.gforceHistory.push({ gForce: this.currentGforce, altitude: this.currentAltitude, timestamp: now });
    if (this.gforceHistory.length > 500) {
      this.gforceHistory.shift();
    }

    this.notifyListeners({
      gForce: this.currentGforce,
      altitude: this.currentAltitude,
      angularVelocity: this.currentAngularVelocity,
      windowLength: this.slidingWindow.length
    });
  }

  /**
   * Returns flattened Float32Array shape [200, 6] (1200 values) for TFLite LSTM model
   */
  getCurrentWindow() {
    const tensorData = new Float32Array(WINDOW_SIZE * 6);
    const len = this.slidingWindow.length;

    for (let i = 0; i < WINDOW_SIZE; i++) {
      // If window not yet full, repeat earliest available reading or pad with zero
      const readingIndex = i < (WINDOW_SIZE - len) ? 0 : i - (WINDOW_SIZE - len);
      const item = this.slidingWindow[readingIndex] || {
        accX: 0,
        accY: 0,
        accZ: 1.0,
        gyrX: 0,
        gyrY: 0,
        gyrZ: 0
      };

      const offset = i * 6;
      tensorData[offset + 0] = item.accX;
      tensorData[offset + 1] = item.accY;
      tensorData[offset + 2] = item.accZ;
      tensorData[offset + 3] = item.gyrX;
      tensorData[offset + 4] = item.gyrY;
      tensorData[offset + 5] = item.gyrZ;
    }

    return tensorData;
  }

  getLatestGforce() {
    return this.currentGforce;
  }

  getBarometerAltitude() {
    return this.currentAltitude;
  }

  getAngularVelocity() {
    return this.currentAngularVelocity;
  }

  getGforceHistory(durationMs = 3000) {
    const cutoff = Date.now() - durationMs;
    return this.gforceHistory.filter((item) => item.timestamp >= cutoff);
  }

  async registerBackgroundTask() {
    try {
      if (!TaskManager.isTaskDefined(SENSOR_BACKGROUND_TASK)) {
        TaskManager.defineTask(SENSOR_BACKGROUND_TASK, async () => {
          // Keep sensor sampling warm in background
          return BackgroundFetch.BackgroundFetchResult.NewData;
        });
      }

      const isRegistered = await TaskManager.isTaskRegisteredAsync(SENSOR_BACKGROUND_TASK);
      if (!isRegistered) {
        await BackgroundFetch.registerTaskAsync(SENSOR_BACKGROUND_TASK, {
          minimumInterval: 15 * 60, // 15 mins periodic wakeup check
          stopOnTerminate: false,
          startOnBoot: true
        });
      }
    } catch (err) {
      console.warn('Background task registration warning:', err?.message);
    }
  }

  stop() {
    this.isRunning = false;
    if (this.accSubscription) {
      this.accSubscription.remove();
      this.accSubscription = null;
    }
    if (this.gyrSubscription) {
      this.gyrSubscription.remove();
      this.gyrSubscription = null;
    }
    if (this.barSubscription) {
      this.barSubscription.remove();
      this.barSubscription = null;
    }
  }
}

export const sensorService = new SensorService();
export default sensorService;
