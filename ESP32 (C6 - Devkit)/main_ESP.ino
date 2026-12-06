#include <Arduino.h>
#include <WiFi.h>
#include <WiFiUdp.h>

// --- CONFIGURAÇÕES DO ACCESS POINT ---
const char* ap_ssid = "ESP32_Piezo_Net";
const char* ap_password = "password123";

// IP fixo atribuído ao Raspberry Pi (Unicast direto)
const char* raspberryIP = "192.168.4.2";
const int udpPort = 5005;

WiFiUDP udp;

// --- OS 6 PINOS ADC1 DISPONÍVEIS NO ESP32 D1 MINI ---
const int NUM_PIEZOS = 7;
const int piezoPins[NUM_PIEZOS] = {A0, A1, A2, A3, A4, A5, A6};
const int threshold = 150; 

unsigned long lastSendTime = 0;
const unsigned long sendInterval = 40;

void setup() {
  Serial.begin(115200);
  
  for (int i = 0; i < NUM_PIEZOS; i++) {
    pinMode(piezoPins[i], INPUT);
    analogSetPinAttenuation(piezoPins[i], ADC_11db);
  }

  WiFi.mode(WIFI_AP);
  WiFi.setSleep(false); // Evita latência e falhas na entrega de pacotes UDP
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

  unsigned long currentMillis = millis();
  if (triggered && (currentMillis - lastSendTime >= sendInterval)) {
    lastSendTime = currentMillis;

    String jsonPayload = "{";
    for (int i = 0; i < NUM_PIEZOS; i++) {
      jsonPayload += "\"p" + String(i) + "\":" + String(readings[i]);
      if (i < NUM_PIEZOS - 1) jsonPayload += ",";
    }
    jsonPayload += "}";
Serial.println(jsonPayload);

    // Envio direto para o IP fixo do Raspberry Pi
    udp.beginPacket(raspberryIP, udpPort);
    udp.print(jsonPayload);
    udp.endPacket();
  }
}
