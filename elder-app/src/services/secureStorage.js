import * as SecureStore from 'expo-secure-store';

/**
 * Secure Storage wrapper for sensitive credentials/tokens
 */
export const SecureStorageService = {
  async setItem(key, value) {
    try {
      await SecureStore.setItemAsync(key, String(value));
      return true;
    } catch (error) {
      console.warn('SecureStore set error:', error?.message || 'Storage unavailable');
      return false;
    }
  },

  async getItem(key) {
    try {
      return await SecureStore.getItemAsync(key);
    } catch (error) {
      console.warn('SecureStore get error:', error?.message || 'Storage unavailable');
      return null;
    }
  },

  async removeItem(key) {
    try {
      await SecureStore.deleteItemAsync(key);
      return true;
    } catch (error) {
      console.warn('SecureStore delete error:', error?.message || 'Storage unavailable');
      return false;
    }
  }
};

export default SecureStorageService;
