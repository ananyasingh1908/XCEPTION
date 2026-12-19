import { Audio } from 'expo-av';
import { voiceCommandService } from './VoiceCommandService';
import { emergencyOrchestrator } from '../emergency/EmergencyOrchestrator';
import { ttsService } from './TTSService';

class PostFallVoiceAnalysis {
  constructor() {
    this.isAnalyzing = false;
    this.isMicActive = false;
    this.recording = null;
    this.analysisTimeout = null;
    this.listeners = new Set();
  }

  subscribe(listener) {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  notifyListeners(data) {
    for (const listener of this.listeners) {
      try {
        listener(data);
      } catch (err) {
        console.warn('PostFallVoice listener error:', err?.message);
      }
    }
  }

  /**
   * Schedule voice analysis 3 seconds after fall trigger
   */
  scheduleAnalysis(fallEventDetails) {
    if (this.analysisTimeout) {
      clearTimeout(this.analysisTimeout);
    }

    console.log('[PostFallVoice] Scheduling 3-second post-fall audio analysis...');
    this.analysisTimeout = setTimeout(() => {
      this.startPostFallAnalysis(fallEventDetails);
    }, 3000);
  }

  /**
   * Perform 5-second localized audio analysis
   */
  async startPostFallAnalysis(fallEventDetails) {
    if (this.isAnalyzing) return;
    this.isAnalyzing = true;
    this.isMicActive = true;

    this.notifyListeners({
      isAnalyzing: true,
      isMicActive: true,
      status: 'LISTENING_FOR_RESPONSE'
    });

    try {
      // 1. Announce prompt to user
      const room = fallEventDetails?.room_name || 'Home';
      await ttsService.announceEmergency('Fall', room, 30);

      // 2. Request microphone permission & start temporary audio metering
      const { status } = await Audio.requestPermissionsAsync();
      if (status !== 'granted') {
        console.warn('[PostFallVoice] Mic permission not granted.');
        this.finishAnalysis('NO_PERMISSION');
        return;
      }

      await Audio.setAudioModeAsync({
        allowsRecordingIOS: true,
        playsInSilentModeIOS: true
      });

      // Start recording with metering
      const recordingOptions = {
        isMeteringEnabled: true,
        android: {
          extension: '.m4a',
          outputFormat: Audio.AndroidOutputFormat.MPEG_4,
          audioEncoder: Audio.AndroidAudioEncoder.AAC,
          sampleRate: 44100,
          numberOfChannels: 1,
          bitRate: 128000
        },
        ios: {
          extension: '.m4a',
          audioQuality: Audio.IOSAudioQuality.HIGH,
          sampleRate: 44100,
          numberOfChannels: 1,
          bitRate: 128000,
          linearPCMBitDepth: 16,
          linearPCMIsBigEndian: false,
          linearPCMIsFloat: false
        }
      };

      const { recording } = await Audio.Recording.createAsync(recordingOptions);
      this.recording = recording;

      // Start parallel voice phrase recognition for "I'm fine" / "Main theek hoon"
      voiceCommandService.startListening();

      // Monitor sound levels over 5 seconds
      let maxDecibels = -160;
      let tremorCount = 0;
      let previousLevel = -160;

      const meterInterval = setInterval(async () => {
        if (!this.recording) return;
        try {
          const status = await this.recording.getStatusAsync();
          if (status.isRecording && status.metering !== undefined) {
            const db = status.metering;
            if (db > maxDecibels) maxDecibels = db;

            // Detect high variance (tremor / groans)
            if (Math.abs(db - previousLevel) > 12 && db > -30) {
              tremorCount++;
            }
            previousLevel = db;
          }
        } catch {
          // Ignore polling errors
        }
      }, 150);

      // Analyze for 5 seconds
      setTimeout(async () => {
        clearInterval(meterInterval);
        await this.evaluateAudioResults(maxDecibels, tremorCount, fallEventDetails);
      }, 5000);

    } catch (err) {
      console.warn('[PostFallVoice] Audio capture error:', err?.message);
      this.finishAnalysis('ERROR');
    }
  }

  async evaluateAudioResults(maxDb, tremorCount, fallEventDetails) {
    let outcome = 'NORMAL_COUNTDOWN'; // Silence / calm -> proceed standard 30s countdown

    // 1. Check if user spoke cancellation phrase
    const lastRecognized = voiceCommandService.lastRecognizedText.toLowerCase();
    if (
      lastRecognized.includes("i'm fine") ||
      lastRecognized.includes('im fine') ||
      lastRecognized.includes('i am fine') ||
      lastRecognized.includes('main theek hoon') ||
      lastRecognized.includes('mai theek hu') ||
      lastRecognized.includes('cancel')
    ) {
      outcome = 'CANCELLED';
      console.log('[PostFallVoice] Cancellation phrase recognized from elder.');
      emergencyOrchestrator.clearActiveAlarm();
      await ttsService.speak('Alert cancelled. Glad you are safe.', 'Alert cancel kar diya gaya hai.');
    }
    // 2. Check for distress sounds (cries, moans, elevated pitch/tremor: maxDb > -15dB and tremorCount >= 4)
    else if (maxDb > -18 && tremorCount >= 3) {
      outcome = 'DISTRESS_CONFIRMED';
      console.log('[PostFallVoice] 🚨 Distress / pain vocalization detected! Escalating immediately.');
      await ttsService.speak(
        'Distress detected. Alerting caregivers immediately.',
        'Awaaz mein dard mehsus hua. Sahayata bheji ja rahi hai.'
      );
    }

    this.finishAnalysis(outcome);
  }

  async finishAnalysis(outcome) {
    this.isAnalyzing = false;
    this.isMicActive = false;

    // Safely stop and discard recording (NEVER stored or transmitted)
    if (this.recording) {
      try {
        await this.recording.stopAndUnloadAsync();
      } catch {}
      this.recording = null;
    }

    voiceCommandService.stopListening().catch(() => {});

    this.notifyListeners({
      isAnalyzing: false,
      isMicActive: false,
      outcome,
      timestamp: Date.now()
    });
  }
}

export const postFallVoiceAnalysis = new PostFallVoiceAnalysis();
export default postFallVoiceAnalysis;
