export interface AnalyticsPoint {
  time: string;
  mq2Raw: number;
  mq2Avg: number;
  baseline: number;
  threshold: number;
  fireConf: number;
  smokeConf: number;
  temperature: number;
}

export interface ModuleHealthItem {
  name: string;
  detail: string;
  status: "ONLINE" | "ACTIVE" | "READY";
}

export interface PresentationEvent {
  id: number;
  timestamp: string;
  eventType: string;
  severity: "CRITICAL" | "WARNING" | "INFO";
  mq2Raw: number;
  fireConf: number;
  smokeConf: number;
  details: string;
  actionStatus: string;
}

export const ANALYTICS_SERIES: AnalyticsPoint[] = [
  { time: "10:41:00", mq2Raw: 412, mq2Avg: 410, baseline: 408, threshold: 658, fireConf: 4, smokeConf: 6, temperature: 28.4 },
  { time: "10:41:05", mq2Raw: 418, mq2Avg: 413, baseline: 408, threshold: 658, fireConf: 5, smokeConf: 7, temperature: 28.5 },
  { time: "10:41:10", mq2Raw: 415, mq2Avg: 414, baseline: 408, threshold: 658, fireConf: 4, smokeConf: 8, temperature: 28.6 },
  { time: "10:41:15", mq2Raw: 424, mq2Avg: 417, baseline: 408, threshold: 658, fireConf: 7, smokeConf: 11, temperature: 28.8 },
  { time: "10:41:20", mq2Raw: 438, mq2Avg: 422, baseline: 408, threshold: 658, fireConf: 12, smokeConf: 18, temperature: 29.1 },
  { time: "10:41:25", mq2Raw: 468, mq2Avg: 434, baseline: 408, threshold: 658, fireConf: 21, smokeConf: 31, temperature: 29.8 },
  { time: "10:41:30", mq2Raw: 518, mq2Avg: 455, baseline: 408, threshold: 658, fireConf: 36, smokeConf: 46, temperature: 31.2 },
  { time: "10:41:35", mq2Raw: 584, mq2Avg: 488, baseline: 408, threshold: 658, fireConf: 54, smokeConf: 58, temperature: 33.4 },
  { time: "10:41:40", mq2Raw: 652, mq2Avg: 534, baseline: 408, threshold: 658, fireConf: 69, smokeConf: 65, temperature: 35.9 },
  { time: "10:41:45", mq2Raw: 704, mq2Avg: 586, baseline: 408, threshold: 658, fireConf: 78, smokeConf: 70, temperature: 38.4 },
  { time: "10:41:50", mq2Raw: 728, mq2Avg: 638, baseline: 408, threshold: 658, fireConf: 83, smokeConf: 73, temperature: 40.2 },
  { time: "10:41:55", mq2Raw: 742, mq2Avg: 682, baseline: 408, threshold: 658, fireConf: 86, smokeConf: 74, temperature: 41.8 },
];

export const MODULE_HEALTH_ITEMS: ModuleHealthItem[] = [
  { name: "Camera Module", detail: "ESP32-CAM · GC2145 (160×120)", status: "ONLINE" },
  { name: "Gas Sensor Module", detail: "MQ-2 Analog · GPIO14 (ADC2_CH6)", status: "ONLINE" },
  { name: "Serial / UART Link", detail: "COM9 @ 921600 bps (8N1)", status: "ACTIVE" },
  { name: "Backend Service", detail: "FastAPI + Uvicorn Worker", status: "ACTIVE" },
  { name: "Vision Model Service", detail: "YOLOv8 Fire & Smoke (fire_smoke.pt)", status: "READY" },
  { name: "Event Logging", detail: "SQLite + Snapshot Archive", status: "ACTIVE" },
];

export const PRESENTATION_EVENTS: PresentationEvent[] = [
  {
    id: 104,
    timestamp: "10:41:48",
    eventType: "ALARM_TRIGGERED",
    severity: "CRITICAL",
    mq2Raw: 742,
    fireConf: 86.4,
    smokeConf: 74.2,
    details: "Persistent flame (86.4%) + MQ-2 gas threshold exceeded (742 > 658 ADC)",
    actionStatus: "Alert Active · Snapshot Saved",
  },
  {
    id: 103,
    timestamp: "10:41:38",
    eventType: "STATE_TRANSITION",
    severity: "WARNING",
    mq2Raw: 652,
    fireConf: 69.0,
    smokeConf: 65.0,
    details: "Elevated smoke & thermal rise detected; fusion persistence check started",
    actionStatus: "Escalated to Monitoring",
  },
  {
    id: 102,
    timestamp: "10:36:12",
    eventType: "BASELINE_CALIBRATION",
    severity: "INFO",
    mq2Raw: 408,
    fireConf: 0.0,
    smokeConf: 0.0,
    details: "Clean-air MQ-2 reference baseline locked at 408.0 ADC (10-frame mean)",
    actionStatus: "Calibration Verified",
  },
  {
    id: 101,
    timestamp: "10:23:06",
    eventType: "SYSTEM_ONLINE",
    severity: "INFO",
    mq2Raw: 410,
    fireConf: 0.0,
    smokeConf: 0.0,
    details: "ESP32-CAM UART stream initialized on COM9 at 921600 baud",
    actionStatus: "Nominal",
  },
];

export const SYSTEM_DETAILS = [
  { label: "COM Port", value: "COM9" },
  { label: "Baud Rate", value: "921600 bps" },
  { label: "Camera Resolution", value: "160 × 120 (GC2145)" },
  { label: "Model Weights", value: "fire_smoke.pt (YOLOv8)" },
  { label: "Last Calibration", value: "10:36:12 (408 ADC)" },
  { label: "Deployment Mode", value: "Local Edge Fusion" },
];
