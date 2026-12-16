FTC GLORY update
- Changed visible website branding from JXE to FTC across HTML pages.
- Updated user-facing app labels and newly generated coupon prefix to FTC.
- Added a first-visit Telegram community gate for https://t.me/FTCGamerCommunity.
- Visitors can open the channel and then continue; a one-year cookie remembers the choice.
- The gate prompts users to visit the channel but does not verify membership.
- Internal JXE-prefixed Python module/function names remain unchanged to preserve imports and runtime compatibility.

Firebase Authentication and user-panel fixes
- Added Firebase Email/Password and Google sign-in on the user login/register page.
- Registration collects username, email, password, and confirmation. If the email already exists, the same credentials sign in to that Firebase account rather than creating another account.
- Login accepts username or email plus password; legacy username/password accounts remain supported during migration.
- Added Firebase password-reset email flow.
- Backend verifies Firebase ID tokens with Firebase Admin before creating the application session and storing account metadata in Realtime Database.
- Removed automatic browser guest-account/session creation; old guest sessions are rejected and unauthenticated users are sent to /login.
- Coupon redemption now releases its claim if credit application fails, so transient errors do not permanently consume a coupon.
- Added mobile one-finger vertical scrolling overrides to the dashboard.
- Existing user history endpoint and dashboard history view retained.

Required Firebase Console setup
- Authentication > Sign-in method: enable Email/Password and Google.
- Authentication > Settings > Authorized domains: include the deployed Railway domain.
- Google sign-in requires the project's OAuth consent/support email settings to be configured.
- Railway must retain FIREBASE_DATABASE_URL and FIREBASE_SERVICE_ACCOUNT_JSON. The service account must belong to this Firebase project and be permitted to verify Firebase Authentication ID tokens.
- Firebase Web API key is public client configuration; do not expose service-account credentials.
