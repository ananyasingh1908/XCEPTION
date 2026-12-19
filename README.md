# GuardianPulse

A comprehensive fall detection and emergency response system.

## Project Structure

```
/fall-guardian
  ├── /elder-app        → Expo React Native Android app (Fall Detection Client)
  ├── /caregiver-app    → Expo React Native Android app (Caregiver Alerts Client)
  ├── /dashboard        → React.js Web App (Admin / Monitoring Dashboard)
  ├── /backend          → Node.js Express server (Alert routing, Firebase, Twilio)
  └── /ml-models        → TFLite models directory
```

## Subprojects Overview

- **[elder-app](file:///c:/Users/ANANYA%20SINGH/FallGaurd/fall-guardian/elder-app)**: Expo React Native application designed for elderly users with sensor-based fall detection.
- **[caregiver-app](file:///c:/Users/ANANYA%20SINGH/FallGaurd/fall-guardian/caregiver-app)**: Expo React Native application designed for caregivers to receive real-time alerts.
- **[dashboard](file:///c:/Users/ANANYA%20SINGH/FallGaurd/fall-guardian/dashboard)**: React.js web dashboard for centralized monitoring.
- **[backend](file:///c:/Users/ANANYA%20SINGH/FallGaurd/fall-guardian/backend)**: Express server integrating Firebase Admin SDK and Twilio for SMS/voice notifications.
- **[ml-models](file:///c:/Users/ANANYA%20SINGH/FallGaurd/fall-guardian/ml-models)**: Directory for hosting and storing TensorFlow Lite model binaries.
