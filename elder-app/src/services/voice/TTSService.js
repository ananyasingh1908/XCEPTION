import * as Speech from 'expo-speech';
import { ElderProfileRepository } from '../database/repositories/ElderProfileRepository';

class TTSService {
  constructor() {
    this.preferredLanguage = 'hi'; // Default: Hindi ('hi') or English ('en')
    this.isSpeaking = false;
  }

  async init() {
    try {
      const profile = await ElderProfileRepository.getProfile();
      if (profile && profile.preferred_language) {
        this.preferredLanguage = profile.preferred_language.toLowerCase().startsWith('en') ? 'en' : 'hi';
      }
    } catch {
      this.preferredLanguage = 'hi';
    }
  }

  setLanguage(lang) {
    this.preferredLanguage = lang.toLowerCase().startsWith('en') ? 'en' : 'hi';
  }

  getLanguage() {
    return this.preferredLanguage;
  }

  /**
   * Speak localized message
   */
  async speak(textEn, textHi, options = {}) {
    try {
      await Speech.stop();
      const isHindi = this.preferredLanguage === 'hi';
      const textToSpeak = isHindi ? (textHi || textEn) : (textEn || textHi);
      const languageCode = isHindi ? 'hi-IN' : 'en-US';

      Speech.speak(textToSpeak, {
        language: languageCode,
        pitch: options.pitch || 1.0,
        rate: options.rate || 0.9,
        onStart: () => { this.isSpeaking = true; },
        onDone: () => { this.isSpeaking = false; },
        onStopped: () => { this.isSpeaking = false; },
        onError: () => { this.isSpeaking = false; }
      });
    } catch (err) {
      console.warn('TTS speak error:', err?.message);
      this.isSpeaking = false;
    }
  }

  stop() {
    Speech.stop().catch(() => {});
    this.isSpeaking = false;
  }

  // 1. announceEmergency
  async announceEmergency(type = 'Fall', room = 'Home', countdown = 30) {
    const en = `${type} detected in ${room}. Say I'm fine to cancel. ${countdown}`;
    const hi = `${room} mein girne ka pata chala. Ruk jane ke liye 'Main theek hoon' bolen.`;
    await this.speak(en, hi, { rate: 0.95 });
  }

  // 2. remindMedication
  async remindMedication(name = 'Medicine', dosage = '1 tablet') {
    const en = `Time for your ${name}. ${dosage}.`;
    const hi = `Aapki ${name} dawai ka samay ho gaya. ${dosage}.`;
    await this.speak(en, hi);
  }

  // 3. remindMeal
  async remindMeal(mealType = 'meal') {
    const en = `Time for ${mealType}. Please eat something.`;
    const hi = `${mealType} ka samay ho gaya. Kuch khana khayein.`;
    await this.speak(en, hi);
  }

  // 4. remindWater
  async remindWater() {
    const en = `Please drink some water. Stay hydrated.`;
    const hi = `Paani peena mat bhulen. Paani pi lijiye.`;
    await this.speak(en, hi);
  }

  // 5. announceRoomExit
  async announceRoomExit() {
    const en = `You have left your safe area.`;
    const hi = `Aap apne surakshit kshetra se bahar aa gaye.`;
    await this.speak(en, hi);
  }

  // 6. announceBatteryLow
  async announceBatteryLow(percent = 15) {
    const en = `Battery at ${percent}%. Please charge phone.`;
    const hi = `Battery ${percent}% hai. Phone charge karein.`;
    await this.speak(en, hi);
  }

  // 7. announceInactivityCheck
  async announceInactivityCheck() {
    const en = `Are you okay? Say I'm fine if you're alright.`;
    const hi = `Kya aap theek hain? Theek hone par 'Main theek hoon' bolen.`;
    await this.speak(en, hi);
  }

  // 8. readRiskScore
  async readRiskScore(score = 0.2, level = 'Low') {
    const en = `Your fall risk today is ${level}.`;
    const hi = `Aaj aapka girne ka khatara ${level} hai.`;
    await this.speak(en, hi);
  }

  // 9. announceVitals
  async announceVitals(hr = 72, spo2 = 98) {
    const en = `Heart rate: ${hr} BPM. Oxygen: ${spo2}%.`;
    const hi = `Dil ki dhadkan: ${hr}. Oxygen: ${spo2}%.`;
    await this.speak(en, hi);
  }
}

export const ttsService = new TTSService();
export default ttsService;
