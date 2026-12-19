import React, { useState, useEffect } from 'react';
import {
  StyleSheet,
  View,
  Text,
  TextInput,
  TouchableOpacity,
  FlatList,
  Alert,
  ActivityIndicator,
  ScrollView
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { roomDetectionService } from '../services/room/RoomDetectionService';
import { RoomFingerprintRepository } from '../services/database/repositories/RoomFingerprintRepository';

const PRESET_ROOMS = [
  'Living Room',
  'Bedroom',
  'Bathroom',
  'Kitchen',
  'Dining Room',
  'Balcony',
  'Hallway'
];

export default function RoomSetupScreen({ navigation }) {
  const [rooms, setRooms] = useState([]);
  const [customRoomName, setCustomRoomName] = useState('');
  const [scanning, setScanning] = useState(false);
  const [lastScannedRssi, setLastScannedRssi] = useState(null);
  const [currentDetection, setCurrentDetection] = useState(null);

  useEffect(() => {
    loadRooms();
    const unsubscribe = roomDetectionService.subscribe(setCurrentDetection);
    setCurrentDetection(roomDetectionService.getCurrentRoom());
    return () => unsubscribe();
  }, []);

  const loadRooms = async () => {
    const list = await RoomFingerprintRepository.getFingerprints();
    setRooms(list);
  };

  const handleCalibrateRoom = async (roomName) => {
    const name = (roomName || customRoomName).trim();
    if (!name) {
      Alert.alert('Room Name Required', 'Please select or enter a name for this room.');
      return;
    }

    setScanning(true);
    try {
      const scan = await roomDetectionService.scanCurrentWifi();
      setLastScannedRssi(scan);
      await roomDetectionService.calibrateRoom(name, scan);
      setCustomRoomName('');
      await loadRooms();

      Alert.alert(
        'Room Calibrated! 📍',
        `Fingerprint for "${name}" has been saved to SQLite.`
      );
    } catch (err) {
      console.error('Calibration error:', err);
      Alert.alert('Scan Failed', err?.message || 'Could not record room RF signature.');
    } finally {
      setScanning(false);
    }
  };

  return (
    <SafeAreaView style={styles.container} edges={['bottom', 'left', 'right']}>
      <ScrollView contentContainerStyle={styles.scrollContent}>
        {/* Current Active Room Banner */}
        <View style={styles.detectionBanner}>
          <Text style={styles.bannerLabel}>CURRENT DETECTED ROOM</Text>
          <Text style={styles.bannerRoom}>
            📍 {currentDetection?.room || 'Unknown Room'}
          </Text>
          <Text style={styles.bannerSub}>
            Confidence: {currentDetection?.confidence || 0}% • Nearest Neighbor Matching
          </Text>
        </View>

        {/* Guidance Box */}
        <View style={styles.guideCard}>
          <Text style={styles.guideTitle}>🧭 Room-by-Room Calibration</Text>
          <Text style={styles.guideText}>
            Walk to each room in the home, select or type its name, and tap "Calibrate This Room".
            The app records WiFi signal strengths (RSSI) into SQLite to track where the elder is during emergencies.
          </Text>
        </View>

        {/* Preset Room Quick Buttons */}
        <Text style={styles.sectionTitle}>QUICK PRESETS</Text>
        <View style={styles.presetContainer}>
          {PRESET_ROOMS.map((preset) => (
            <TouchableOpacity
              key={preset}
              style={styles.presetButton}
              onPress={() => handleCalibrateRoom(preset)}
              disabled={scanning}
            >
              <Text style={styles.presetButtonText}>+ {preset}</Text>
            </TouchableOpacity>
          ))}
        </View>

        {/* Custom Room Input */}
        <Text style={styles.sectionTitle}>CUSTOM ROOM NAME</Text>
        <View style={styles.customRow}>
          <TextInput
            style={styles.input}
            placeholder="e.g. Master Suite, Sunroom"
            placeholderTextColor="#94a3b8"
            value={customRoomName}
            onChangeText={setCustomRoomName}
          />
          <TouchableOpacity
            style={[styles.calibrateButton, scanning && styles.buttonDisabled]}
            onPress={() => handleCalibrateRoom()}
            disabled={scanning || !customRoomName.trim()}
          >
            {scanning ? (
              <ActivityIndicator color="#ffffff" size="small" />
            ) : (
              <Text style={styles.calibrateButtonText}>Calibrate</Text>
            )}
          </TouchableOpacity>
        </View>

        {/* Registered Rooms List */}
        <Text style={[styles.sectionTitle, { marginTop: 24 }]}>
          CALIBRATED ROOMS ({rooms.length})
        </Text>

        {rooms.length === 0 ? (
          <Text style={styles.emptyText}>
            No rooms calibrated yet. Calibrate rooms above to enable indoor localization.
          </Text>
        ) : (
          rooms.map((item) => (
            <View key={item.id} style={styles.roomItem}>
              <View style={{ flex: 1 }}>
                <Text style={styles.roomItemName}>🏡 {item.room_name}</Text>
                <Text style={styles.roomItemNodes}>
                  {Object.keys(item.rssi_data || {}).length} Access Points sampled
                </Text>
              </View>
              <TouchableOpacity
                style={styles.recalibrateButton}
                onPress={() => handleCalibrateRoom(item.room_name)}
                disabled={scanning}
              >
                <Text style={styles.recalibrateButtonText}>Re-scan</Text>
              </TouchableOpacity>
            </View>
          ))
        )}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8fafc'
  },
  scrollContent: {
    padding: 16,
    paddingBottom: 40
  },
  detectionBanner: {
    backgroundColor: '#0284c7',
    borderRadius: 12,
    padding: 16,
    marginBottom: 16,
    shadowColor: '#0284c7',
    shadowOpacity: 0.2,
    shadowOffset: { width: 0, height: 4 },
    shadowRadius: 8,
    elevation: 3
  },
  bannerLabel: {
    fontSize: 11,
    color: '#bae6fd',
    fontWeight: '700',
    letterSpacing: 0.5
  },
  bannerRoom: {
    fontSize: 22,
    fontWeight: '800',
    color: '#ffffff',
    marginTop: 4,
    marginBottom: 4
  },
  bannerSub: {
    fontSize: 12,
    color: '#e0f2fe'
  },
  guideCard: {
    backgroundColor: '#ffffff',
    borderRadius: 10,
    padding: 14,
    marginBottom: 20,
    borderWidth: 1,
    borderColor: '#e2e8f0'
  },
  guideTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: '#0f172a',
    marginBottom: 4
  },
  guideText: {
    fontSize: 13,
    color: '#64748b',
    lineHeight: 19
  },
  sectionTitle: {
    fontSize: 12,
    fontWeight: '700',
    color: '#64748b',
    marginBottom: 10,
    letterSpacing: 0.5
  },
  presetContainer: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
    marginBottom: 20
  },
  presetButton: {
    backgroundColor: '#ffffff',
    borderColor: '#cbd5e1',
    borderWidth: 1,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 8
  },
  presetButtonText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#0369a1'
  },
  customRow: {
    flexDirection: 'row',
    gap: 10
  },
  input: {
    flex: 1,
    backgroundColor: '#ffffff',
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#cbd5e1',
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: '#0f172a'
  },
  calibrateButton: {
    backgroundColor: '#0284c7',
    borderRadius: 8,
    paddingHorizontal: 16,
    justifyContent: 'center',
    alignItems: 'center'
  },
  buttonDisabled: {
    backgroundColor: '#94a3b8'
  },
  calibrateButtonText: {
    color: '#ffffff',
    fontWeight: '700',
    fontSize: 14
  },
  emptyText: {
    color: '#94a3b8',
    fontSize: 13,
    fontStyle: 'italic',
    marginTop: 8
  },
  roomItem: {
    backgroundColor: '#ffffff',
    borderRadius: 10,
    padding: 12,
    marginBottom: 10,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderWidth: 1,
    borderColor: '#e2e8f0'
  },
  roomItemName: {
    fontSize: 15,
    fontWeight: '700',
    color: '#0f172a'
  },
  roomItemNodes: {
    fontSize: 12,
    color: '#64748b',
    marginTop: 2
  },
  recalibrateButton: {
    backgroundColor: '#f1f5f9',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 6
  },
  recalibrateButtonText: {
    fontSize: 12,
    fontWeight: '600',
    color: '#0284c7'
  }
});
