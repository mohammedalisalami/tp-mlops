// Adresse de l'API vue depuis l'appareil qui fait tourner l'application.
// Sur un telephone, "localhost" designe le telephone lui-meme : il faut l'adresse du poste.
// Expo Go connait deja cette adresse (c'est celle du serveur Expo qu'il a scanne dans le
// QR code) : on la reutilise, avec le port de l'API. Rien a modifier a la main.
import Constants from 'expo-constants';
import { Platform } from 'react-native';
import { API } from './config';

const PORT_API = new URL(API.url).port || '8000';

function hoteDuPoste() {
  if (Platform.OS === 'web') return window.location.hostname;       // npm run web
  const hostUri = Constants.expoConfig?.hostUri;                    // ex. "10.22.248.229:8081"
  return hostUri ? hostUri.split(':')[0] : null;
}

const hote = hoteDuPoste();
export const API_APPAREIL = hote ? { ...API, url: `http://${hote}:${PORT_API}` } : API;
