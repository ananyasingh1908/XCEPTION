import React, { useState, useEffect, useCallback } from 'react';
import {
  StyleSheet,
  View,
  Text,
  TouchableOpacity,
  ScrollView,
  RefreshControl,
  ActivityIndicator,
  Alert,
  Linking
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { ElderProfileRepository } from '../services/database/repositories/ElderProfileRepository';
import { SyncQueueRepository } from '../services/database/repositories/SyncQueueRepository';
import { syncService } from '../services/sync/SyncService';
import { fusedLocationService } from '../services/location/FusedLocationService';
import { roomDetectionService } from '../services/room/RoomDetectionService';
import { getEmergencyLocationPayload } from '../services/emergency/EmergencyLocationHelper';
import { sensorService } from '../services/sensors/SensorService';
import { fallDetectionService } from '../services/ml/FallDetectionService';
import { phonePositionService } from '../services/position/PhonePositionService';
import { voiceCommandService } from '../services/voice/VoiceCommandService';
import { ttsService } from '../services/voice/TTSService';
import { vitalsAggregator } from '../services/vitals/VitalsAggregator';
import { cameraVitalsService } from '../services/vitals/CameraVitalsService';
import { smartWatchService } from '../services/vitals/SmartWatchService';
import PhonePositionSelector from '../components/PhonePositionSelector';

export default function HomeScreen({ navigation, route }) {
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [isOnline, setIsOnline] = useState(false);
  const [isSyncing, setIsSyncing] = useState(false);
  const [pendingSyncCount, setPendingSyncCount] = useState(0);

  // Location & Room Detection State
  const [currentLocation, setCurrentLocation] = useState(null);
  const [loadingLocation, setLoadingLocation] = useState(false);
  const [roomState, setRoomState] = useState({ room: 'Detecting...', confidence: 0 });

  // Sensor & ML State
  const [sensorTelemetry, setSensorTelemetry] = useState({
    gForce: 1.0,
    altitude: 0,
    angularVelocity: 0,
    windowLength: 0
  });
  const [mlPrediction, setMlPrediction] = useState({
    type: 'normal',
    confidence: 0.98
  });
  const [phonePosition, setPhonePosition] = useState(phonePositionService.getCurrentPosition());
  const [showPositionModal, setShowPositionModal] = useState(false);
  const [voiceStatus, setVoiceStatus] = useState({ isListening: false, text: '' });

  // Vitals & SmartWatch State
  const [vitalsState, setVitalsState] = useState(vitalsAggregator.getLatestVitals());
  const [smartWatchState, setSmartWatchState] = useState(smartWatchService.getStatus());
  const [isScanningWatch, setIsScanningWatch] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [currentProfile, pendingCount, online] = await Promise.all([
        ElderProfileRepository.getProfile(),
        SyncQueueRepository.getPendingCount(),
        syncService.checkConnectivity()
      ]);
      setProfile(currentProfile);
      setPendingSyncCount(pendingCount);
      setIsOnline(online);
    } catch (err) {
      console.warn('Error fetching home screen data:', err?.message);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  const refreshLocation = async () => {
    setLoadingLocation(true);
    try {
      const loc = await fusedLocationService.getLocation();
      setCurrentLocation(loc);
    } catch (err) {
      console.warn('Location fetch error:', err?.message);
    } finally {
      setLoadingLocation(false);
    }
  };

  const toggleVoiceCommand = () => {
    if (voiceStatus.isListening) {
      voiceCommandService.stopListening();
    } else {
      voiceCommandService.startListening();
    }
  };

  const handlePairSmartWatch = async () => {
    setIsScanningWatch(true);
    try {
      await smartWatchService.startScan();
    } finally {
      setIsScanningWatch(false);
    }
  };

  const toggleCameraVitals = () => {
    const newState = !cameraVitalsService.isEnabled;
    cameraVitalsService.setPrivacyEnabled(newState);
  };

  useEffect(() => {
    loadData();
    refreshLocation();

    // Start background tracking and room monitoring
    fusedLocationService.startBackgroundTracking();
    roomDetectionService.startRoomMonitoring();

    // Start local camera rPPG monitoring during active hours
    cameraVitalsService.start();

    // Subscribe to Vitals Aggregator
    const unsubscribeVitals = vitalsAggregator.subscribe((v) => {
      setVitalsState(v);
    });

    // Subscribe to SmartWatch status
    const unsubscribeWatch = smartWatchService.subscribe((w) => {
      setSmartWatchState(w);
    });

    // Subscribe to voice command status
    const unsubscribeVoice = voiceCommandService.subscribe((vData) => {
      if (vData.status === 'LISTENING' || vData.status === 'SPEECH_STARTED') {
        setVoiceStatus({ isListening: true, text: vData.text || 'Listening...' });
      } else if (vData.status === 'RESULT') {
        setVoiceStatus({ isListening: true, text: vData.text });
      } else {
        setVoiceStatus({ isListening: false, text: vData.text || '' });
      }
    });

    // Subscribe to sensor stream
    const unsubscribeSensor = sensorService.subscribe((data) => {
      setSensorTelemetry(data);
    });

    // Subscribe to ML predictions
    const unsubscribeMl = fallDetectionService.subscribe((pred) => {
      setMlPrediction(pred);
    });

    // Subscribe to phone position changes
    const unsubscribePos = phonePositionService.subscribe((pos) => {
      setPhonePosition(pos);
    });

    // Subscribe to room updates
    const unsubscribeRoom = roomDetectionService.subscribe((data) => {
      setRoomState(data);
    });

    // Subscribe to sync service status changes
    const unsubscribeSync = syncService.subscribe((event) => {
      if (event.type === 'CONNECTIVITY_CHANGED' || event.type === 'INITIAL_STATE') {
        setIsOnline(event.isOnline);
      } else if (event.type === 'SYNC_STARTED') {
        setIsSyncing(true);
      } else if (event.type === 'SYNC_COMPLETED' || event.type === 'SYNC_ERROR') {
        setIsSyncing(false);
        if (event.remainingCount !== undefined) {
          setPendingSyncCount(event.remainingCount);
        }
      } else if (event.type === 'QUEUE_UPDATED') {
        SyncQueueRepository.getPendingCount().then(setPendingSyncCount);
      }
    });

    return () => {
      unsubscribeVitals();
      unsubscribeWatch();
      unsubscribeVoice();
      unsubscribeSensor();
      unsubscribeMl();
      unsubscribePos();
      unsubscribeRoom();
      unsubscribeSync();
    };
  }, [loadData]);

  // Reload data when navigated back with refresh param
  useEffect(() => {
    if (route.params?.refresh) {
      loadData();
      refreshLocation();
    }
  }, [route.params?.refresh, loadData]);

  const onRefresh = () => {
    setRefreshing(true);
    refreshLocation();
    roomDetectionService.detectCurrentRoom();
    if (isOnline) {
      syncService.processSyncQueue().then(loadData).catch(loadData);
    } else {
      loadData();
    }
  };

  const handleManualSync = async () => {
    if (isSyncing) return;
    setIsSyncing(true);
    try {
      await syncService.processSyncQueue();
      await loadData();
    } finally {
      setIsSyncing(false);
    }
  };

  const handleSimulateEmergency = async () => {
    try {
      const payload = await getEmergencyLocationPayload();
      Alert.alert(
        '🚨 Emergency Location Payload Assembled',
        `Room: ${payload.room}\nSource: ${payload.source}\nLatitude: ${payload.latitude.toFixed(6)}\nLongitude: ${payload.longitude.toFixed(6)}\nAccuracy: ±${payload.accuracy || 'N/A'}m\nPosition: ${phonePosition}\n\nMaps: ${payload.mapsLink}`,
        [
          {
            text: 'Open in Maps',
            onPress: () => {
              if (payload.mapsLink) {
                Linking.openURL(payload.mapsLink).catch(() => {});
              }
            }
          },
          { text: 'Close', style: 'cancel' }
        ]
      );
    } catch (err) {
      Alert.alert('Emergency Error', err?.message || 'Could not assemble emergency payload.');
    }
  };

  const getSyncStatusBadge = () => {
    if (isSyncing) {
      return { text: 'Syncing...', color: '#0284c7', bg: '#e0f2fe' };
    }
    if (!isOnline) {
      return { text: 'Offline (Queued)', color: '#d97706', bg: '#fef3c7' };
    }
    if (pendingSyncCount > 0) {
      return { text: `${pendingSyncCount} Pending Sync`, color: '#ea580c', bg: '#ffedd5' };
    }
    return { text: 'Synced with Cloud', color: '#16a34a', bg: '#dcfce7' };
  };

  const syncBadge = getSyncStatusBadge();

  if (loading) {
    return (
      <SafeAreaView style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#0284c7" />
        <Text style={styles.loadingText}>Initializing FallGuardian...</Text>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView
        contentContainerStyle={styles.scrollContent}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} />}
      >
        {/* Header Branding */}
        <View style={styles.header}>
          <View>
            <Text style={styles.appTitle}>🛡️ FallGuardian</Text>
            <Text style={styles.appSubtitle}>Elder Protection & AI Fall Detection</Text>
          </View>
          <View style={[styles.statusPill, { backgroundColor: isOnline ? '#dcfce7' : '#fee2e2' }]}>
            <View
              style={[
                styles.statusDot,
                { backgroundColor: isOnline ? '#16a34a' : '#dc2626' }
              ]}
            />
            <Text
              style={[
                styles.statusPillText,
                { color: isOnline ? '#166534' : '#991b1b' }
              ]}
            >
              {isOnline ? 'Online' : 'Offline'}
            </Text>
          </View>
        </View>

        {/* Sync & Connectivity Card */}
        <View style={styles.syncCard}>
          <View style={styles.syncCardLeft}>
            <Text style={styles.syncCardTitle}>Database & Cloud Sync</Text>
            <View style={[styles.syncBadgeContainer, { backgroundColor: syncBadge.bg }]}>
              <Text style={[styles.syncBadgeText, { color: syncBadge.color }]}>
                {syncBadge.text}
              </Text>
            </View>
          </View>
          <TouchableOpacity
            style={[styles.syncButton, isSyncing && styles.syncButtonDisabled]}
            onPress={handleManualSync}
            disabled={isSyncing || !isOnline}
          >
            {isSyncing ? (
              <ActivityIndicator size="small" color="#ffffff" />
            ) : (
              <Text style={styles.syncButtonText}>Sync Now</Text>
            )}
          </TouchableOpacity>
        </View>

        {/* Voice Assistant / Wake Word Command Card */}
        <View style={styles.card}>
          <View style={styles.cardHeaderRow}>
            <Text style={styles.cardHeaderTitle}>BILINGUAL VOICE ASSISTANT (EN / HI)</Text>
            <TouchableOpacity
              onPress={() => ttsService.speak('Voice assistant ready. Say Help or Madad.', 'Awaaz sahayak taiyar hai. Madad ya Dawai bolen.')}
              style={styles.actionChip}
            >
              <Text style={styles.actionChipText}>🔊 Test Voice</Text>
            </TouchableOpacity>
          </View>

          <View style={styles.voiceAssistantRow}>
            <TouchableOpacity
              style={[
                styles.voiceMicCircle,
                voiceStatus.isListening && styles.voiceMicCircleActive
              ]}
              onPress={toggleVoiceCommand}
              activeOpacity={0.8}
            >
              <Text style={{ fontSize: 22 }}>
                {voiceStatus.isListening ? '🎙️' : '🎤'}
              </Text>
            </TouchableOpacity>
            <View style={{ flex: 1 }}>
              <Text style={styles.voiceStatusHeader}>
                {voiceStatus.isListening ? 'Listening for command...' : 'Tap Mic or Say "Rakshak / Guardian"'}
              </Text>
              <Text style={styles.voiceStatusSub}>
                {voiceStatus.text
                  ? `"${voiceStatus.text}"`
                  : 'Try: "Madad / Help", "Dawai le li", "Phone in bag"'}
              </Text>
            </View>
          </View>
        </View>

        {/* Phone Placement Preference Banner */}
        <TouchableOpacity
          style={styles.positionBanner}
          onPress={() => setShowPositionModal(true)}
          activeOpacity={0.8}
        >
          <View style={{ flex: 1 }}>
            <Text style={styles.positionLabel}>DEVICE PLACEMENT</Text>
            <Text style={styles.positionValue}>📱 {phonePosition}</Text>
          </View>
          <View style={styles.positionBadge}>
            <Text style={styles.positionBadgeText}>Tap to Change</Text>
          </View>
        </TouchableOpacity>

        {/* Continuous Vitals Monitoring Card */}
        <View style={styles.card}>
          <View style={styles.cardHeaderRow}>
            <Text style={styles.cardHeaderTitle}>CONTINUOUS VITALS</Text>
            <View style={{ flexDirection: 'row', gap: 6 }}>
              <TouchableOpacity onPress={() => navigation.navigate('PrivacyControls')} style={styles.actionChip}>
                <Text style={styles.actionChipText}>⚙️ Privacy</Text>
              </TouchableOpacity>
              <TouchableOpacity onPress={toggleCameraVitals} style={styles.actionChip}>
                <Text style={styles.actionChipText}>
                  {vitalsState.isCameraActive ? '🔒 Pause' : '📷 Start'}
                </Text>
              </TouchableOpacity>
            </View>
          </View>

          {/* Active Camera Indicator Banner */}
          {vitalsState.isCameraActive && (
            <View style={styles.cameraActiveBanner}>
              <View style={styles.liveDot} />
              <Text style={styles.cameraActiveText}>
                Camera Active: Ephemeral rPPG optical processing (No images/video saved)
              </Text>
            </View>
          )}

          {/* Smartwatch Pairing Status Row */}
          <View style={styles.smartWatchRow}>
            <View style={{ flex: 1 }}>
              <Text style={styles.smartWatchTitle}>
                {smartWatchState.isPaired ? `⌚ ${smartWatchState.deviceName}` : '⌚ Fitness Band (BLE 0x180D / 0x1822)'}
              </Text>
              <Text style={styles.smartWatchSub}>
                {smartWatchState.isPaired ? 'Connected • Live Band Sync' : 'Mi Band, Fitbit, Garmin, Generic Band'}
              </Text>
            </View>
            <TouchableOpacity
              style={[styles.pairButton, smartWatchState.isPaired && styles.pairButtonActive]}
              onPress={handlePairSmartWatch}
              disabled={isScanningWatch}
            >
              {isScanningWatch ? (
                <ActivityIndicator size="small" color="#0284c7" />
              ) : (
                <Text style={[styles.pairButtonText, smartWatchState.isPaired && styles.pairButtonTextActive]}>
                  {smartWatchState.isPaired ? 'Connected' : 'Pair Band'}
                </Text>
              )}
            </TouchableOpacity>
          </View>

          {/* Real-Time Vitals Grid */}
          <View style={styles.vitalsGrid}>
            <View style={styles.vitalBox}>
              <Text style={styles.vitalLabel}>Heart Rate</Text>
              <Text style={styles.vitalValueRed}>❤️ {vitalsState.heartRate} <Text style={styles.vitalUnit}>BPM</Text></Text>
            </View>
            <View style={styles.vitalBox}>
              <Text style={styles.vitalLabel}>SpO2 Oxygen</Text>
              <Text style={styles.vitalValueBlue}>🫁 {vitalsState.spO2}<Text style={styles.vitalUnit}>%</Text></Text>
            </View>
            <View style={styles.vitalBox}>
              <Text style={styles.vitalLabel}>Respiration</Text>
              <Text style={styles.vitalValueGreen}>🌬️ {vitalsState.respiratoryRate} <Text style={styles.vitalUnit}>bpm</Text></Text>
            </View>
            <View style={styles.vitalBox}>
              <Text style={styles.vitalLabel}>Stress Level</Text>
              <Text style={styles.vitalValueOrange}>⚡ {vitalsState.stressLevel}</Text>
            </View>
          </View>
        </View>

        {/* AI & Sensor Telemetry Card */}
        <View style={styles.card}>
          <View style={styles.cardHeaderRow}>
            <Text style={styles.cardHeaderTitle}>AI FALL DETECTION & SENSORS</Text>
            <View style={styles.liveIndicator}>
              <View style={styles.liveDot} />
              <Text style={styles.liveText}>100Hz LIVE</Text>
            </View>
          </View>

          <View style={styles.aiStatusRow}>
            <View style={styles.aiPredictionPill}>
              <Text style={styles.aiPredictionLabel}>LSTM Classification</Text>
              <Text style={styles.aiPredictionText}>
                {mlPrediction.type === 'normal' ? '🟢 Normal Motion' : `🚨 ${mlPrediction.type}`}
              </Text>
            </View>
            <View style={styles.aiConfidencePill}>
              <Text style={styles.aiPredictionLabel}>Confidence</Text>
              <Text style={styles.aiConfidenceText}>
                {(mlPrediction.confidence * 100).toFixed(0)}%
              </Text>
            </View>
          </View>

          <View style={styles.telemetryGrid}>
            <View style={styles.telemetryItem}>
              <Text style={styles.telemetryLabel}>G-Force</Text>
              <Text style={styles.telemetryValue}>{sensorTelemetry.gForce.toFixed(2)} G</Text>
            </View>
            <View style={styles.telemetryItem}>
              <Text style={styles.telemetryLabel}>Altitude</Text>
              <Text style={styles.telemetryValue}>{sensorTelemetry.altitude.toFixed(1)} m</Text>
            </View>
            <View style={styles.telemetryItem}>
              <Text style={styles.telemetryLabel}>Angular Vel</Text>
              <Text style={styles.telemetryValue}>{sensorTelemetry.angularVelocity.toFixed(2)} rad/s</Text>
            </View>
            <View style={styles.telemetryItem}>
              <Text style={styles.telemetryLabel}>Sliding Window</Text>
              <Text style={styles.telemetryValue}>{sensorTelemetry.windowLength}/200</Text>
            </View>
          </View>
        </View>

        {/* Room Detection Card */}
        <View style={styles.card}>
          <View style={styles.cardHeaderRow}>
            <Text style={styles.cardHeaderTitle}>INDOOR LOCATION (WiFi RSSI)</Text>
            <TouchableOpacity
              onPress={() => navigation.navigate('RoomSetup')}
              style={styles.actionChip}
            >
              <Text style={styles.actionChipText}>Calibrate Rooms</Text>
            </TouchableOpacity>
          </View>

          <View style={styles.roomDisplayRow}>
            <View style={styles.roomIconCircle}>
              <Text style={{ fontSize: 24 }}>📍</Text>
            </View>
            <View style={{ flex: 1 }}>
              <Text style={styles.roomNameText}>
                {roomState?.room || 'Detecting Area...'}
              </Text>
              <Text style={styles.roomConfidenceText}>
                Confidence: {roomState?.confidence || 0}% • Scans every 2 min
              </Text>
            </View>
          </View>
        </View>

        {/* Fused Outdoor/Global Location Card */}
        <View style={styles.card}>
          <View style={styles.cardHeaderRow}>
            <Text style={styles.cardHeaderTitle}>FUSED LOCATION (GPS + WiFi + Cell)</Text>
            <TouchableOpacity
              onPress={refreshLocation}
              disabled={loadingLocation}
              style={styles.actionChip}
            >
              {loadingLocation ? (
                <ActivityIndicator size="small" color="#0284c7" />
              ) : (
                <Text style={styles.actionChipText}>Refresh GPS</Text>
              )}
            </TouchableOpacity>
          </View>

          {currentLocation ? (
            <View style={styles.locationDetails}>
              <View style={styles.locGrid}>
                <View style={styles.locItem}>
                  <Text style={styles.locLabel}>Source</Text>
                  <Text style={[styles.locValue, { color: '#0284c7' }]}>
                    {currentLocation.source} {currentLocation.isStale ? '(Cached)' : ''}
                  </Text>
                </View>
                <View style={styles.locItem}>
                  <Text style={styles.locLabel}>Accuracy</Text>
                  <Text style={styles.locValue}>
                    {currentLocation.accuracy ? `±${currentLocation.accuracy}m` : 'N/A'}
                  </Text>
                </View>
              </View>

              <Text style={styles.coordsText}>
                {currentLocation.latitude.toFixed(6)}, {currentLocation.longitude.toFixed(6)}
              </Text>

              {Boolean(currentLocation.mapsLink) && (
                <TouchableOpacity
                  style={styles.mapsLinkButton}
                  onPress={() => Linking.openURL(currentLocation.mapsLink).catch(() => {})}
                >
                  <Text style={styles.mapsLinkText}>🌐 Open Google Maps Link</Text>
                </TouchableOpacity>
              )}
            </View>
          ) : (
            <Text style={styles.noLocationText}>Fetching fused GPS coordinates...</Text>
          )}
        </View>

        {/* Emergency Simulation Beacon */}
        <TouchableOpacity
          style={styles.emergencyTriggerButton}
          onPress={handleSimulateEmergency}
          activeOpacity={0.8}
        >
          <Text style={styles.emergencyIcon}>🚨</Text>
          <View>
            <Text style={styles.emergencyButtonTitle}>Test Emergency Beacon</Text>
            <Text style={styles.emergencyButtonSubtitle}>
              Gathers Fused GPS + In-Room Fingerprint + Fall Payload
            </Text>
          </View>
        </TouchableOpacity>

        {/* Elder Profile Summary Card */}
        <View style={styles.profileCard}>
          <View style={styles.profileHeader}>
            <Text style={styles.profileCardTitle}>ELDER PROFILE</Text>
            <TouchableOpacity
              onPress={() => navigation.navigate('ElderProfileSetup')}
              style={styles.editButton}
            >
              <Text style={styles.editButtonText}>
                {profile ? 'Edit Profile' : 'Setup Profile'}
              </Text>
            </TouchableOpacity>
          </View>

          {profile ? (
            <View style={styles.profileDetails}>
              <Text style={styles.elderName}>{profile.name || 'Unnamed'}</Text>
              
              <View style={styles.detailsGrid}>
                <View style={styles.detailItem}>
                  <Text style={styles.detailLabel}>Age</Text>
                  <Text style={styles.detailValue}>{profile.age ? `${profile.age} yrs` : 'N/A'}</Text>
                </View>
                <View style={styles.detailItem}>
                  <Text style={styles.detailLabel}>Blood Group</Text>
                  <Text style={styles.detailValue}>{profile.blood_group || 'N/A'}</Text>
                </View>
                <View style={styles.detailItem}>
                  <Text style={styles.detailLabel}>Weight</Text>
                  <Text style={styles.detailValue}>{profile.weight ? `${profile.weight} kg` : 'N/A'}</Text>
                </View>
                <View style={styles.detailItem}>
                  <Text style={styles.detailLabel}>Height</Text>
                  <Text style={styles.detailValue}>{profile.height ? `${profile.height} cm` : 'N/A'}</Text>
                </View>
              </View>

              {Boolean(profile.doctor_name || profile.doctor_phone) && (
                <View style={styles.doctorInfoBox}>
                  <Text style={styles.doctorInfoTitle}>Primary Doctor</Text>
                  <Text style={styles.doctorInfoText}>
                    {profile.doctor_name || 'Doctor'} {profile.doctor_phone ? `(${profile.doctor_phone})` : ''}
                  </Text>
                </View>
              )}
            </View>
          ) : (
            <View style={styles.noProfileContainer}>
              <Text style={styles.noProfileText}>
                No elder profile found in local database. Please complete the setup.
              </Text>
              <TouchableOpacity
                style={styles.setupButton}
                onPress={() => navigation.navigate('ElderProfileSetup')}
              >
                <Text style={styles.setupButtonText}>+ Create Elder Profile</Text>
              </TouchableOpacity>
            </View>
          )}
        </View>
      </ScrollView>

      {/* Phone Position Selector Modal */}
      <PhonePositionSelector
        visible={showPositionModal}
        onClose={() => setShowPositionModal(false)}
      />
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f8fafc'
  },
  centerContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#f8fafc'
  },
  loadingText: {
    marginTop: 12,
    fontSize: 16,
    color: '#64748b'
  },
  scrollContent: {
    padding: 16,
    paddingBottom: 36
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 16
  },
  appTitle: {
    fontSize: 24,
    fontWeight: '800',
    color: '#0f172a',
    letterSpacing: -0.5
  },
  appSubtitle: {
    fontSize: 13,
    color: '#64748b',
    marginTop: 2
  },
  statusPill: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 20
  },
  statusDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    marginRight: 6
  },
  statusPillText: {
    fontSize: 12,
    fontWeight: '700'
  },
  syncCard: {
    backgroundColor: '#ffffff',
    borderRadius: 12,
    padding: 14,
    marginBottom: 14,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderWidth: 1,
    borderColor: '#e2e8f0'
  },
  syncCardLeft: {
    flex: 1
  },
  syncCardTitle: {
    fontSize: 12,
    fontWeight: '700',
    color: '#64748b',
    textTransform: 'uppercase',
    marginBottom: 4
  },
  syncBadgeContainer: {
    alignSelf: 'flex-start',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6
  },
  syncBadgeText: {
    fontSize: 12,
    fontWeight: '700'
  },
  syncButton: {
    backgroundColor: '#0284c7',
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 8
  },
  syncButtonDisabled: {
    backgroundColor: '#94a3b8'
  },
  syncButtonText: {
    color: '#ffffff',
    fontSize: 13,
    fontWeight: '700'
  },
  positionBanner: {
    backgroundColor: '#f0fdf4',
    borderWidth: 1,
    borderColor: '#bbf7d0',
    borderRadius: 12,
    padding: 14,
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: 14
  },
  positionLabel: {
    fontSize: 11,
    fontWeight: '700',
    color: '#166534',
    letterSpacing: 0.5
  },
  positionValue: {
    fontSize: 16,
    fontWeight: '800',
    color: '#14532d',
    marginTop: 2
  },
  positionBadge: {
    backgroundColor: '#dcfce7',
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#86efac'
  },
  positionBadgeText: {
    fontSize: 12,
    fontWeight: '700',
    color: '#15803d'
  },
  card: {
    backgroundColor: '#ffffff',
    borderRadius: 12,
    padding: 14,
    marginBottom: 14,
    borderWidth: 1,
    borderColor: '#e2e8f0'
  },
  cardHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 12
  },
  cardHeaderTitle: {
    fontSize: 12,
    fontWeight: '700',
    color: '#64748b',
    letterSpacing: 0.5
  },
  liveIndicator: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5
  },
  liveDot: {
    width: 7,
    height: 7,
    borderRadius: 3.5,
    backgroundColor: '#22c55e'
  },
  liveText: {
    fontSize: 11,
    fontWeight: '700',
    color: '#15803d'
  },
  aiStatusRow: {
    flexDirection: 'row',
    gap: 10,
    marginBottom: 12
  },
  aiPredictionPill: {
    flex: 2,
    backgroundColor: '#f8fafc',
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#e2e8f0'
  },
  aiPredictionLabel: {
    fontSize: 11,
    color: '#64748b',
    fontWeight: '600'
  },
  aiPredictionText: {
    fontSize: 15,
    fontWeight: '800',
    color: '#0f172a',
    marginTop: 2
  },
  aiConfidencePill: {
    flex: 1,
    backgroundColor: '#f8fafc',
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#e2e8f0'
  },
  aiConfidenceText: {
    fontSize: 16,
    fontWeight: '800',
    color: '#0284c7',
    marginTop: 2
  },
  telemetryGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8
  },
  telemetryItem: {
    flex: 1,
    minWidth: '22%',
    backgroundColor: '#f1f5f9',
    padding: 8,
    borderRadius: 6
  },
  telemetryLabel: {
    fontSize: 10,
    color: '#64748b',
    fontWeight: '600',
    textTransform: 'uppercase'
  },
  telemetryValue: {
    fontSize: 13,
    fontWeight: '700',
    color: '#0f172a',
    marginTop: 2
  },
  actionChip: {
    backgroundColor: '#f1f5f9',
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 6
  },
  actionChipText: {
    fontSize: 12,
    fontWeight: '700',
    color: '#0284c7'
  },
  roomDisplayRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12
  },
  roomIconCircle: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: '#f0f9ff',
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1,
    borderColor: '#bae6fd'
  },
  roomNameText: {
    fontSize: 18,
    fontWeight: '800',
    color: '#0f172a'
  },
  roomConfidenceText: {
    fontSize: 12,
    color: '#64748b',
    marginTop: 2
  },
  locationDetails: {
    marginTop: 2
  },
  locGrid: {
    flexDirection: 'row',
    gap: 10,
    marginBottom: 8
  },
  locItem: {
    flex: 1,
    backgroundColor: '#f8fafc',
    padding: 8,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: '#e2e8f0'
  },
  locLabel: {
    fontSize: 11,
    color: '#64748b',
    fontWeight: '600',
    textTransform: 'uppercase'
  },
  locValue: {
    fontSize: 14,
    fontWeight: '700',
    color: '#0f172a',
    marginTop: 2
  },
  coordsText: {
    fontSize: 13,
    color: '#334155',
    fontFamily: 'monospace',
    marginBottom: 8
  },
  mapsLinkButton: {
    backgroundColor: '#f8fafc',
    borderWidth: 1,
    borderColor: '#cbd5e1',
    borderRadius: 8,
    paddingVertical: 8,
    alignItems: 'center'
  },
  mapsLinkText: {
    fontSize: 13,
    fontWeight: '600',
    color: '#0369a1'
  },
  noLocationText: {
    fontSize: 13,
    color: '#94a3b8',
    fontStyle: 'italic'
  },
  emergencyTriggerButton: {
    backgroundColor: '#fee2e2',
    borderWidth: 1,
    borderColor: '#fca5a5',
    borderRadius: 12,
    padding: 14,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    marginBottom: 14
  },
  emergencyIcon: {
    fontSize: 26
  },
  emergencyButtonTitle: {
    fontSize: 15,
    fontWeight: '800',
    color: '#b91c1c'
  },
  emergencyButtonSubtitle: {
    fontSize: 12,
    color: '#7f1d1d',
    marginTop: 1
  },
  profileCard: {
    backgroundColor: '#ffffff',
    borderRadius: 12,
    padding: 16,
    marginBottom: 14,
    borderWidth: 1,
    borderColor: '#e2e8f0'
  },
  profileHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 12
  },
  profileCardTitle: {
    fontSize: 12,
    fontWeight: '700',
    color: '#64748b'
  },
  editButton: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    backgroundColor: '#f1f5f9',
    borderRadius: 6
  },
  editButtonText: {
    fontSize: 12,
    fontWeight: '700',
    color: '#0284c7'
  },
  profileDetails: {
    marginTop: 4
  },
  elderName: {
    fontSize: 20,
    fontWeight: '800',
    color: '#0f172a',
    marginBottom: 12
  },
  detailsGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 10,
    marginBottom: 12
  },
  detailItem: {
    flex: 1,
    minWidth: '45%',
    backgroundColor: '#f8fafc',
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#e2e8f0'
  },
  detailLabel: {
    fontSize: 11,
    color: '#64748b',
    fontWeight: '600',
    textTransform: 'uppercase'
  },
  detailValue: {
    fontSize: 15,
    fontWeight: '700',
    color: '#0f172a',
    marginTop: 2
  },
  doctorInfoBox: {
    backgroundColor: '#f0f9ff',
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#bae6fd'
  },
  doctorInfoTitle: {
    fontSize: 11,
    fontWeight: '700',
    color: '#0369a1',
    textTransform: 'uppercase'
  },
  doctorInfoText: {
    fontSize: 13,
    color: '#0c4a6e',
    fontWeight: '600',
    marginTop: 2
  },
  noProfileContainer: {
    paddingVertical: 16,
    alignItems: 'center'
  },
  noProfileText: {
    fontSize: 14,
    color: '#64748b',
    textAlign: 'center',
    marginBottom: 14
  },
  setupButton: {
    backgroundColor: '#0284c7',
    paddingHorizontal: 20,
    paddingVertical: 10,
    borderRadius: 8
  },
  setupButtonText: {
    color: '#ffffff',
    fontWeight: '700',
    fontSize: 14
  },
  voiceAssistantRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    marginTop: 2
  },
  voiceMicCircle: {
    width: 48,
    height: 48,
    borderRadius: 24,
    backgroundColor: '#f1f5f9',
    alignItems: 'center',
    justifyContent: 'center',
    borderWidth: 1.5,
    borderColor: '#cbd5e1'
  },
  voiceMicCircleActive: {
    backgroundColor: '#fee2e2',
    borderColor: '#ef4444'
  },
  voiceStatusHeader: {
    fontSize: 14,
    fontWeight: '700',
    color: '#0f172a'
  },
  voiceStatusSub: {
    fontSize: 12,
    color: '#64748b',
    marginTop: 2
  },
  cameraActiveBanner: {
    backgroundColor: '#ecfdf5',
    borderWidth: 1,
    borderColor: '#a7f3d0',
    borderRadius: 8,
    padding: 8,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginBottom: 12
  },
  cameraActiveText: {
    fontSize: 11,
    fontWeight: '600',
    color: '#065f46',
    flex: 1
  },
  smartWatchRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: '#f8fafc',
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#e2e8f0',
    marginBottom: 12
  },
  smartWatchTitle: {
    fontSize: 13,
    fontWeight: '700',
    color: '#0f172a'
  },
  smartWatchSub: {
    fontSize: 11,
    color: '#64748b',
    marginTop: 2
  },
  pairButton: {
    backgroundColor: '#f1f5f9',
    borderWidth: 1,
    borderColor: '#cbd5e1',
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 6
  },
  pairButtonActive: {
    backgroundColor: '#dcfce7',
    borderColor: '#86efac'
  },
  pairButtonText: {
    fontSize: 12,
    fontWeight: '700',
    color: '#0284c7'
  },
  pairButtonTextActive: {
    color: '#15803d'
  },
  vitalsGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8
  },
  vitalBox: {
    flex: 1,
    minWidth: '45%',
    backgroundColor: '#f8fafc',
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#e2e8f0'
  },
  vitalLabel: {
    fontSize: 11,
    color: '#64748b',
    fontWeight: '600'
  },
  vitalValueRed: {
    fontSize: 16,
    fontWeight: '800',
    color: '#dc2626',
    marginTop: 2
  },
  vitalValueBlue: {
    fontSize: 16,
    fontWeight: '800',
    color: '#0284c7',
    marginTop: 2
  },
  vitalValueGreen: {
    fontSize: 16,
    fontWeight: '800',
    color: '#16a34a',
    marginTop: 2
  },
  vitalValueOrange: {
    fontSize: 15,
    fontWeight: '800',
    color: '#ea580c',
    marginTop: 2
  },
  vitalUnit: {
    fontSize: 11,
    fontWeight: '600',
    color: '#64748b'
  }
});
