// MeetMind Live Copilot - Content Script
// Injected into meeting tabs. Captures tab audio via TabCapture.
// NOTE: Full audio capture requires a user gesture; placeholder for now.

console.log('MeetMind content script loaded');

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === 'GET_TAB_INFO') {
    sendResponse({ url: sender.tab?.url });
    return true;
  }
  return false;
});
