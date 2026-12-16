# Habib-main

Existing Python/Aiohttp project with Firebase Realtime Database persistence.

## Deployment

See `RAILWAY-DEPLOY.md` for Railway Variables, Firebase service-account setup,
legacy JSON migration, and verification instructions.

Required Railway Variables:

- `FIREBASE_DATABASE_URL`
- `FIREBASE_SERVICE_ACCOUNT_JSON`
The existing admin password remains unchanged; no `ADMIN_PASSWORD` variable is needed.

The Firebase Admin SDK is used only by the Python backend. Do not commit a real
service-account JSON file or private key.

## User authentication setup

The login page uses Firebase Authentication (Email/Password and Google). In Firebase Console, enable both providers and add your deployed domain under Authentication > Settings > Authorized domains. Password reset emails are sent by Firebase Authentication. The Python backend verifies Firebase ID tokens using the Firebase Admin service account already configured for Realtime Database.

Keep `FIREBASE_DATABASE_URL` and `FIREBASE_SERVICE_ACCOUNT_JSON` configured in Railway. Never put the service-account JSON/private key in the browser or commit it to the repository. The Firebase Web API key in `templates/login.html` is public web-app configuration.
