#include <Arduino.h>
#include <WiFi.h>
#include <WiFiUdp.h>

// --- CONFIGURAÇÕES DO ACCESS POINT ---
const char* ap_ssid = "ESP32_Piezo_Net";
const char* ap_password = "password123";

IPAddress local_IP(192, 168, 4, 1);
IPAddress gateway(192, 168, 4, 1);
IPAddress subnet(255, 255, 255, 0);
IPAddress broadcastIP(192, 168, 4, 255); // Broadcast da sub-rede do AP

const int udpPort = 5005;

WiFiUDP udp;

// --- ESP32-C6: 7 CANAIS ADC1 (0..6) + 1 PINO DIGITAL PULLUP (7) ---
const int NUM_PIEZOS = 7;
const int piezoPins[NUM_PIEZOS] = {A0, A1, A2, A3, A4, A5, A6};
const int digitalPin = 7;
const int threshold = 150;

unsigned long lastSendTime = 0;
const unsigned long sendInterval = 40;

void setup() {
  Serial.begin(115200);

  for (int i = 0; i < NUM_PIEZOS; i++) {
    pinMode(piezoPins[i], INPUT);
    analogSetPinAttenuation(piezoPins[i], ADC_11db);
  }

  pinMode(digitalPin, INPUT_PULLUP);

  WiFi.mode(WIFI_AP);
  WiFi.setSleep(false); // Evita latência e falhas na entrega de pacotes UDP
  WiFi.softAPConfig(local_IP, gateway, subnet);
  WiFi.softAP(ap_ssid, ap_password);
}

void loop() {
  int readings[NUM_PIEZOS];
  bool triggered = false;

  for (int i = 0; i < NUM_PIEZOS; i++) {
    readings[i] = analogRead(piezoPins[i]);
    if (readings[i] > threshold) {
      triggered = true;
    }
  }

  bool hhp = digitalRead(digitalPin); // true (1) = solto, false (0) = ligado a GND
  if (!hhp) {
    triggered = true;
  }

  unsigned long currentMillis = millis();
  if (triggered && (currentMillis - lastSendTime >= sendInterval)) {
    lastSendTime = currentMillis;

    String jsonPayload = "{";
    for (int i = 0; i < NUM_PIEZOS; i++) {
      jsonPayload += "\"p" + String(i) + "\":" + String(readings[i]) + ",";
    }
    jsonPayload += "\"p7\":" + String(4095 * (1 - (int)hhp)) + "}";

    Serial.println(jsonPayload);

    udp.beginPacket(broadcastIP, udpPort);
    udp.print(jsonPayload);
    udp.endPacket();
  }
}