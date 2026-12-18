// MeetMind Live Copilot - Audio Capture Module
// Handles tab audio capture using Chrome TabCapture API

export class AudioCapture {
  constructor() {
    this.mediaRecorder = null;
    this.audioStream = null;
    this.isRecording = false;
    this.onDataCallback = null;
  }

  async startTabCapture() {
    if (this.isRecording) return false;

    try {
      this.audioStream = await chrome.tabCapture.capture({
        audio: true,
        video: false
      });

      if (!this.audioStream) {
        throw new Error('Tab capture failed. Please click the extension icon and try again.');
      }

      this.mediaRecorder = new MediaRecorder(this.audioStream, {
        mimeType: 'audio/webm;codecs=opus'
      });

      this.mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0 && this.onDataCallback) {
          this.onDataCallback(event.data);
        }
      };

      this.mediaRecorder.start(100); // 100ms chunks
      this.isRecording = true;
      return true;
    } catch (error) {
      console.error('Audio capture failed:', error);
      throw error;
    }
  }

  stopTabCapture() {
    if (!this.isRecording) return;

    if (this.mediaRecorder && this.mediaRecorder.state !== 'inactive') {
      this.mediaRecorder.stop();
    }

    if (this.audioStream) {
      this.audioStream.getTracks().forEach(track => track.stop());
      this.audioStream = null;
    }

    this.mediaRecorder = null;
    this.isRecording = false;
  }

  setDataCallback(callback) {
    this.onDataCallback = callback;
  }

  getIsRecording() {
    return this.isRecording;
  }
}