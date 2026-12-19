import React, { useState, useEffect } from 'react';
import {
  StyleSheet,
  View,
  Text,
  TouchableOpacity,
  Modal
} from 'react-native';
import { phonePositionService, POSITION_OPTIONS } from '../services/position/PhonePositionService';

export default function PhonePositionSelector({ visible, onClose }) {
  const [selected, setSelected] = useState(phonePositionService.getCurrentPosition());

  useEffect(() => {
    setSelected(phonePositionService.getCurrentPosition());
  }, [visible]);

  const handleSelect = async (pos) => {
    setSelected(pos);
    await phonePositionService.setPositionPreference(pos);
    if (onClose) onClose();
  };

  return (
    <Modal
      visible={visible}
      transparent
      animationType="fade"
      onRequestClose={onClose}
    >
      <View style={styles.modalOverlay}>
        <View style={styles.modalCard}>
          <Text style={styles.modalTitle}>📱 Where are you keeping your phone?</Text>
          <Text style={styles.modalSubtitle}>
            Calibrates impact thresholds and minimizes false alarms.
          </Text>

          <View style={styles.optionsList}>
            {POSITION_OPTIONS.map((pos) => {
              const isCurrent = selected === pos;
              return (
                <TouchableOpacity
                  key={pos}
                  style={[styles.optionItem, isCurrent && styles.optionItemActive]}
                  onPress={() => handleSelect(pos)}
                >
                  <Text style={[styles.optionText, isCurrent && styles.optionTextActive]}>
                    {isCurrent ? '● ' : '○ '} {pos}
                  </Text>
                </TouchableOpacity>
              );
            })}
          </View>

          <TouchableOpacity style={styles.closeButton} onPress={onClose}>
            <Text style={styles.closeButtonText}>Done</Text>
          </TouchableOpacity>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(15, 23, 42, 0.65)',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 20
  },
  modalCard: {
    backgroundColor: '#ffffff',
    borderRadius: 16,
    padding: 20,
    width: '100%',
    maxWidth: 360,
    shadowColor: '#000',
    shadowOpacity: 0.15,
    shadowRadius: 12,
    elevation: 5
  },
  modalTitle: {
    fontSize: 17,
    fontWeight: '800',
    color: '#0f172a',
    marginBottom: 6
  },
  modalSubtitle: {
    fontSize: 13,
    color: '#64748b',
    marginBottom: 16,
    lineHeight: 18
  },
  optionsList: {
    gap: 8,
    marginBottom: 16
  },
  optionItem: {
    backgroundColor: '#f8fafc',
    paddingVertical: 12,
    paddingHorizontal: 14,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: '#e2e8f0'
  },
  optionItemActive: {
    backgroundColor: '#f0f9ff',
    borderColor: '#0284c7'
  },
  optionText: {
    fontSize: 14,
    fontWeight: '600',
    color: '#334155'
  },
  optionTextActive: {
    color: '#0284c7',
    fontWeight: '700'
  },
  closeButton: {
    backgroundColor: '#0284c7',
    paddingVertical: 12,
    borderRadius: 10,
    alignItems: 'center'
  },
  closeButtonText: {
    color: '#ffffff',
    fontSize: 15,
    fontWeight: '700'
  }
});
