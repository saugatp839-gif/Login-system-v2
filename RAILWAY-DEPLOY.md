# Railway deployment — Firebase Realtime Database

The application now uses Firebase Realtime Database as its persistent source of
truth. The Python backend uses Firebase Admin SDK; Firebase credentials are
never sent to browser JavaScript.

## 1. Configure Railway Variables

In Railway, open the service → Variables and add:

- `FIREBASE_DATABASE_URL` = `https://tempmail-57378-default-rtdb.firebaseio.com/`
- `FIREBASE_SERVICE_ACCOUNT_JSON` = the complete service-account JSON for the
  Firebase project, pasted as one environment-variable value.
The existing admin password is kept in the application code; no separate
`ADMIN_PASSWORD` Railway variable is required.

For `FIREBASE_SERVICE_ACCOUNT_JSON`, paste valid JSON (not a filename and not a
Markdown code block). Keep the `private_key` newline escapes (`\\n`) intact.
Do not commit the service-account JSON or private key to GitHub.

Alternatively, set `FIREBASE_SERVICE_ACCOUNT_FILE` to a securely mounted file
path containing the service-account JSON. Do not set both credential methods
unless you intentionally want the JSON variable to take precedence.

Railway supplies `PORT` automatically. The old `/data` Volume is no longer
required for normal application persistence. `DATA_DIR` is used only as an
additional legacy JSON import location; if an old Railway Volume contains your
previous JSON data, keep `DATA_DIR=/data` during the first Firebase startup so
those records can be imported.

## 2. First startup and legacy migration

At startup the app:

1. Initializes Firebase Admin SDK.
2. Checks the Firebase migration marker at
   `/system/migrations/habib_json_to_rtdb_v1`.
3. Imports old JSON records from the project root, `DATA_DIR`, and their
   `teams/` folders if the marker is not complete.
4. Preserves existing Firebase records and merges compatible legacy records.
5. Writes a completion marker only when all scanned JSON files were processed.
6. Loads settings, Glory, statistics, and recent logs from Firebase.

Old JSON files are not deleted. They are retained as backups; normal app reads
and writes use Firebase after migration. Do not delete old files until you have
verified the data in Firebase.

## 3. Firebase database layout

The application stores data under these nodes:

- `/users`
- `/accounts/{ACCOUNT_UID}`
- `/devices`
- `/token_cache`
- `/teams`
- `/coupons`
- `/notices`
- `/glory`
- `/clan_state/{COMPLETED_ACCOUNT_UID}`
- `/clan_history`
- `/cosmetic_assignments`
- `/settings`
- `/sessions`
- `/user_preferences`
- `/runtime/statistics`
- `/runtime/logs/recent`
- `/system/migrations`

The backend uses Firebase Admin SDK. The included `database.rules.json` denies
client-side reads and writes; Admin SDK server operations are authenticated
through the service account and are not governed by client security rules.

## 4. Verify deployment

After deployment, check Railway logs for:

`Firebase Realtime Database ready; legacy JSON migration: ...`

If startup fails, check that the database URL is correct, the service-account
JSON is valid, the service account belongs to the same Firebase project, and
Realtime Database is enabled for that project.

## 5. Security note

A service-account private key is a server secret. If it has been pasted into a
chat, committed to source control, or otherwise shared, revoke/rotate that key
in Google Cloud IAM and create a replacement. Store the replacement only in
Railway Variables. Never put it in `.env.example`, frontend files, or the ZIP.
