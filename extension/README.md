# MeetMind Live Copilot - Chrome Extension

Real-time meeting transcription and AI assistance Chrome extension for MeetMind.

## Features

- **Live Audio Capture**: Captures tab audio using Chrome TabCapture API
- **Real-time Transcription**: Streams audio to backend for live transcription
- **AI Assistance**: Displays AI-powered insights in side panel
- **Multi-platform Support**: Works with Google Meet, Zoom, Microsoft Teams
- **Supabase Auth**: Secure user authentication

## Installation

1. Open Chrome and navigate to `chrome://extensions/`
2. Enable "Developer mode" (top right toggle)
3. Click "Load unpacked" and select this `extension` folder
4. The extension icon will appear in your toolbar

## Usage

1. Click the extension icon to open the popup
2. Sign in with your MeetMind account (Supabase)
3. Enter a meeting URL (Google Meet, Zoom, or Teams)
4. Click "Start Recording" to begin live capture
5. Open the side panel to see live transcript and AI insights

## Architecture

```
extension/
├── manifest.json           # Extension manifest (MV3)
├── src/
│   ├── background/
│   │   ├── background.js   # Service worker (auth, session mgmt, WS coordination)
│   │   ├── auth.js         # Supabase authentication
│   │   └── content.js      # Content script for meeting tabs
│   ├── popup/
│   │   ├── popup.html      # Popup UI
│   │   └── popup.js        # Popup logic
│   ├── sidepanel/
│   │   ├── sidepanel.html  # Side panel UI
│   │   └── sidepanel.js    # Side panel logic
│   ├── capture/
│   │   └── content.js      # TabCapture content script
│   ├── audio/
│   │   └── audio-capture.js # Audio capture module
│   ├── websocket/
│   │   └── websocket-client.js # WebSocket client
│   └── auth/
│       └── auth-config.js  # Supabase config
└── src/icons/              # Extension icons (16, 32, 48, 128px)
```

## Backend Requirements

The extension requires the MeetMind backend running on `http://localhost:8000` with:
- `/api/v1/live-capture/start` - Start capture session
- `/api/v1/live-capture/{session_id}/stop` - Stop capture session
- `/ws/live-capture/{session_id}` - WebSocket for live transcript

## Development

### Build

No build step required - this is a vanilla JS extension.

### Testing

1. Start backend: `cd backend && uvicorn app.main:app --reload --port 8000`
2. Load extension in Chrome
3. Navigate to a meeting URL
4. Click extension icon and start capture

## Permissions

- `tabs` - Access meeting tabs
- `audioCapture` - Capture tab audio
- `storage` - Store auth tokens
- `activeTab` - Interact with active meeting tab
- Host permissions for meeting platforms and localhost

## License

MIT