#include <Arduino.h>
// Se cambia la cabecera por la del servicio MQTT
#include "ServicioMQTT.h"

const int PIN_LED_AZUL = GPIO_NUM_2;
const int PIN_LED_VERDE = GPIO_NUM_23;
const int PIN_DHT = GPIO_NUM_33;
const int PIN_POTE = GPIO_NUM_32; // Pin para el Potenciómetro (ADC1_CH6)

const int OLED_SDA = GPIO_NUM_21;
const int OLED_SCL = GPIO_NUM_22;

void setup()
{
  Serial.begin(9600); // esto define

  // Se llama a la nueva función de inicialización del servicio MQTT
  // Notar que ahora también pasamos el pin del potenciómetro

  iniciarServicioMQTT(
      PIN_LED_AZUL,
      PIN_LED_VERDE,
      PIN_DHT,
      OLED_SDA,
      OLED_SCL,
      PIN_POTE);

  Serial.println("Sistema iniciado. Esperando comandos vía MQTT...");
}

void loop()
{
  // Se llama a la nueva función de actualización del servicio MQTT
  actualizarServicioMQTT();
}
