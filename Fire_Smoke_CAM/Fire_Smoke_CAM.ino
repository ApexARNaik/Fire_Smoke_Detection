
#include <Arduino.h>
#include "esp_camera.h"

// ============================================
// Configuration
// ============================================

#define SERIAL_BAUD 921600
#define MQ2_PIN 14
#define ADC_SAMPLES 8

uint32_t frameId = 0;
bool cameraReady = false;


// ============================================
// Initialize AI-Thinker ESP32-CAM
// ============================================

bool initializeCamera() {

  camera_config_t config = {};

  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;

  // AI-Thinker OV2640 camera pin mapping
  config.pin_d0 = 5;
  config.pin_d1 = 18;
  config.pin_d2 = 19;
  config.pin_d3 = 21;
  config.pin_d4 = 36;
  config.pin_d5 = 39;
  config.pin_d6 = 34;
  config.pin_d7 = 35;

  config.pin_xclk = 0;
  config.pin_pclk = 22;
  config.pin_vsync = 25;
  config.pin_href = 23;

  config.pin_sccb_sda = 26;
  config.pin_sccb_scl = 27;

  config.pin_pwdn = 32;
  config.pin_reset = -1;

  config.xclk_freq_hz = 20000000;

  config.pixel_format = PIXFORMAT_JPEG;
  config.frame_size = FRAMESIZE_QVGA;
  config.jpeg_quality = 15;

  config.fb_count = 1;
  config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;

  if (psramFound()) {
    config.fb_location = CAMERA_FB_IN_PSRAM;
  } else {
    config.fb_location = CAMERA_FB_IN_DRAM;
  }

  esp_err_t err = esp_camera_init(&config);

  if (err != ESP_OK) {
    Serial.printf(
      "ERR,CAMERA_INIT,0x%X\n",
      (unsigned int)err
    );

    return false;
  }

  return true;
}


// ============================================
// Read MQ-2 sensor
// ============================================

uint16_t readMQ2() {

  uint32_t total = 0;

  for (int i = 0; i < ADC_SAMPLES; i++) {
    total += analogRead(MQ2_PIN);
    delayMicroseconds(250);
  }

  return total / ADC_SAMPLES;
}


// ============================================
// Capture and transmit frame
// ============================================

void captureAndSend() {

  if (!cameraReady) {
    Serial.print("ERR,CAMERA_NOT_READY\n");
    return;
  }

  camera_fb_t* fb = esp_camera_fb_get();

  if (fb == nullptr) {
    Serial.print("ERR,CAMERA_CAPTURE\n");
    return;
  }

  uint16_t mq2Raw = readMQ2();
  uint32_t uptime = millis();

  frameId++;

  // Header format:
  // FRAME,id,jpeg_size,mq2_raw,uptime_ms\n

  Serial.printf(
    "FRAME,%lu,%u,%u,%lu\n",
    (unsigned long)frameId,
    (unsigned int)fb->len,
    (unsigned int)mq2Raw,
    (unsigned long)uptime
  );

  // Transmit raw JPEG bytes.
  Serial.write(fb->buf, fb->len);

  // Complete UART transmission before releasing buffer.
  Serial.flush();

  esp_camera_fb_return(fb);
}


// ============================================
// Setup
// ============================================

void setup() {

  Serial.begin(SERIAL_BAUD);
  Serial.setDebugOutput(false);

  delay(500);

  // Wi-Fi is never initialized.
  // This keeps ADC2 available.

  pinMode(MQ2_PIN, INPUT);

  analogReadResolution(12);
  analogSetPinAttenuation(MQ2_PIN, ADC_11db);

  cameraReady = initializeCamera();

  if (cameraReady) {
    Serial.print("READY\n");
  }
}


// ============================================
// Main loop
// ============================================

void loop() {

  if (Serial.available() > 0) {

    char command = Serial.read();

    if (command == 'C') {
      captureAndSend();
    }
  }

  delay(1);
}
