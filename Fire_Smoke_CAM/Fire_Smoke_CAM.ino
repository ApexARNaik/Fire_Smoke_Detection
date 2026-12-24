
#include <Arduino.h>
#include "esp_camera.h"
#include "img_converters.h"
#include <DHT.h>

// ============================================
// CONFIGURATION
// ============================================

#define SERIAL_BAUD 921600
#define GAS_SENSOR_PIN 14   // MQ-135 analog input (ADC2_CH6 via voltage protection)
#define ADC_SAMPLES 8
#define JPEG_QUALITY 70

// DHT11 Temperature & Humidity Sensor
#define DHT_PIN 13
#define DHT_TYPE DHT11
#define DHT_READ_INTERVAL_MS 2000

// Status LED GPIOs (active HIGH through individual series resistors to GND)
#define LED_RED_PIN 12
#define LED_YELLOW_PIN 15
#define LED_GREEN_PIN 2

#define LED_BLINK_INTERVAL_MS 400
#define LED_WATCHDOG_TIMEOUT_MS 5000

enum LedState {
  LED_STATE_NORMAL = 0,
  LED_STATE_SUSPECT = 1,
  LED_STATE_ALARM = 2,
  LED_STATE_FAULT = 3
};

DHT dht(DHT_PIN, DHT_TYPE);

uint32_t frame_counter = 0;

bool cameraReady = false;
esp_err_t cameraError = ESP_OK;

// Cached DHT11 state (updated non-blockingly every 2s)
float cachedTempC = 0.0f;
float cachedHumidityPct = 0.0f;
bool dhtValid = false;
unsigned long lastDhtReadMs = 0;
unsigned long lastDhtAttemptMs = 0;

LedState currentLedState = LED_STATE_FAULT;
bool watchdogFault = true;
unsigned long lastLedCommandMs = 0;
unsigned long lastBlinkToggleMs = 0;
bool blinkPhaseOn = false;

void setLedOutputs(bool redOn, bool yellowOn, bool greenOn) {
  digitalWrite(LED_RED_PIN, redOn ? HIGH : LOW);
  digitalWrite(LED_YELLOW_PIN, yellowOn ? HIGH : LOW);
  digitalWrite(LED_GREEN_PIN, greenOn ? HIGH : LOW);
}

void applyLedStateCommand(LedState nextState) {
  currentLedState = nextState;
  watchdogFault = false;
  lastLedCommandMs = millis();
}

void updateStatusLeds() {
  unsigned long now = millis();

  if (!watchdogFault && lastLedCommandMs > 0 && (now - lastLedCommandMs) >= LED_WATCHDOG_TIMEOUT_MS) {
    watchdogFault = true;
  }

  if (now - lastBlinkToggleMs >= LED_BLINK_INTERVAL_MS) {
    lastBlinkToggleMs = now;
    blinkPhaseOn = !blinkPhaseOn;
  }

  if (watchdogFault || currentLedState == LED_STATE_FAULT) {
    // Preserve active ALARM indication on Red LED if laptop communication drops during an alarm
    bool keepAlarmRed = (currentLedState == LED_STATE_ALARM);
    setLedOutputs(keepAlarmRed, blinkPhaseOn, false);
    return;
  }

  switch (currentLedState) {
    case LED_STATE_NORMAL:
      setLedOutputs(false, false, true);
      break;
    case LED_STATE_SUSPECT:
      setLedOutputs(false, true, false);
      break;
    case LED_STATE_ALARM:
      setLedOutputs(true, false, false);
      break;
    case LED_STATE_FAULT:
    default:
      setLedOutputs(false, blinkPhaseOn, false);
      break;
  }
}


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
// MQ-135 ANALOG READING & DHT11 SAMPLING
// ============================================

uint16_t readGasSensor() {

  uint32_t total = 0;

  for (int i = 0; i < ADC_SAMPLES; i++) {

    total += analogRead(GAS_SENSOR_PIN);

    delayMicroseconds(250);
  }

  return total / ADC_SAMPLES;
}

void updateDht11IfDue() {
  unsigned long now = millis();
  if (lastDhtAttemptMs != 0 && (now - lastDhtAttemptMs) < DHT_READ_INTERVAL_MS) {
    return;
  }
  lastDhtAttemptMs = now;

  float h = dht.readHumidity();
  float t = dht.readTemperature();
  if (isnan(h) || isnan(t) || h < 0.0f || h > 100.0f || t < -40.0f || t > 125.0f) {
    dhtValid = false;
    return;
  }

  cachedTempC = t;
  cachedHumidityPct = h;
  dhtValid = true;
  lastDhtReadMs = now;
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

  // Read MQ-135 gas sensor & cached DHT11 metadata
  uint16_t gasRaw = readGasSensor();
  uint32_t uptime = millis();
  uint32_t dhtAgeMs = dhtValid ? (uptime - lastDhtReadMs) : 0;

  frame_counter++;

  // Versioned protocol v2:
  // FRAME2,<frame_id>,<jpeg_size>,<gas_raw>,<uptime_ms>,<temp_c>,<humidity_pct>,<dht_valid>,<dht_age_ms>
  Serial.printf(
    "FRAME2,%lu,%u,%u,%lu,%.2f,%.2f,%d,%lu\n",
    (unsigned long)frame_counter,
    (unsigned int)jpegLength,
    (unsigned int)gasRaw,
    (unsigned long)uptime,
    dhtValid ? cachedTempC : 0.0f,
    dhtValid ? cachedHumidityPct : 0.0f,
    dhtValid ? 1 : 0,
    (unsigned long)dhtAgeMs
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
    "CAMERA:%s,PSRAM:%s,MQ135:%u,DHT11:%s,TEMP:%.1f,HUM:%.1f,"
    "JPEG:SOFTWARE,ERROR:0x%X\n",

    cameraReady ? "READY" : "FAILED",

    psramFound() ? "YES" : "NO",

    (unsigned int)readGasSensor(),

    dhtValid ? "OK" : "INVALID",

    cachedTempC,

    cachedHumidityPct,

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
    "TEST: MQ135_RAW:%u, DHT11:%s\n",
    (unsigned int)readGasSensor(),
    dhtValid ? "OK" : "INVALID"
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
  Serial.println("GC2145 + MQ135 + DHT11 + USB SERIAL");
  Serial.println("============================");

  // Wi-Fi is never initialized.
  // ADC2 remains available.

  pinMode(LED_RED_PIN, OUTPUT);
  pinMode(LED_YELLOW_PIN, OUTPUT);
  pinMode(LED_GREEN_PIN, OUTPUT);
  // Startup in FAULT indication until a valid laptop state command is received
  setLedOutputs(false, true, false);

  pinMode(GAS_SENSOR_PIN, INPUT);

  analogReadResolution(12);

  analogSetPinAttenuation(
    GAS_SENSOR_PIN,
    ADC_11db
  );

  dht.begin();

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

  updateStatusLeds();
  updateDht11IfDue();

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

    // Protocol synchronization ping
    case 'P':

      Serial.println("PONG");

      break;

    // LED state commands (silent: no unsolicited serial output)
    case 'G':

      applyLedStateCommand(LED_STATE_NORMAL);
      updateStatusLeds();

      break;

    case 'Y':

      applyLedStateCommand(LED_STATE_SUSPECT);
      updateStatusLeds();

      break;

    case 'R':

      applyLedStateCommand(LED_STATE_ALARM);
      updateStatusLeds();

      break;

    case 'F':

      applyLedStateCommand(LED_STATE_FAULT);
      updateStatusLeds();

      break;

    default:

      break;
  }
}
