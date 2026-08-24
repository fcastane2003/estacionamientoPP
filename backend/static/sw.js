// Service worker minimo: solo habilita el criterio de "instalable" en Android.
// No cachea nada a proposito -- esta app siempre necesita conexion en vivo
// con el servidor para reconocer placas, asi que no tiene sentido un modo
// offline. Simplemente deja pasar todas las peticiones tal cual.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', () => {});