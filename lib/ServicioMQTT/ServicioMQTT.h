#ifndef SERVICIO_MQTT_H
#define SERVICIO_MQTT_H

#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <Adafruit_SH110X.h>
#include <DHT.h>

// --- Configuración de Red y MQTT ---
extern const char *SSID;
extern const char *PASS;
extern const char *MQTT_BROKER;
extern const int MQTT_PORT;

// --- Temas (Topics) de MQTT ---
// Tema para recibir comandos desde el exterior
extern const char *MQTT_TOPIC_COMANDOS;
// Tema para publicar todas las respuestas hacia el exterior
extern const char *MQTT_TOPIC_RESPONSES;

// --- Funciones del Servicio ---

void iniciarServicioMQTT(
  int pinLedAzul,
  int pinLedVerde,
  int pinDHT,
  int pinSDA,
  int pinSCL,
  int pinPote
);

void actualizarServicioMQTT();

#endif