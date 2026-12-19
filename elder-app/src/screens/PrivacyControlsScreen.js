import React, { useState, useEffect } from 'react';
import {
  StyleSheet,
  View,
  Text,
  Switch,
  TouchableOpacity,
  ScrollView,
  Alert
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { cameraVitalsService } from '../services/vitals/CameraVitalsService';
import { ttsService } from '../services/voice/TTSService';

export default function PrivacyControlsScreen({ navigation }) {
  const [cameraEnabled, setCameraEnabled] = useState(cameraVitalsService.isEnabled);
  const [nightMode, setNightMode] = useState(cameraVitalsService.isNightMode);

  useEffect(() => {
    const unsubscribe = cameraVitalsService.subscribe((data) => {
      if (data.isEnabled !== undefined) setCameraEnabled(data.isEnabled);
    });
    return () => unsubscribe();
  }, []);

  const handleToggleCamera = (value) => {
    setCameraEnabled(value);
    cameraVitalsService.setPrivacyEnabled(value);
  };

  const handleToggleNightMode = (value) => {
    setNightMode(value);
    cameraVitalsService.setNightMode(value);
    if (value) {
      ttsService.speak('Night mode activated. Camera monitoring paused.', 'Night mode on ho gaya hai.');
    } else {
      ttsService.speak('Night mode deactivated.', 'Night mode band ho gaya hai.');
    }
  };

  return (
    <SafeAreaView style={styles.container}>
      <ScrollView contentContainerStyle={styles.scrollContent}>
        {/* Header Information */}
        <View style={styles.headerBox}>
          <Text style={styles.headerTitle}>🔒 Privacy & Health Sensor Controls</Text>
          <Text style={styles.headerSubtitle}>
            Your privacy and dignity come first. All optical vital sign calculations happen 100% locally on your phone.
          </Text>
        </View>

        {/* Guarantee Banner */}
        <View style={styles.guaranteeCard}>
          <Text style={styles.guaranteeTitle}>🛡️ FallGuardian Privacy Guarantee</Text>
          <Text style={styles.guaranteeText}>• ZERO camera frames, photos, or videos are EVER saved to disk.</Text>
          <Text style={styles.guaranteeText}>• ZERO images are EVER transmitted to the cloud.</Text>
          <Text style={styles.guaranteeText}>• Only derived numeric vitals (HR, SpO2) sync to caregiver records.</Text>
          <Text style={styles.guaranteeText}>• Say "Camera band karo" anytime to instantly stop monitoring.</Text>
        </View>

        {/* Camera Monitoring Toggle */}
        <View style={styles.controlCard}>
          <View style={styles.controlRow}>
            <View style={{ flex: 1, paddingRight: 10 }}>
              <Text style={styles.controlTitle}>Continuous Camera rPPG Monitoring</Text>
              <Text style={styles.controlSubtitle}>
                Uses front camera pulse micro-color changes during active daytime hours.
              </Text>
            </View>
            <Switch
              value={cameraEnabled}
              onValueChange={handleToggleCamera}
              trackColor={{ false: '#cbd5e1', true: '#86efac' }}
              thumbColor={cameraEnabled ? '#16a34a' : '#f8fafc'}
            />
          </View>
        </View>

        {/* Night Mode Toggle */}
        <View style={styles.controlCard}>
          <View style={styles.controlRow}>
            <View style={{ flex: 1, paddingRight: 10 }}>
              <Text style={styles.controlTitle}>Night Mode (Sleep Hours)</Text>
              <Text style={styles.controlSubtitle}>
                Automatically pauses camera scanning during sleep to ensure complete dark peace and battery conservation.
              </Text>
            </View>
            <Switch
              value={nightMode}
              onValueChange={handleToggleNightMode}
              trackColor={{ false: '#cbd5e1', true: '#93c5fd' }}
              thumbColor={nightMode ? '#0284c7' : '#f8fafc'}
            />
          </View>
        </View>

        {/* Back Button */}
        <TouchableOpacity
          style={styles.doneButton}
          onPress={() => navigation.goBack()}
        >
          <Text style={styles.doneButtonText}>Done / Save Settings</Text>
        </TouchableOpacity>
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
    padding: 16
  },
  headerBox: {
    marginBottom: 16
  },
  headerTitle: {
    fontSize: 22,
    fontWeight: '800',
    color: '#0f172a'
  },
  headerSubtitle: {
    fontSize: 14,
    color: '#64748b',
    marginTop: 6,
    lineHeight: 20
  },
  guaranteeCard: {
    backgroundColor: '#f0fdf4',
    borderWidth: 1,
    borderColor: '#bbf7d0',
    borderRadius: 12,
    padding: 14,
    marginBottom: 16
  },
  guaranteeTitle: {
    fontSize: 14,
    fontWeight: '800',
    color: '#166534',
    marginBottom: 8
  },
  guaranteeText: {
    fontSize: 13,
    color: '#15803d',
    lineHeight: 20,
    marginBottom: 4
  },
  controlCard: {
    backgroundColor: '#ffffff',
    borderWidth: 1,
    borderColor: '#e2e8f0',
    borderRadius: 12,
    padding: 16,
    marginBottom: 14
  },
  controlRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between'
  },
  controlTitle: {
    fontSize: 16,
    fontWeight: '700',
    color: '#0f172a'
  },
  controlSubtitle: {
    fontSize: 13,
    color: '#64748b',
    marginTop: 4,
    lineHeight: 18
  },
  doneButton: {
    backgroundColor: '#0284c7',
    paddingVertical: 14,
    borderRadius: 10,
    alignItems: 'center',
    marginTop: 10
  },
  doneButtonText: {
    color: '#ffffff',
    fontSize: 16,
    fontWeight: '700'
  }
});
