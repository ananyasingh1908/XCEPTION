import React, { useEffect, useState } from 'react';
import { StyleSheet, View, Text, ActivityIndicator, TouchableOpacity } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { NavigationContainer } from '@react-navigation/native';
import AppNavigator from './src/navigation/AppNavigator';
import { initDatabase } from './src/services/database/database';
import { syncService } from './src/services/sync/SyncService';
import { phonePositionService } from './src/services/position/PhonePositionService';
import { fallDetectionService } from './src/services/ml/FallDetectionService';
import { emergencyOrchestrator } from './src/services/emergency/EmergencyOrchestrator';
import { ttsService } from './src/services/voice/TTSService';
import { voiceCommandService } from './src/services/voice/VoiceCommandService';

export default function App() {
  const [isReady, setIsReady] = useState(false);
  const [initError, setInitError] = useState(null);

  const bootstrap = async () => {
    try {
      setIsReady(false);
      setInitError(null);

      // 1. Initialize SQLite database and run pending migrations
      await initDatabase();

      // 2. Start offline-first sync service and network listeners
      syncService.init();

      // 3. Initialize Voice, TTS & Phone Position
      await ttsService.init();
      voiceCommandService.init();
      await phonePositionService.init();
      emergencyOrchestrator.init();

      // 4. Start Fall Detection & Sensor sliding-window engine
      await fallDetectionService.start();

      setIsReady(true);
    } catch (error) {
      console.error('App bootstrap error:', error?.message || error);
      setInitError('Failed to initialize local services. Please restart the app.');
    }
  };

  useEffect(() => {
    bootstrap();

    return () => {
      syncService.destroy();
      fallDetectionService.stop();
    };
  }, []);

  if (initError) {
    return (
      <SafeAreaProvider>
        <View style={styles.centerContainer}>
          <Text style={styles.errorTitle}>Initialization Error</Text>
          <Text style={styles.errorMessage}>{initError}</Text>
          <TouchableOpacity style={styles.retryButton} onPress={bootstrap}>
            <Text style={styles.retryButtonText}>Retry</Text>
          </TouchableOpacity>
        </View>
        <StatusBar style="auto" />
      </SafeAreaProvider>
    );
  }

  if (!isReady) {
    return (
      <SafeAreaProvider>
        <View style={styles.centerContainer}>
          <ActivityIndicator size="large" color="#0284c7" />
          <Text style={styles.loadingText}>Starting FallGuardian Voice & Sensors...</Text>
        </View>
        <StatusBar style="auto" />
      </SafeAreaProvider>
    );
  }

  return (
    <SafeAreaProvider>
      <NavigationContainer>
        <AppNavigator />
      </NavigationContainer>
      <StatusBar style="dark" />
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  centerContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: 24,
    backgroundColor: '#f8fafc'
  },
  loadingText: {
    marginTop: 14,
    fontSize: 16,
    color: '#64748b',
    fontWeight: '500'
  },
  errorTitle: {
    fontSize: 20,
    fontWeight: '700',
    color: '#dc2626',
    marginBottom: 8
  },
  errorMessage: {
    fontSize: 14,
    color: '#64748b',
    textAlign: 'center',
    marginBottom: 20,
    lineHeight: 20
  },
  retryButton: {
    backgroundColor: '#0284c7',
    paddingHorizontal: 24,
    paddingVertical: 12,
    borderRadius: 8
  },
  retryButtonText: {
    color: '#ffffff',
    fontSize: 15,
    fontWeight: '600'
  }
});
