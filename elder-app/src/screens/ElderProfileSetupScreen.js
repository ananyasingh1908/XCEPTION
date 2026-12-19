import React, { useState, useEffect } from 'react';
import {
  StyleSheet,
  View,
  Text,
  TextInput,
  TouchableOpacity,
  ScrollView,
  Alert,
  ActivityIndicator,
  KeyboardAvoidingView,
  Platform
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { ElderProfileRepository } from '../services/database/repositories/ElderProfileRepository';
import { syncService } from '../services/sync/SyncService';

export default function ElderProfileSetupScreen({ navigation }) {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [profileId, setProfileId] = useState(null);

  // Form Fields
  const [name, setName] = useState('');
  const [age, setAge] = useState('');
  const [bloodGroup, setBloodGroup] = useState('');
  const [weight, setWeight] = useState('');
  const [height, setHeight] = useState('');

  const [conditions, setConditions] = useState('');
  const [medications, setMedications] = useState('');
  const [allergies, setAllergies] = useState('');

  const [doctorName, setDoctorName] = useState('');
  const [doctorPhone, setDoctorPhone] = useState('');
  const [doctorEmail, setDoctorEmail] = useState('');

  const [statusMessage, setStatusMessage] = useState(null);

  useEffect(() => {
    loadExistingProfile();
  }, []);

  const loadExistingProfile = async () => {
    try {
      setLoading(true);
      const profile = await ElderProfileRepository.getProfile();
      if (profile) {
        setProfileId(profile.id);
        setName(profile.name || '');
        setAge(profile.age ? String(profile.age) : '');
        setBloodGroup(profile.blood_group || '');
        setWeight(profile.weight ? String(profile.weight) : '');
        setHeight(profile.height ? String(profile.height) : '');
        setConditions(profile.conditions || '');
        setMedications(profile.medications || '');
        setAllergies(profile.allergies || '');
        setDoctorName(profile.doctor_name || '');
        setDoctorPhone(profile.doctor_phone || '');
        setDoctorEmail(profile.doctor_email || '');
      }
    } catch (err) {
      console.warn('Could not load profile:', err?.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSaveProfile = async () => {
    // 1. Validation
    if (!name.trim()) {
      Alert.alert('Required Field', 'Please enter the elder\'s full name.');
      return;
    }

    if (!age.trim() || isNaN(parseInt(age, 10)) || parseInt(age, 10) <= 0) {
      Alert.alert('Invalid Age', 'Please enter a valid age in years.');
      return;
    }

    setSaving(true);
    setStatusMessage(null);

    const profileData = {
      ...(profileId ? { id: profileId } : {}),
      name: name.trim(),
      age: parseInt(age.trim(), 10),
      blood_group: bloodGroup.trim().toUpperCase(),
      weight: weight.trim() ? parseFloat(weight.trim()) : null,
      height: height.trim() ? parseFloat(height.trim()) : null,
      conditions: conditions.trim(),
      medications: medications.trim(),
      allergies: allergies.trim(),
      doctor_name: doctorName.trim(),
      doctor_phone: doctorPhone.trim(),
      doctor_email: doctorEmail.trim()
    };

    try {
      // 2. Save offline-first to SQLite & enqueue sync
      const saved = await syncService.saveElderProfile(profileData);
      setProfileId(saved.id);

      setStatusMessage({
        type: 'success',
        text: '✓ Profile saved locally in SQLite and queued for cloud sync!'
      });

      Alert.alert(
        'Profile Saved',
        'Elder profile has been securely saved to local storage.',
        [
          {
            text: 'Return Home',
            onPress: () => navigation.navigate('Home', { refresh: Date.now() })
          },
          { text: 'Stay Here', style: 'cancel' }
        ]
      );
    } catch (error) {
      console.error('Error saving elder profile:', error);
      Alert.alert('Save Error', 'Failed to save profile locally. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <SafeAreaView style={styles.centerContainer}>
        <ActivityIndicator size="large" color="#0284c7" />
        <Text style={styles.loadingText}>Loading Profile...</Text>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.container} edges={['bottom', 'left', 'right']}>
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      >
        <ScrollView
          contentContainerStyle={styles.scrollContent}
          showsVerticalScrollIndicator={false}
        >
          {statusMessage && (
            <View style={styles.statusBanner}>
              <Text style={styles.statusBannerText}>{statusMessage.text}</Text>
            </View>
          )}

          {/* Section 1: Personal Information */}
          <View style={styles.sectionCard}>
            <Text style={styles.sectionHeader}>👤 PERSONAL INFORMATION</Text>

            <Text style={styles.label}>Full Name *</Text>
            <TextInput
              style={styles.input}
              placeholder="e.g. Eleanor Vance"
              placeholderTextColor="#94a3b8"
              value={name}
              onChangeText={setName}
            />

            <View style={styles.row}>
              <View style={styles.halfCol}>
                <Text style={styles.label}>Age (Years) *</Text>
                <TextInput
                  style={styles.input}
                  placeholder="e.g. 78"
                  placeholderTextColor="#94a3b8"
                  keyboardType="numeric"
                  value={age}
                  onChangeText={setAge}
                />
              </View>

              <View style={styles.halfCol}>
                <Text style={styles.label}>Blood Group</Text>
                <TextInput
                  style={styles.input}
                  placeholder="e.g. O+, A+, B-"
                  placeholderTextColor="#94a3b8"
                  autoCapitalize="characters"
                  value={bloodGroup}
                  onChangeText={setBloodGroup}
                />
              </View>
            </View>

            <View style={styles.row}>
              <View style={styles.halfCol}>
                <Text style={styles.label}>Weight (kg)</Text>
                <TextInput
                  style={styles.input}
                  placeholder="e.g. 64.5"
                  placeholderTextColor="#94a3b8"
                  keyboardType="numeric"
                  value={weight}
                  onChangeText={setWeight}
                />
              </View>

              <View style={styles.halfCol}>
                <Text style={styles.label}>Height (cm)</Text>
                <TextInput
                  style={styles.input}
                  placeholder="e.g. 165"
                  placeholderTextColor="#94a3b8"
                  keyboardType="numeric"
                  value={height}
                  onChangeText={setHeight}
                />
              </View>
            </View>
          </View>

          {/* Section 2: Medical Information */}
          <View style={styles.sectionCard}>
            <Text style={styles.sectionHeader}>🏥 MEDICAL INFORMATION</Text>

            <Text style={styles.label}>Known Health Conditions</Text>
            <TextInput
              style={[styles.input, styles.multilineInput]}
              placeholder="e.g. Hypertension, Mild Osteoporosis, Balance Disorder"
              placeholderTextColor="#94a3b8"
              multiline
              numberOfLines={3}
              value={conditions}
              onChangeText={setConditions}
            />

            <Text style={styles.label}>Current Medications</Text>
            <TextInput
              style={[styles.input, styles.multilineInput]}
              placeholder="e.g. Lisinopril 10mg (morning), Calcium D3"
              placeholderTextColor="#94a3b8"
              multiline
              numberOfLines={3}
              value={medications}
              onChangeText={setMedications}
            />

            <Text style={styles.label}>Allergies</Text>
            <TextInput
              style={[styles.input, styles.multilineInput]}
              placeholder="e.g. Penicillin, Peanuts, Latex (or None)"
              placeholderTextColor="#94a3b8"
              multiline
              numberOfLines={2}
              value={allergies}
              onChangeText={setAllergies}
            />
          </View>

          {/* Section 3: Doctor Information */}
          <View style={styles.sectionCard}>
            <Text style={styles.sectionHeader}>🩺 DOCTOR INFORMATION</Text>

            <Text style={styles.label}>Primary Doctor Name</Text>
            <TextInput
              style={styles.input}
              placeholder="e.g. Dr. Robert Chen"
              placeholderTextColor="#94a3b8"
              value={doctorName}
              onChangeText={setDoctorName}
            />

            <Text style={styles.label}>Doctor Phone Number</Text>
            <TextInput
              style={styles.input}
              placeholder="e.g. +1 555-019-2834"
              placeholderTextColor="#94a3b8"
              keyboardType="phone-pad"
              value={doctorPhone}
              onChangeText={setDoctorPhone}
            />

            <Text style={styles.label}>Doctor Email</Text>
            <TextInput
              style={styles.input}
              placeholder="e.g. dr.chen@hospital.org"
              placeholderTextColor="#94a3b8"
              keyboardType="email-address"
              autoCapitalize="none"
              value={doctorEmail}
              onChangeText={setDoctorEmail}
            />
          </View>

          {/* Save Button */}
          <TouchableOpacity
            style={[styles.saveButton, saving && styles.saveButtonDisabled]}
            onPress={handleSaveProfile}
            disabled={saving}
            activeOpacity={0.8}
          >
            {saving ? (
              <ActivityIndicator color="#ffffff" />
            ) : (
              <Text style={styles.saveButtonText}>SAVE PROFILE</Text>
            )}
          </TouchableOpacity>
        </ScrollView>
      </KeyboardAvoidingView>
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
    color: '#64748b',
    fontWeight: '500'
  },
  scrollContent: {
    padding: 16,
    paddingBottom: 40
  },
  statusBanner: {
    backgroundColor: '#ecfdf5',
    borderColor: '#10b981',
    borderWidth: 1,
    borderRadius: 8,
    padding: 12,
    marginBottom: 16
  },
  statusBannerText: {
    color: '#065f46',
    fontWeight: '600',
    fontSize: 14
  },
  sectionCard: {
    backgroundColor: '#ffffff',
    borderRadius: 12,
    padding: 16,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#e2e8f0',
    shadowColor: '#000',
    shadowOpacity: 0.04,
    shadowOffset: { width: 0, height: 2 },
    shadowRadius: 6,
    elevation: 2
  },
  sectionHeader: {
    fontSize: 15,
    fontWeight: '700',
    color: '#0369a1',
    marginBottom: 14,
    letterSpacing: 0.5
  },
  label: {
    fontSize: 14,
    fontWeight: '600',
    color: '#334155',
    marginBottom: 6,
    marginTop: 6
  },
  input: {
    backgroundColor: '#f1f5f9',
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#cbd5e1',
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 15,
    color: '#0f172a',
    marginBottom: 6
  },
  multilineInput: {
    minHeight: 70,
    textAlignVertical: 'top'
  },
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    gap: 12
  },
  halfCol: {
    flex: 1
  },
  saveButton: {
    backgroundColor: '#0284c7',
    borderRadius: 10,
    paddingVertical: 16,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 8,
    marginBottom: 24,
    shadowColor: '#0284c7',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.25,
    shadowRadius: 8,
    elevation: 4
  },
  saveButtonDisabled: {
    backgroundColor: '#94a3b8'
  },
  saveButtonText: {
    color: '#ffffff',
    fontSize: 16,
    fontWeight: '700',
    letterSpacing: 0.5
  }
});
