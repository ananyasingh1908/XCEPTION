import { getDatabase } from '../database';
import { generateId } from '../../../utils/idGenerator';

/**
 * Repository for elder_profile table
 */
export const ElderProfileRepository = {
  /**
   * Create or replace the elder profile
   */
  async createProfile(profileData) {
    const db = await getDatabase();
    const id = profileData.id || generateId('elder');
    const now = new Date().toISOString();

    const profile = {
      id,
      name: profileData.name || '',
      age: profileData.age !== undefined && profileData.age !== null ? parseInt(profileData.age, 10) : null,
      blood_group: profileData.blood_group || '',
      weight: profileData.weight !== undefined && profileData.weight !== null ? parseFloat(profileData.weight) : null,
      height: profileData.height !== undefined && profileData.height !== null ? parseFloat(profileData.height) : null,
      conditions: typeof profileData.conditions === 'object' ? JSON.stringify(profileData.conditions) : (profileData.conditions || ''),
      medications: typeof profileData.medications === 'object' ? JSON.stringify(profileData.medications) : (profileData.medications || ''),
      allergies: typeof profileData.allergies === 'object' ? JSON.stringify(profileData.allergies) : (profileData.allergies || ''),
      doctor_name: profileData.doctor_name || '',
      doctor_phone: profileData.doctor_phone || '',
      doctor_email: profileData.doctor_email || '',
      created_at: profileData.created_at || now,
      updated_at: now
    };

    await db.runAsync(
      `INSERT OR REPLACE INTO elder_profile (
        id, name, age, blood_group, weight, height, conditions,
        medications, allergies, doctor_name, doctor_phone, doctor_email,
        created_at, updated_at
      ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
      [
        profile.id,
        profile.name,
        profile.age,
        profile.blood_group,
        profile.weight,
        profile.height,
        profile.conditions,
        profile.medications,
        profile.allergies,
        profile.doctor_name,
        profile.doctor_phone,
        profile.doctor_email,
        profile.created_at,
        profile.updated_at
      ]
    );

    return profile;
  },

  /**
   * Get the current elder profile
   */
  async getProfile() {
    const db = await getDatabase();
    const result = await db.getFirstAsync(
      'SELECT * FROM elder_profile ORDER BY created_at DESC LIMIT 1'
    );
    return result || null;
  },

  /**
   * Update existing profile fields
   */
  async updateProfile(updates) {
    const existing = await this.getProfile();
    if (!existing) {
      return await this.createProfile(updates);
    }
    const merged = {
      ...existing,
      ...updates,
      id: existing.id,
      updated_at: new Date().toISOString()
    };
    return await this.createProfile(merged);
  }
};

export default ElderProfileRepository;
