import React from 'react';
import { createStackNavigator } from '@react-navigation/stack';
import HomeScreen from '../screens/HomeScreen';
import ElderProfileSetupScreen from '../screens/ElderProfileSetupScreen';
import RoomSetupScreen from '../screens/RoomSetupScreen';
import PrivacyControlsScreen from '../screens/PrivacyControlsScreen';

const Stack = createStackNavigator();

export default function AppNavigator() {
  return (
    <Stack.Navigator
      initialRouteName="Home"
      screenOptions={{
        headerStyle: {
          backgroundColor: '#ffffff',
          elevation: 1,
          shadowOpacity: 0.05
        },
        headerTintColor: '#0f172a',
        headerTitleStyle: {
          fontWeight: '700',
          fontSize: 18
        },
        headerBackTitleVisible: false
      }}
    >
      <Stack.Screen
        name="Home"
        component={HomeScreen}
        options={{
          headerShown: false
        }}
      />
      <Stack.Screen
        name="ElderProfileSetup"
        component={ElderProfileSetupScreen}
        options={{
          title: 'Elder Profile Setup',
          headerShown: true
        }}
      />
      <Stack.Screen
        name="RoomSetup"
        component={RoomSetupScreen}
        options={{
          title: 'Room Fingerprinting Calibration',
          headerShown: true
        }}
      />
      <Stack.Screen
        name="PrivacyControls"
        component={PrivacyControlsScreen}
        options={{
          title: 'Privacy & Sensor Controls',
          headerShown: true
        }}
      />
    </Stack.Navigator>
  );
}
