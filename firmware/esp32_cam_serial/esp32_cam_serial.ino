/*
 * AI-Thinker ESP32-CAM Fire & Smoke Detection Serial Firmware
 *
 * Protocol:
 * - UART: 921600 baud, 8N1, no flow control
 * - Wi-Fi disabled so ADC2 (GPIO14 / ADC2_CH6) remains available for MQ-2
 * - Captures 320x240 (QVGA) JPEG frames on 'C' command
 * - Responds with: FRAME,<frame_id>,<jpeg_size>,<mq2_raw>,<uptime_ms>\n
 *   followed immediately by <jpeg_size> raw JPEG bytes.
 * - Sends READY\n on boot and ERR,CAMERA_CAPTURE\n if capture fails.
 */

#include "esp_camera.h"
#include "esp_wifi.h"
#include "esp_bt.h"

// AI-Thinker ESP32-CAM pin definitions
#define PWDN_GPIO_NUM     32
#define RESET_GPIO_NUM    -1
#define XCLK_GPIO_NUM      0
#define SIOD_GPIO_NUM     26
#define SIOC_GPIO_NUM     27

#define Y9_GPIO_NUM       35
#define Y8_GPIO_NUM       34
#define Y7_GPIO_NUM       39
#define Y6_GPIO_NUM       36
#define Y5_GPIO_NUM       21
#define Y4_GPIO_NUM       19
#define Y3_GPIO_NUM       18
#define Y2_GPIO_NUM        5
#define VSYNC_GPIO_NUM    25
#define HREF_GPIO_NUM     23
#define PCLK_GPIO_NUM     22

#define MQ2_ADC_PIN       14  // GPIO14 (ADC2_CH6)

static uint32_t frame_counter = 0;

void setup() {
  // Ensure Wi-Fi and Bluetooth are disabled so ADC2 works reliably
  esp_wifi_stop();
  esp_bt_controller_disable();

  Serial.begin(921600);
  Serial.setTimeout(100);

  analogReadResolution(12); // 0 - 4095
  pinMode(MQ2_ADC_PIN, INPUT);

  camera_config_t config;
  config.ledc_channel = LEDC_CHANNEL_0;
  config.ledc_timer = LEDC_TIMER_0;
  config.pin_d0 = Y2_GPIO_NUM;
  config.pin_d1 = Y3_GPIO_NUM;
  config.pin_d2 = Y4_GPIO_NUM;
  config.pin_d3 = Y5_GPIO_NUM;
  config.pin_d4 = Y6_GPIO_NUM;
  config.pin_d5 = Y7_GPIO_NUM;
  config.pin_d6 = Y8_GPIO_NUM;
  config.pin_d7 = Y9_GPIO_NUM;
  config.pin_xclk = XCLK_GPIO_NUM;
  config.pin_pclk = PCLK_GPIO_NUM;
  config.pin_vsync = VSYNC_GPIO_NUM;
  config.pin_href = HREF_GPIO_NUM;
  config.pin_sccb_sda = SIOD_GPIO_NUM;
  config.pin_sccb_scl = SIOC_GPIO_NUM;
  config.pin_pwdn = PWDN_GPIO_NUM;
  config.pin_reset = RESET_GPIO_NUM;
  config.xclk_freq_hz = 20000000;
  config.pixel_format = PIXFORMAT_JPEG;
  config.frame_size = FRAMESIZE_QVGA; // 320x240
  config.jpeg_quality = 12;
  config.fb_count = 1;

  esp_err_t err = esp_camera_init(&config);
  if (err != ESP_OK) {
    Serial.print("ERR,CAMERA_INIT\n");
    return;
  }

  Serial.print("READY\n");
}

void loop() {
  if (Serial.available() > 0) {
    int cmd = Serial.read();
    if (cmd == 'C') {
      camera_fb_t *fb = esp_camera_fb_get();
      if (!fb) {
        Serial.print("ERR,CAMERA_CAPTURE\n");
        return;
      }

      int mq2_raw = analogRead(MQ2_ADC_PIN);
      unsigned long uptime_ms = millis();
      frame_counter++;

      Serial.printf("FRAME,%lu,%u,%d,%lu\n",
                    (unsigned long)frame_counter,
                    (unsigned int)fb->len,
                    mq2_raw,
                    uptime_ms);
      Serial.write(fb->buf, fb->len);
      Serial.flush();

      esp_camera_fb_return(fb);
    }
  }
}
