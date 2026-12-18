import Constants from 'expo-constants';
import * as Device from 'expo-device';
import { Platform } from 'react-native';

const DEFAULT_PORT = '8000';
// Android emulator's alias for the host machine's loopback (127.0.0.1 on your computer).
const ANDROID_EMULATOR_HOST = '10.0.2.2';
const LOOPBACK_HOSTS = ['localhost', '127.0.0.1'];

const isLoopbackUrl = (url: string): boolean =>
  LOOPBACK_HOSTS.some((host) => url.includes(host));

/** Swap the host of `url` (keeping protocol, port and path), or build a default URL if absent. */
const withHost = (url: string | undefined, host: string): string => {
  if (!url) return `http://${host}:${DEFAULT_PORT}`;
  return url.replace(/^(\w+:\/\/)?(localhost|127\.0\.0\.1)/, (_m, protocol) => `${protocol ?? 'http://'}${host}`);
};

export const getApiBaseUrl = (): string => {
  const envUrl = process.env.EXPO_PUBLIC_API_URL;

  // 1. Explicit non-loopback URL in .env (LAN IP or production domain) always wins.
  if (envUrl && !isLoopbackUrl(envUrl)) {
    return envUrl;
  }

  // 2. Web (desktop or mobile browser in LAN): reuse the page's hostname.
  if (Platform.OS === 'web') {
    if (typeof window !== 'undefined' && window.location) {
      const hostname = window.location.hostname;
      if (hostname && !LOOPBACK_HOSTS.includes(hostname)) {
        const protocol = window.location.protocol || 'http:';
        return `${protocol}//${hostname}:${DEFAULT_PORT}`;
      }
    }
    return envUrl || `http://localhost:${DEFAULT_PORT}`;
  }

  // 3. Emulator / simulator: reach the host machine's loopback directly, so it works
  //    even when the backend only binds 127.0.0.1 (e.g. `uvicorn main:app --port 8000`).
  if (!Device.isDevice) {
    return Platform.OS === 'android'
      ? withHost(envUrl, ANDROID_EMULATOR_HOST)
      : withHost(envUrl, 'localhost'); // iOS simulator shares the host's network
  }

  // 4. Physical device via Expo Go / Dev Client: use the dev server's LAN IP.
  //    Requires the backend to listen on 0.0.0.0.
  const hostUri =
    Constants.expoConfig?.hostUri ||
    (Constants as any).manifest?.debuggerHost ||
    (Constants as any).manifest2?.extra?.expoClient?.hostUri;

  if (hostUri) {
    const hostIp = hostUri.split(':')[0];
    if (hostIp && !LOOPBACK_HOSTS.includes(hostIp)) {
      return withHost(envUrl, hostIp);
    }
  }

  return envUrl || `http://localhost:${DEFAULT_PORT}`;
};
