# Platform Setup Guide

This guide walks you through connecting each social media platform to Dracarys. You can connect platforms during onboarding (`/start`) or add them later.

## Overview

| Platform | Auth Method | API Tier | Key Limitations |
|---|---|---|---|
| X (Twitter) | OAuth 2.0 + PKCE | Free tier | 1,500 tweets/month, 280 chars |
| LinkedIn | OAuth 2.0 (3-legged) | Free | 3,000 chars, no video via API |
| Instagram | Facebook/Meta OAuth | Business required | Requires Facebook Page, public image URLs |
| TikTok | OAuth 2.0 (Login Kit) | Developer app required | Media required (no text-only), app approval delay |

## X (Twitter)

### Prerequisites

- An X (Twitter) account
- A developer account at [developer.x.com](https://developer.x.com)

### Setup Steps

1. Go to the [X Developer Portal](https://developer.x.com/en/portal/dashboard)
2. Create a new project and app
3. In your app settings, set:
   - **App permissions**: Read and Write
   - **Type of App**: Web App
   - **Callback URL**: `http://localhost:8080/auth/x/callback` (or your public URL)
4. Copy your **Client ID** and **Client Secret**
5. Set them in `.env`:

```bash
X_CLIENT_ID=your_client_id
X_CLIENT_SECRET=your_client_secret
```

### Limitations

- Free tier: 1,500 tweets per month
- 280 character limit
- Up to 4 images per tweet
- Video upload supported but limited on free tier

---

## LinkedIn

### Prerequisites

- A LinkedIn account
- A LinkedIn developer app at [developer.linkedin.com](https://developer.linkedin.com)

### Setup Steps

1. Go to the [LinkedIn Developer Portal](https://developer.linkedin.com/apps)
2. Create a new app (you'll need a LinkedIn Page to associate it with)
3. Under **Auth** tab:
   - Add redirect URL: `http://localhost:8080/auth/linkedin/callback`
4. Under **Products** tab:
   - Request access to **Share on LinkedIn** and **Sign In with LinkedIn using OpenID Connect**
5. Copy your **Client ID** and **Client Secret**
6. Set them in `.env`:

```bash
LINKEDIN_CLIENT_ID=your_client_id
LINKEDIN_CLIENT_SECRET=your_client_secret
```

### Limitations

- 3,000 character limit for posts
- Image posts supported (uploaded to LinkedIn's servers)
- Video posts require manual upload (API video support is limited)

---

## Instagram

### Prerequisites

- An Instagram Business or Creator account
- A Facebook Page linked to your Instagram account
- A Meta/Facebook developer app

### Setup Steps

This is the most complex platform to connect. Follow carefully.

1. **Convert to Business Account**: In Instagram settings, switch to a Professional (Business or Creator) account

2. **Link to Facebook Page**: In Instagram settings > Account > Linked Accounts, connect to your Facebook Page

3. **Create a Meta App**:
   - Go to [developers.facebook.com](https://developers.facebook.com)
   - Create a new app (type: Business)
   - Add the **Instagram Graph API** product

4. **Configure OAuth**:
   - In your app's Facebook Login settings, add redirect URL: `http://localhost:8080/auth/instagram/callback`
   - Under Permissions, request: `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`

5. Copy your **App ID** and **App Secret**
6. Set them in `.env`:

```bash
FACEBOOK_APP_ID=your_app_id
FACEBOOK_APP_SECRET=your_app_secret
```

### Limitations

- Image posts require a **publicly accessible URL** (not local file paths) — Instagram's API fetches images from URLs
- 2,200 character caption limit
- Up to 10 images in a carousel
- Reels: up to 90 seconds
- The app must pass Meta's App Review for production use (development mode works with admin accounts only)

### Troubleshooting

- **"No Instagram Business Account found"**: Make sure your Instagram account is set to Business/Creator AND linked to a Facebook Page
- **Image upload fails**: Instagram requires images to be served from a public URL with HTTPS. Local file paths won't work.

---

## TikTok

### Prerequisites

- A TikTok account
- A TikTok developer app (requires approval)

### Setup Steps

1. Go to the [TikTok Developer Portal](https://developers.tiktok.com)
2. Create a new app
3. Under **Login Kit**, add redirect URL: `http://localhost:8080/auth/tiktok/callback`
4. Under **Content Posting API**, request access
5. **Wait for approval** — this can take several days
6. Once approved, copy your **Client Key** and **Client Secret**
7. Set them in `.env`:

```bash
TIKTOK_CLIENT_KEY=your_client_key
TIKTOK_CLIENT_SECRET=your_client_secret
```

### Limitations

- TikTok requires media content — text-only posts are not supported
- 300 character description limit
- Photo mode and video mode supported
- Developer app approval can take days — this is normal
- The API has rate limits that vary by app approval level

### Tips

- TikTok is the last platform in the onboarding flow for a reason — it's the hardest to set up. Feel free to skip it initially and connect later.

---

## OAuth Callback Server

Dracarys runs a lightweight FastAPI server on port 8080 that handles OAuth callbacks from all platforms. This server also provides a health check endpoint at `/health`.

### Local Development

By default, callback URLs point to `http://localhost:8080/auth/{platform}/callback`. This works when running locally.

### Production / Cloud Deployment

When deploying to Railway, Render, or a VPS, update the callback base URL:

1. In `config.yaml`:

```yaml
oauth:
  callback_base_url: "https://your-domain.com"
```

2. Or set the environment variable (if supported by your deployment):

```
OAUTH_CALLBACK_BASE_URL=https://your-domain.com
```

3. Update all platform developer portals with the new callback URLs.

---

## Testing Connections

After connecting a platform, verify with:

```
/status
```

This shows the connection status of all four platforms.
