import * as Location from 'expo-location';
import * as Battery from 'expo-battery';
import { LocationRepository } from '../database/repositories/LocationRepository';

class FusedLocationService {
  constructor() {
    this.trackingInterval = null;
    this.isTracking = false;
    this.lastLocation = null;
    this.hasForegroundPermission = false;
    this.hasBackgroundPermission = false;
  }

  /**
   * Request foreground and background location permissions on start
   */
  async requestPermissions() {
    try {
      const fgResult = await Location.requestForegroundPermissionsAsync();
      this.hasForegroundPermission = fgResult.status === 'granted';

      if (this.hasForegroundPermission) {
        try {
          const bgResult = await Location.requestBackgroundPermissionsAsync();
          this.hasBackgroundPermission = bgResult.status === 'granted';
        } catch (bgError) {
          console.warn('Background location permission not supported or denied:', bgError?.message);
          this.hasBackgroundPermission = false;
        }
      }

      return {
        foreground: this.hasForegroundPermission,
        background: this.hasBackgroundPermission
      };
    } catch (err) {
      console.error('Error requesting location permissions:', err?.message || err);
      return { foreground: false, background: false };
    }
  }

  /**
   * Determine sensor source based on accuracy and speed
   * Accuracy.BestForNavigation automatically fuses GPS + WiFi + Cell towers.
   */
  deriveLocationSource(accuracy) {
    if (accuracy !== undefined && accuracy !== null) {
      if (accuracy <= 15) return 'GPS';
      if (accuracy <= 50) return 'WiFi';
      return 'Cell';
    }
    return 'Fused';
  }

  /**
   * Helper to format Google Maps URL
   */
  generateMapsLink(lat, lng) {
    return `https://maps.google.com/?q=${lat},${lng}`;
  }

  /**
   * Get Current Location:
   * 1. Try fresh fused location (5 second timeout)
   * 2. If timeout -> return last cached location immediately from SQLite
   * 3. Include source: GPS / WiFi / Cell / Cached
   * 4. Generate Google Maps link
   */
  async getLocation() {
    // 1. If permissions not checked yet, attempt to request
    if (!this.hasForegroundPermission) {
      await this.requestPermissions();
    }

    if (this.hasForegroundPermission) {
      try {
        // 5-second timeout promise
        const timeoutPromise = new Promise((_, reject) =>
          setTimeout(() => reject(new Error('LOCATION_TIMEOUT')), 5000)
        );

        // Location request with BestForNavigation accuracy
        const fetchLocationPromise = Location.getCurrentPositionAsync({
          accuracy: Location.Accuracy.BestForNavigation
        });

        const location = await Promise.race([fetchLocationPromise, timeoutPromise]);

        if (location && location.coords) {
          const { latitude, longitude, accuracy } = location.coords;
          const source = this.deriveLocationSource(accuracy);
          const timestamp = location.timestamp || Date.now();
          const mapsLink = this.generateMapsLink(latitude, longitude);

          const payload = {
            latitude,
            longitude,
            accuracy: accuracy ? Math.round(accuracy * 10) / 10 : null,
            source,
            timestamp,
            mapsLink
          };

          // Cache in SQLite
          await LocationRepository.saveLocation(payload);
          this.lastLocation = payload;

          return payload;
        }
      } catch (err) {
        console.warn('Fresh fused location failed or timed out:', err?.message || err);
      }
    }

    // 2. Timeout / failure / no permission: fetch last cached location from SQLite
    try {
      const cached = await LocationRepository.getLatestLocation();
      if (cached) {
        const payload = {
          latitude: cached.latitude,
          longitude: cached.longitude,
          accuracy: cached.accuracy,
          source: 'Cached',
          timestamp: cached.timestamp,
          mapsLink: this.generateMapsLink(cached.latitude, cached.longitude),
          isStale: true
        };
        this.lastLocation = payload;
        return payload;
      }
    } catch (cacheErr) {
      console.warn('Failed to retrieve cached location:', cacheErr?.message);
    }

    // Default fallback if no cache exists
    if (this.lastLocation) {
      return { ...this.lastLocation, source: 'Cached', isStale: true };
    }

    return {
      latitude: 0,
      longitude: 0,
      accuracy: null,
      source: 'Cached',
      timestamp: Date.now(),
      mapsLink: this.generateMapsLink(0, 0),
      isStale: true
    };
  }

  /**
   * Start Background Tracking:
   * - Cache location every 5 minutes (300,000ms)
   * - Reduce to 15 minutes (900,000ms) in battery saver mode
   */
  async startBackgroundTracking() {
    if (this.isTracking) return;
    this.isTracking = true;

    // Perform immediate first fetch
    await this.getLocation();

    const scheduleNextCheck = async () => {
      if (!this.isTracking) return;

      // Check battery saver state
      let intervalMs = 5 * 60 * 1000; // 5 minutes default
      try {
        const isLowPower = await Battery.isLowPowerModeEnabledAsync();
        if (isLowPower) {
          intervalMs = 15 * 60 * 1000; // 15 minutes in battery saver mode
        }
      } catch {
        // Fallback default
        intervalMs = 5 * 60 * 1000;
      }

      this.trackingInterval = setTimeout(async () => {
        try {
          await this.getLocation();
        } catch (err) {
          console.warn('Background location check error:', err?.message);
        }
        scheduleNextCheck();
      }, intervalMs);
    };

    scheduleNextCheck();
  }

  /**
   * Stop background location tracking
   */
  stopBackgroundTracking() {
    this.isTracking = false;
    if (this.trackingInterval) {
      clearTimeout(this.trackingInterval);
      this.trackingInterval = null;
    }
  }
}

export const fusedLocationService = new FusedLocationService();
export default fusedLocationService;
