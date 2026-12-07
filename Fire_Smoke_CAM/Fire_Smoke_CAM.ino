
#include <Arduino.h>
#include "esp_camera.h"
#include "img_converters.h"

// ============================================
// CONFIGURATION
// ============================================

#define SERIAL_BAUD 921600
#define MQ2_PIN 14
#define ADC_SAMPLES 8
#define JPEG_QUALITY 70

uint32_t frame_counter = 0;

bool cameraReady = false;
esp_err_t cameraError = ESP_OK;


// ============================================
// INITIALIZE GC2145 CAMERA
// ============================================

bool initializeCamera() {

  camera_config_t config = {};

  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;

  // AI-Thinker ESP32-CAM pin mapping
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

  // Reduced clock for initial testing
  config.xclk_freq_hz = 10000000;

  // GC2145 does not support native JPEG
  config.pixel_format = PIXFORMAT_RGB565;

  // Start with 160x120 resolution
  config.frame_size = FRAMESIZE_QQVGA;

  config.jpeg_quality = 15;

  config.fb_count = 1;
  config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;

  // Frame buffer memory
  if (psramFound()) {

    config.fb_location = CAMERA_FB_IN_PSRAM;

    Serial.println("PSRAM: FOUND");

  } else {

    config.fb_location = CAMERA_FB_IN_DRAM;

    Serial.println("PSRAM: NOT FOUND");
  }

  Serial.println("Initializing GC2145...");

  cameraError = esp_camera_init(&config);

  if (cameraError != ESP_OK) {

    Serial.printf(
      "ERR,CAMERA_INIT,0x%X\n",
      (unsigned int)cameraError
    );

    return false;
  }

  sensor_t *sensor = esp_camera_sensor_get();

  if (sensor != nullptr) {

    Serial.printf(
      "SENSOR_PID: 0x%X\n",
      (unsigned int)sensor->id.PID
    );
  }

  Serial.println("CAMERA_CLOCK: 10MHz");
  Serial.println("RESOLUTION: 160x120");
  Serial.println("PIXEL_FORMAT: RGB565");
  Serial.println("JPEG_MODE: SOFTWARE");

  return true;
}


// ============================================
// MQ-2 ANALOG READING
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
// CAPTURE AND TRANSMIT FRAME
// ============================================

void captureAndSend() {

  if (!cameraReady) {

    Serial.printf(
      "ERR,CAMERA_INIT,0x%X\n",
      (unsigned int)cameraError
    );

    return;
  }

  // Capture raw RGB565 image
  camera_fb_t *fb = esp_camera_fb_get();

  if (fb == nullptr) {

    Serial.println("ERR,CAMERA_CAPTURE");

    return;
  }

  uint8_t *jpegBuffer = nullptr;
  size_t jpegLength = 0;

  // Convert RGB565 to JPEG
  bool converted = frame2jpg(
    fb,
    JPEG_QUALITY,
    &jpegBuffer,
    &jpegLength
  );

  // Raw camera buffer no longer required
  esp_camera_fb_return(fb);

  if (!converted ||
      jpegBuffer == nullptr ||
      jpegLength < 4) {

    if (jpegBuffer != nullptr) {
      free(jpegBuffer);
    }

    Serial.println("ERR,JPEG_CONVERSION");

    return;
  }

  // Validate JPEG start and end markers
  bool validJPEG =
    jpegBuffer[0] == 0xFF &&
    jpegBuffer[1] == 0xD8 &&
    jpegBuffer[jpegLength - 2] == 0xFF &&
    jpegBuffer[jpegLength - 1] == 0xD9;

  if (!validJPEG) {

    free(jpegBuffer);

    Serial.println("ERR,INVALID_JPEG");

    return;
  }

  // Read MQ-2 sensor
  uint16_t mq2Raw = readMQ2();

  uint32_t uptime = millis();

  frame_counter++;

  // Existing backend protocol:
  // FRAME,id,jpeg_size,mq2_raw,uptime_ms

  Serial.printf(
    "FRAME,%lu,%u,%u,%lu\n",
    (unsigned long)frame_counter,
    (unsigned int)jpegLength,
    (unsigned int)mq2Raw,
    (unsigned long)uptime
  );

  // Send JPEG binary data
  Serial.write(jpegBuffer, jpegLength);

  Serial.flush();

  // Free software JPEG buffer
  free(jpegBuffer);
}


// ============================================
// DIAGNOSTIC STATUS
// ============================================

void printDiagnostics() {

  Serial.printf(
    "CAMERA:%s,PSRAM:%s,MQ2:%u,"
    "JPEG:SOFTWARE,ERROR:0x%X\n",

    cameraReady ? "READY" : "FAILED",

    psramFound() ? "YES" : "NO",

    (unsigned int)readMQ2(),

    (unsigned int)cameraError
  );
}


// ============================================
// CAMERA CAPTURE DIAGNOSTIC
// ============================================

void testCapture() {

  if (!cameraReady) {

    Serial.println("TEST: CAMERA_NOT_READY");

    return;
  }

  unsigned long startTime = millis();

  camera_fb_t *fb = esp_camera_fb_get();

  if (fb == nullptr) {

    Serial.printf(
      "TEST: CAPTURE_FAILED, TIME:%lu ms\n",
      millis() - startTime
    );

    return;
  }

  Serial.printf(
    "TEST: CAPTURE_OK, WIDTH:%u, HEIGHT:%u, "
    "RAW_SIZE:%u, TIME:%lu ms\n",

    (unsigned int)fb->width,
    (unsigned int)fb->height,
    (unsigned int)fb->len,
    millis() - startTime
  );

  uint8_t *jpegBuffer = nullptr;
  size_t jpegLength = 0;

  bool converted = frame2jpg(
    fb,
    JPEG_QUALITY,
    &jpegBuffer,
    &jpegLength
  );

  esp_camera_fb_return(fb);

  if (converted &&
      jpegBuffer != nullptr &&
      jpegLength > 0) {

    Serial.printf(
      "TEST: JPEG_OK, SIZE:%u bytes\n",
      (unsigned int)jpegLength
    );

  } else {

    Serial.println("TEST: JPEG_FAILED");
  }

  if (jpegBuffer != nullptr) {
    free(jpegBuffer);
  }

  Serial.printf(
    "TEST: MQ2_RAW:%u\n",
    (unsigned int)readMQ2()
  );
}


// ============================================
// SETUP
// ============================================

void setup() {

  Serial.begin(SERIAL_BAUD);

  Serial.setDebugOutput(false);

  delay(1000);

  Serial.println();
  Serial.println("============================");
  Serial.println("FIRE AND SMOKE DETECTION");
  Serial.println("GC2145 + MQ2 + USB SERIAL");
  Serial.println("============================");

  // Wi-Fi is never initialized.
  // ADC2 remains available.

  pinMode(MQ2_PIN, INPUT);

  analogReadResolution(12);

  analogSetPinAttenuation(
    MQ2_PIN,
    ADC_11db
  );

  cameraReady = initializeCamera();

  if (cameraReady) {

    delay(1000);

    Serial.println("READY");
  }

  else {

    Serial.println("CAMERA INITIALIZATION FAILED");
  }
}


// ============================================
// MAIN LOOP
// ============================================

void loop() {

  if (Serial.available() == 0) {

    delay(1);

    return;
  }

  char command = Serial.read();

  switch (command) {

    // Capture and send JPEG to laptop
    case 'C':

      captureAndSend();

      break;

    // Print hardware status
    case 'T':

      printDiagnostics();

      break;

    // Test capture without sending binary data
    case 'D':

      testCapture();

      break;

    default:

      break;
  }
}
