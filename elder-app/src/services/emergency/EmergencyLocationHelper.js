import { fusedLocationService } from '../location/FusedLocationService';
import { roomDetectionService } from '../room/RoomDetectionService';

/**
 * Emergency Location Aggregator
 * Gathers high-precision fused location and in-room WiFi fingerprint
 */
export const getEmergencyLocationPayload = async () => {
  // 1. Call getLocation() immediately (fresh fused GPS/WiFi/Cell with 5s timeout & cache fallback)
  const loc = await fusedLocationService.getLocation();

  // 2. Get current room from RoomDetectionService in-memory state
  const roomData = roomDetectionService.getCurrentRoom();
  const currentRoom = roomData?.room || 'Unknown Area';

  // 3. Assemble complete emergency location payload
  const payload = {
    latitude: loc.latitude,
    longitude: loc.longitude,
    accuracy: loc.accuracy,
    source: loc.source,
    room: currentRoom,
    mapsLink: loc.mapsLink || `https://maps.google.com/?q=${loc.latitude},${loc.longitude}`
  };

  return payload;
};

export default {
  getEmergencyLocationPayload
};
