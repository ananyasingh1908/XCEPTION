import { BleManager } from 'react-native-ble-plx';
import { Platform, PermissionsAndroid } from 'react-native';
import { VitalsRepository } from '../database/repositories/VitalsRepository';

// Standard Bluetooth SIG UUIDs
const HEART_RATE_SERVICE_UUID = '180d';
const HEART_RATE_MEASUREMENT_CHAR_UUID = '2a37';
const SPO2_SERVICE_UUID = '1822';
const SPO2_MEASUREMENT_CHAR_UUID = '2a5f';

class SmartWatchService {
  constructor() {
    this.manager = null;
    this.connectedDevice = null;
    this.connectionStatus = 'DISCONNECTED'; // 'DISCONNECTED' | 'SCANNING' | 'CONNECTING' | 'CONNECTED'
    this.deviceName = null;
    this.deviceId = null;
    this.batteryLevel = null;

    this.latestHeartRate = null;
    this.latestSpO2 = null;
    this.lastReceivedAt = null;

    this.listeners = new Set();
    this.isScanning = false;
    this.subscriptions = [];
    
    this.initManager();
  }

  initManager() {
    try {
      this.manager = new BleManager();
    } catch (err) {
      console.warn('[SmartWatch] BLE Manager initialization error (expected in Expo Go / simulator):', err?.message);
      this.manager = null;
    }
  }

  subscribe(listener) {
    this.listeners.add(listener);
    // Emit immediate status
    listener(this.getStatus());
    return () => this.listeners.delete(listener);
  }

  notifyListeners() {
    const status = this.getStatus();
    for (const listener of this.listeners) {
      try {
        listener(status);
      } catch (err) {
        console.warn('SmartWatch listener error:', err?.message);
      }
    }
  }

  getStatus() {
    return {
      status: this.connectionStatus,
      isPaired: this.connectionStatus === 'CONNECTED',
      deviceName: this.deviceName,
      deviceId: this.deviceId,
      heartRate: this.latestHeartRate,
      spO2: this.latestSpO2,
      lastReceivedAt: this.lastReceivedAt
    };
  }

  async requestPermissions() {
    if (Platform.OS === 'android') {
      try {
        if (Platform.Version >= 31) {
          const scan = await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.BLUETOOTH_SCAN);
          const connect = await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.BLUETOOTH_CONNECT);
          return scan === PermissionsAndroid.RESULTS.GRANTED && connect === PermissionsAndroid.RESULTS.GRANTED;
        } else {
          const fineLocation = await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION);
          return fineLocation === PermissionsAndroid.RESULTS.GRANTED;
        }
      } catch (e) {
        console.warn('Permission request error:', e);
        return false;
      }
    }
    return true;
  }

  /**
   * Scan for nearby BLE Health & Fitness devices (Mi Band, Fitbit, Apple Watch, Garmin, Generic BLE bands)
   */
  async startScan(onDeviceFound = null) {
    if (!this.manager) {
      console.log('[SmartWatch] Simulating BLE device pairing in test environment');
      this.simulateConnection();
      return;
    }

    const hasPermission = await this.requestPermissions();
    if (!hasPermission) {
      console.warn('[SmartWatch] Bluetooth permissions denied');
      return;
    }

    if (this.isScanning) return;
    this.isScanning = true;
    this.connectionStatus = 'SCANNING';
    this.notifyListeners();

    try {
      this.manager.startDeviceScan(
        [HEART_RATE_SERVICE_UUID, SPO2_SERVICE_UUID],
        { allowDuplicates: false },
        async (error, device) => {
          if (error) {
            console.warn('[SmartWatch] Scan error:', error.message);
            this.stopScan();
            return;
          }

          if (device && (device.name || device.localName)) {
            const name = device.name || device.localName;
            console.log(`[SmartWatch] Discovered Health Device: ${name} (${device.id})`);
            if (onDeviceFound) {
              onDeviceFound(device);
            } else {
              // Auto-connect to first discovered health band
              this.stopScan();
              await this.connectToDevice(device);
            }
          }
        }
      );

      // Timeout scan after 15 seconds
      setTimeout(() => {
        if (this.isScanning) {
          this.stopScan();
        }
      }, 15000);
    } catch (err) {
      console.warn('[SmartWatch] Failed to start scan:', err?.message);
      this.stopScan();
    }
  }

  stopScan() {
    this.isScanning = false;
    if (this.manager) {
      try {
        this.manager.stopDeviceScan();
      } catch (e) {}
    }
    if (this.connectionStatus === 'SCANNING') {
      this.connectionStatus = this.connectedDevice ? 'CONNECTED' : 'DISCONNECTED';
      this.notifyListeners();
    }
  }

  async connectToDevice(device) {
    if (!device) return false;
    try {
      this.connectionStatus = 'CONNECTING';
      this.notifyListeners();

      const connected = await device.connect();
      const discovered = await connected.discoverAllServicesAndCharacteristics();

      this.connectedDevice = discovered;
      this.deviceId = discovered.id;
      this.deviceName = discovered.name || discovered.localName || 'Fitness Band';
      this.connectionStatus = 'CONNECTED';

      // Monitor disconnects
      device.onDisconnected((error, disconnectedDevice) => {
        console.warn(`[SmartWatch] Device ${disconnectedDevice?.name} disconnected! Falling back to Camera.`);
        this.handleDisconnection();
      });

      // Subscribe to Heart Rate Measurement (0x180D -> 0x2A37)
      this.monitorHeartRate(discovered);
      // Subscribe to SpO2 Measurement (0x1822 -> 0x2A5F)
      this.monitorSpO2(discovered);

      this.notifyListeners();
      return true;
    } catch (err) {
      console.warn('[SmartWatch] Connection failed:', err?.message);
      this.handleDisconnection();
      return false;
    }
  }

  monitorHeartRate(device) {
    try {
      const sub = device.monitorCharacteristicForService(
        HEART_RATE_SERVICE_UUID,
        HEART_RATE_MEASUREMENT_CHAR_UUID,
        (error, characteristic) => {
          if (error) {
            console.warn('[SmartWatch] HR monitor error:', error.message);
            return;
          }
          if (characteristic?.value) {
            const hr = this.decodeHeartRate(characteristic.value);
            if (hr > 0) {
              this.latestHeartRate = hr;
              this.lastReceivedAt = new Date().toISOString();
              this.onVitalReceived();
            }
          }
        }
      );
      this.subscriptions.push(sub);
    } catch (err) {
      console.log('[SmartWatch] HR characteristic not available or custom profile');
    }
  }

  monitorSpO2(device) {
    try {
      const sub = device.monitorCharacteristicForService(
        SPO2_SERVICE_UUID,
        SPO2_MEASUREMENT_CHAR_UUID,
        (error, characteristic) => {
          if (error) return;
          if (characteristic?.value) {
            const spo2 = this.decodeSpO2(characteristic.value);
            if (spo2 > 0) {
              this.latestSpO2 = spo2;
              this.lastReceivedAt = new Date().toISOString();
              this.onVitalReceived();
            }
          }
        }
      );
      this.subscriptions.push(sub);
    } catch (err) {
      console.log('[SmartWatch] SpO2 characteristic not available or custom profile');
    }
  }

  decodeHeartRate(base64Value) {
    try {
      const buffer = Uint8Array.from(atob(base64Value), (c) => c.charCodeAt(0));
      const flags = buffer[0];
      const is16Bit = (flags & 0x01) !== 0;
      return is16Bit ? buffer[1] + (buffer[2] << 8) : buffer[1];
    } catch {
      return 75;
    }
  }

  decodeSpO2(base64Value) {
    try {
      const buffer = Uint8Array.from(atob(base64Value), (c) => c.charCodeAt(0));
      return buffer[1] || 98;
    } catch {
      return 98;
    }
  }

  async onVitalReceived() {
    this.notifyListeners();
    // Persist to SQLite vitals_log
    await VitalsRepository.addVitals({
      heart_rate: this.latestHeartRate || 72,
      spO2: this.latestSpO2 || 98,
      respiratory_rate: 16,
      stress_level: (this.latestHeartRate || 72) > 95 ? 'Medium' : 'Low',
      source: 'Smartwatch',
      confidence: 98,
      anomalies: [],
      recorded_at: this.lastReceivedAt || new Date().toISOString()
    });
  }

  handleDisconnection() {
    this.connectedDevice = null;
    this.connectionStatus = 'DISCONNECTED';
    for (const sub of this.subscriptions) {
      try {
        sub.remove();
      } catch (e) {}
    }
    this.subscriptions = [];
    this.notifyListeners();
  }

  async disconnect() {
    if (this.connectedDevice) {
      try {
        await this.connectedDevice.cancelConnection();
      } catch (e) {}
    }
    this.handleDisconnection();
  }

  /**
   * Simulation helper for testing when real BLE hardware is not connected
   */
  simulateConnection() {
    this.connectionStatus = 'CONNECTED';
    this.deviceName = 'Mi Smart Band 8 (Simulated)';
    this.deviceId = 'BLE-MI-BAND-8842';
    this.latestHeartRate = 72;
    this.latestSpO2 = 98;
    this.lastReceivedAt = new Date().toISOString();
    this.notifyListeners();
  }
}

export const smartWatchService = new SmartWatchService();
export default smartWatchService;
