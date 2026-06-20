# Auth-Gated App Testing Playbook (Emergent Google Auth)

## Step 1: Create Test User & Session via MongoDB

```bash
mongosh --eval "
use('test_database');
var userId = 'test-user-' + Date.now();
var sessionToken = 'test_session_' + Date.now();
db.users.insertOne({
  user_id: userId,
  email: 'test.user.' + Date.now() + '@example.com',
  name: 'Test User',
  picture: 'https://via.placeholder.com/150',
  role: 'admin',
  created_at: new Date()
});
db.user_sessions.insertOne({
  user_id: userId,
  session_token: sessionToken,
  expires_at: new Date(Date.now() + 7*24*60*60*1000),
  created_at: new Date()
});
print('Session token: ' + sessionToken);
print('User ID: ' + userId);
"
```

## Step 2: Test Backend API

```bash
curl -X GET "$REACT_APP_BACKEND_URL/api/auth/me" \
  -H "Authorization: Bearer YOUR_SESSION_TOKEN"
```

## Step 3: Use Demo Login (preferred for E2E)

```bash
curl -X POST "$REACT_APP_BACKEND_URL/api/auth/demo-login" \
  -H "Content-Type: application/json" \
  -d '{"role":"admin"}' -c cookies.txt
```

Then use `cookies.txt` (which contains `session_token`) for subsequent calls, or extract `session_token` from response JSON.

## Step 4: Browser cookie auth in Playwright

```python
await page.context.add_cookies([{
    "name": "session_token",
    "value": "YOUR_SESSION_TOKEN",
    "domain": "your-app.com",
    "path": "/",
    "httpOnly": True,
    "secure": True,
    "sameSite": "None"
}])
```

## Demo Accounts (auto-seeded on backend startup)
- admin@dmp.local — Admin
- hod@dmp.local — HOD
- executive@dmp.local — Executive
- employee@dmp.local — Non-Executive

Use the "Demo Login" buttons on the login page to authenticate as any of these without Google OAuth.
