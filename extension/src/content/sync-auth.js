// Content script to sync auth token from website to extension
const token = localStorage.getItem('token');
if (token) {
  chrome.runtime.sendMessage({ type: 'AUTH_SYNC', token });
}

// Also listen for storage changes in case of login/logout
window.addEventListener('storage', (e) => {
  if (e.key === 'token') {
    if (e.newValue) {
      chrome.runtime.sendMessage({ type: 'AUTH_SYNC', token: e.newValue });
    } else {
      chrome.runtime.sendMessage({ type: 'AUTH_LOGOUT' });
    }
  }
});