// Content script to sync auth token from the MeetMind web app to the extension.
function syncCurrentToken() {
  try {
    const token = localStorage.getItem('token');
    if (token) {
      chrome.runtime.sendMessage({ type: 'AUTH_SYNC', token }).catch(() => {});
    }
  } catch (e) {
    // Ignore storage access errors
  }
}

syncCurrentToken();

// Same-tab auth updates emitted by AuthProvider
window.addEventListener('message', (event) => {
  if (event.source !== window || !event.data) return;
  if (event.data.type === 'MEETMIND_AUTH_SYNC' && event.data.token) {
    chrome.runtime.sendMessage({ type: 'AUTH_SYNC', token: event.data.token }).catch(() => {});
  } else if (event.data.type === 'MEETMIND_AUTH_LOGOUT') {
    chrome.runtime.sendMessage({ type: 'AUTH_LOGOUT' }).catch(() => {});
  }
});

// Cross-tab localStorage updates
window.addEventListener('storage', (e) => {
  if (e.key === 'token') {
    if (e.newValue) {
      chrome.runtime.sendMessage({ type: 'AUTH_SYNC', token: e.newValue }).catch(() => {});
    } else {
      chrome.runtime.sendMessage({ type: 'AUTH_LOGOUT' }).catch(() => {});
    }
  }
});

// Respond to on-demand queries from the extension background worker
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === 'GET_SITE_TOKEN') {
    sendResponse({ token: localStorage.getItem('token') || null });
  }
});
