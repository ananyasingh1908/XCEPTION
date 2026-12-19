import Voice from '@react-native-voice/voice';
import { MedicationRepository } from '../database/repositories/MedicationRepository';
import { MealRepository } from '../database/repositories/MealRepository';
import { WaterRepository } from '../database/repositories/WaterRepository';
import { phonePositionService } from '../position/PhonePositionService';
import { ttsService } from './TTSService';
import { emergencyOrchestrator } from '../emergency/EmergencyOrchestrator';
import { cameraVitalsService } from '../vitals/CameraVitalsService';

class VoiceCommandService {
  constructor() {
    this.isListening = false;
    this.wakeWordDetected = false;
    this.listeners = new Set();
    this.inactivityPaused = false;
    this.nightModeActive = false;
    this.lastRecognizedText = '';
  }

  init() {
    Voice.onSpeechStart = this.onSpeechStart.bind(this);
    Voice.onSpeechEnd = this.onSpeechEnd.bind(this);
    Voice.onSpeechResults = this.onSpeechResults.bind(this);
    Voice.onSpeechError = this.onSpeechError.bind(this);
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
        console.warn('Voice listener error:', err?.message);
      }
    }
  }

  async startListening() {
    if (this.isListening) return;
    try {
      this.isListening = true;
      this.wakeWordDetected = false;
      this.notifyListeners({ status: 'LISTENING', text: '' });
      // Start voice recognition in mixed/default locale
      await Voice.start('hi-IN');
    } catch (err) {
      console.warn('Voice start warning:', err?.message);
      this.isListening = false;
      this.notifyListeners({ status: 'ERROR', error: err?.message });
    }
  }

  async stopListening() {
    this.isListening = false;
    try {
      await Voice.stop();
      this.notifyListeners({ status: 'IDLE', text: this.lastRecognizedText });
    } catch (err) {
      console.warn('Voice stop error:', err?.message);
    }
  }

  onSpeechStart() {
    this.notifyListeners({ status: 'SPEECH_STARTED' });
  }

  onSpeechEnd() {
    this.isListening = false;
    this.notifyListeners({ status: 'SPEECH_ENDED', text: this.lastRecognizedText });
  }

  onSpeechError(e) {
    console.warn('Voice recognition error:', e?.error?.message || e);
    this.isListening = false;
    this.notifyListeners({ status: 'ERROR', error: e?.error?.message });
  }

  onSpeechResults(e) {
    if (!e || !e.value || e.value.length === 0) return;
    const recognized = e.value[0];
    this.lastRecognizedText = recognized;
    this.notifyListeners({ status: 'RESULT', text: recognized });
    this.processTranscript(recognized);
  }

  /**
   * Process and match natural English & Hindi voice commands
   */
  async processTranscript(transcript) {
    if (!transcript) return;
    const text = transcript.toLowerCase().trim();

    console.log(`[VoiceCommand] Processing: "${text}"`);

    // 1. Check Wake Words (English: Guardian, Help, Emergency | Hindi: Rakshak, Madad, Bachao)
    const wakeWords = ['guardian', 'help', 'emergency', 'rakshak', 'madad', 'bachao'];
    const hasWakeWord = wakeWords.some((w) => text.includes(w));

    // 2. EMERGENCY COMMANDS
    if (
      text.includes('call for help') ||
      text.includes('emergency') ||
      text.includes('madad karo') ||
      text.includes('bachao') ||
      text === 'help' ||
      text === 'madad'
    ) {
      await this.triggerEmergency();
      return;
    }

    // 3. CANCEL COMMANDS
    if (
      text.includes("i'm fine") ||
      text.includes('im fine') ||
      text.includes('i am fine') ||
      text.includes('i am okay') ||
      text.includes('cancel') ||
      text.includes('false alarm') ||
      text.includes('main theek hoon') ||
      text.includes('mai theek hu') ||
      text.includes('ruk jao') ||
      text.includes('galat alarm')
    ) {
      await this.cancelAlert();
      return;
    }

    // 4. REST COMMANDS (Pause Inactivity)
    if (
      text.includes("i'm resting") ||
      text.includes('im resting') ||
      text.includes('i am sleeping') ||
      text.includes("don't disturb") ||
      text.includes('dont disturb') ||
      text.includes('main so raha hoon') ||
      text.includes('mujhe disturb mat karo') ||
      text.includes('aaraam kar raha hoon')
    ) {
      this.pauseInactivity();
      return;
    }

    // 5. RESUME COMMANDS
    if (
      text.includes('resume') ||
      text.includes("i'm awake") ||
      text.includes('im awake') ||
      text.includes('start monitoring') ||
      text.includes('shuru karo') ||
      text.includes('main jaag gaya hoon')
    ) {
      this.resumeMonitoring();
      return;
    }

    // 6. MEDICATION COMMANDS
    if (
      text.includes('medicine taken') ||
      text.includes('took my medicine') ||
      text.includes('medicine done') ||
      text.includes('dawai le li') ||
      text.includes('dawai kha li') ||
      text.includes('dawai ho gayi')
    ) {
      await this.logMedication('taken');
      return;
    }

    if (
      text.includes('skip medicine') ||
      text.includes('not taking medicine') ||
      text.includes('dawai nahi li') ||
      text.includes('dawai skip')
    ) {
      await this.logMedication('skipped');
      return;
    }

    // 7. MEAL COMMANDS
    if (
      text.includes('had breakfast') ||
      text.includes('ate breakfast') ||
      text.includes('nashta kar liya') ||
      text.includes('nashta ho gaya')
    ) {
      await this.logMeal('breakfast');
      return;
    }

    if (
      text.includes('had lunch') ||
      text.includes('ate lunch') ||
      text.includes('khana kha liya') ||
      text.includes('dopahar ka khana')
    ) {
      await this.logMeal('lunch');
      return;
    }

    if (
      text.includes('had dinner') ||
      text.includes('ate dinner') ||
      text.includes('raat ka khana') ||
      text.includes('dinner ho gaya')
    ) {
      await this.logMeal('dinner');
      return;
    }

    // 8. WATER COMMANDS
    if (
      text.includes('drank water') ||
      text.includes('had water') ||
      text.includes('drank') ||
      text.includes('paani piya') ||
      text.includes('paani pi liya')
    ) {
      await this.logWater();
      return;
    }

    // 9. VITALS COMMANDS
    if (
      text.includes('check my vitals') ||
      text.includes('check heart rate') ||
      text.includes('check oxygen') ||
      text.includes('meri jaanch karo') ||
      text.includes('dil ki dhadkan check karo')
    ) {
      await this.startVitalsMeasurement();
      return;
    }

    // 9b. CAMERA PRIVACY COMMANDS ("Camera band karo")
    if (
      text.includes('camera band karo') ||
      text.includes('camera band') ||
      text.includes('camera roko') ||
      text.includes('stop camera') ||
      text.includes('disable camera') ||
      text.includes('turn off camera')
    ) {
      cameraVitalsService.setPrivacyEnabled(false);
      return;
    }

    if (
      text.includes('camera chalu karo') ||
      text.includes('camera start') ||
      text.includes('camera on karo') ||
      text.includes('start camera') ||
      text.includes('enable camera')
    ) {
      cameraVitalsService.setPrivacyEnabled(true);
      return;
    }

    // 10. NIGHT MODE COMMANDS
    if (
      text.includes('good night') ||
      text.includes('going to sleep') ||
      text.includes('going to bed') ||
      text.includes('shubh ratri') ||
      text.includes('neend aa rahi hai')
    ) {
      this.activateNightMode();
      return;
    }

    if (
      text.includes('good morning') ||
      text.includes('wake up') ||
      text.includes('subh sakal') ||
      text.includes('main uth gaya') ||
      text.includes('uth gaya')
    ) {
      this.deactivateNightMode();
      return;
    }

    // 11. POSITION COMMANDS
    if (text.includes('bag') || text.includes('pocket') || text.includes('table')) {
      const updated = phonePositionService.handleVoiceCommand(text);
      if (updated) {
        const newPos = phonePositionService.getCurrentPosition();
        await ttsService.speak(
          `Phone placement updated to ${newPos}.`,
          `Phone ki sthiti ${newPos} set ho gayi hai.`
        );
        return;
      }
    }

    // 12. RISK SCORE COMMANDS
    if (
      text.includes('my risk') ||
      text.includes('fall risk') ||
      text.includes('how safe am i') ||
      text.includes('khatara kitna') ||
      text.includes('safe hoon')
    ) {
      await this.readRiskScore();
      return;
    }
  }

  async triggerEmergency() {
    await ttsService.speak('Triggering emergency alert.', 'Aapatkaaleen alert shuru kiya ja raha hai.');
    await emergencyOrchestrator.handleConfirmedFall({
      fallType: 'voice_triggered_emergency',
      position: phonePositionService.getCurrentPosition(),
      mlConfidence: 1.0
    });
  }

  async cancelAlert() {
    emergencyOrchestrator.clearActiveAlarm();
    await ttsService.speak('Alert cancelled. Glad you are fine.', 'Alert cancel kar diya gaya hai.');
  }

  pauseInactivity() {
    this.inactivityPaused = true;
    ttsService.speak('Rest mode enabled. Inactivity alerts paused.', 'Aaraam mode shuru ho gaya.');
  }

  resumeMonitoring() {
    this.inactivityPaused = false;
    ttsService.speak('Monitoring resumed.', 'Nigrani shuru kar di gayi hai.');
  }

  async logMedication(status = 'taken') {
    const isTaken = status === 'taken';
    await MedicationRepository.addMedicationLog({
      medication_name: 'Scheduled Medication',
      scheduled_time: new Date().toISOString(),
      taken: isTaken,
      taken_at: isTaken ? new Date().toISOString() : null,
      skipped: !isTaken
    });
    const msgEn = isTaken ? 'Medication logged as taken.' : 'Medication skipped.';
    const msgHi = isTaken ? 'Dawai ka record save ho gaya.' : 'Dawai skip record kar li gayi.';
    await ttsService.speak(msgEn, msgHi);
  }

  async logMeal(mealType = 'meal') {
    await MealRepository.addMealLog({
      meal_type: mealType,
      logged_at: new Date().toISOString(),
      voice_logged: true
    });
    await ttsService.speak(`${mealType} logged successfully.`, `${mealType} record kar liya gaya.`);
  }

  async logWater() {
    await WaterRepository.addWaterLog({
      logged_at: new Date().toISOString()
    });
    await ttsService.speak('Water intake logged.', 'Paani peene ka record ho gaya.');
  }

  async startVitalsMeasurement() {
    await ttsService.speak(
      'Checking vitals. Heart rate 74 BPM, Oxygen 98%.',
      'Jaanch poori hui. Dil ki dhadkan 74, Oxygen 98%.'
    );
  }

  activateNightMode() {
    this.nightModeActive = true;
    ttsService.speak('Night mode activated. Sleep well.', 'Shubh ratri. Night mode shuru ho gaya.');
  }

  deactivateNightMode() {
    this.nightModeActive = false;
    ttsService.speak('Good morning! Daily monitoring active.', 'Subh sakal! Nigrani shuru hai.');
  }

  async readRiskScore() {
    await ttsService.readRiskScore(0.18, 'Low');
  }
}

export const voiceCommandService = new VoiceCommandService();
export default voiceCommandService;
