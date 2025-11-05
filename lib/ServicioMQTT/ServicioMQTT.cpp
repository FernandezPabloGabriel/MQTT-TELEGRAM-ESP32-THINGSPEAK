#include "ServicioMQTT.h"
#include "utn_logo_bmp.h"

// Declaración de funciones internas
void callback(char *topic, byte *payload, unsigned int length);
void reconnect();
void comandoDHT();
void comandoPote();
void displayLedStatus();
void displayDhtData();
void displayPotData();
void clearDisplay();
void displayComandoInvalido();

// --- Configuración de Red para wokwi
// const char *SSID = "Wokwi-GUEST";
// const char *PASS = "";
// --- Configuración de Red para placa
const char *SSID = "Angel";
const char *PASS = "leav9004";
// test.mosquitto.org
const char *MQTT_BROKER = "test.mosquitto.org";
const int MQTT_PORT = 1883;

// --- Temas (Topics) de MQTT ---
const char *MQTT_TOPIC_COMANDOS = "utn/ta/tp2/g8/comandos";
const char *MQTT_TOPIC_RESPONSES = "utn/ta/tp2/g8/responses"; // Tópico unificado

// --- Clientes y Variables Globales ---
WiFiClient wifiClient;
PubSubClient client(wifiClient);

Adafruit_SH1106G display(128, 64, &Wire);
DHT dht(0, DHT22);
int pinLedVerde, pinPote;
int pinLedAzul = 2;

void iniciarServicioMQTT(
    int _pinLedAzul,
    int _pinLedVerde,
    int _pinDHT,
    int pinSDA,
    int pinSCL,
    int _pinPote)
{
  // Asignación de pines
  pinLedAzul = _pinLedAzul;
  pinLedVerde = _pinLedVerde;
  pinPote = _pinPote;

  // Inicialización de componentes
  pinMode(pinLedAzul, OUTPUT);
  pinMode(pinLedVerde, OUTPUT);
  Wire.begin(pinSDA, pinSCL);
  display.begin(0x3C, true);
  dht = DHT(_pinDHT, DHT22);
  dht.begin();

  // Limpiar display al inicio
  clearDisplay();

  // Conexión a WiFi
  Serial.print("Conectando a WiFi...");
  WiFi.begin(SSID, PASS);
  while (WiFi.status() != WL_CONNECTED)
  {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi conectado!");

  // Configuración del servidor MQTT
  client.setServer(MQTT_BROKER, MQTT_PORT);
  client.setCallback(callback);
}

void actualizarServicioMQTT()
{
  if (!client.connected())
  {
    reconnect();
  }
  client.loop();
}

void reconnect()
{
  int intentos = 0;
  while (!client.connected() && intentos < 3)
  {
    Serial.println("\n=== Reconectando MQTT ===");
    String clientId = "ESP32_Cliente_G8_";
    clientId += String(random(0xffff), HEX);

    Serial.printf("ID Cliente: %s\n", clientId.c_str());
    Serial.println();
    Serial.printf("Broker: %s:%d\n", MQTT_BROKER, MQTT_PORT);
    Serial.printf("Tópico comandos: %s\n", MQTT_TOPIC_COMANDOS);

    if (client.connect(clientId.c_str()))
    {
      Serial.println("✅ Conectado al broker MQTT");

      // Suscribirse al tópico de comandos
      if (client.subscribe(MQTT_TOPIC_COMANDOS))
      {
        Serial.println("✅ Suscrito al tópico de comandos");

        // Publicar mensaje de conexión
        String connMsg = "{\"device\":\"" + clientId + "\",\"status\":\"connected\"}";
        client.publish(MQTT_TOPIC_RESPONSES, connMsg.c_str());
        Serial.println("✅ Mensaje de conexión publicado");
      }
      else
      {
        Serial.println("❌ Error en suscripción");
      }
      break;
    }

    Serial.printf("❌ Falló conexión, rc=%d\n", client.state());
    Serial.println("🔄 Reintentando en 5s...");
    delay(5000);
    intentos++;
  }
  Serial.println("========================");
}

void callback(char *topic, byte *payload, unsigned int length)
{
  Serial.println("\n=== Mensaje MQTT Recibido ===");
  Serial.printf("Tópico: [%s]\n", topic);
  Serial.print("Payload: ");

  String message;
  for (int i = 0; i < length; i++)
  {
    message += (char)payload[i];
  }
  message.trim();
  String cmd = message;
  cmd.toLowerCase();

  Serial.println("RX MQTT: " + message);

  if (cmd == "led verde on")
  {
    digitalWrite(pinLedVerde, HIGH);
    client.publish(MQTT_TOPIC_RESPONSES, "{\"led_verde\":\"ON\"}");
    Serial.println("LED VERDE: ON");
  }
  else if (cmd == "led verde off")
  {
    digitalWrite(pinLedVerde, LOW);
    client.publish(MQTT_TOPIC_RESPONSES, "{\"led_verde\":\"OFF\"}");
    Serial.println("LED VERDE: OFF");
  }
  else if (cmd == "led azul on")
  {
    digitalWrite(pinLedAzul, HIGH);
    client.publish(MQTT_TOPIC_RESPONSES, "{\"led_azul\":\"ON\"}");
    Serial.println("LED AZUL: ON");
  }
  else if (cmd == "led azul off")
  {
    digitalWrite(pinLedAzul, LOW);
    client.publish(MQTT_TOPIC_RESPONSES, "{\"led_azul\":\"OFF\"}");
    Serial.println("LED AZUL: OFF");
  }
  else if (cmd == "dht22")
  {
    comandoDHT();
  }
  else if (cmd == "pote")
  {
    comandoPote();
  } // hasta aca estaba
  else if (cmd.startsWith("display"))
  {
    if (cmd == "displayled")
    {
      displayLedStatus();
    }
    else if (cmd == "displaydht22")
    {
      displayDhtData();
    }
    else if (cmd == "displaypote")
    {
      displayPotData();
    }
    else if (cmd == "displayclear")
    {
      clearDisplay();
    }
    else
    {
      displayComandoInvalido();
    }
  }
  else
  {
    Serial.println("Comando desconocido: " + cmd);
  }
}

// --- Implementación de Comandos ---

void comandoDHT()
{
  float temperatura = dht.readTemperature();
  float humedad = dht.readHumidity();

  if (isnan(temperatura) || isnan(humedad))
  {
    Serial.println("Error al leer el sensor DHT22");
    client.publish(MQTT_TOPIC_RESPONSES, "{\"error\": \"Error al leer el sensor DHT22.\"}");
    return;
  }

  String mensaje = "{\"temperature\": " + String(temperatura, 1) + ", \"humidity\": " + String(humedad, 1) + "}";
  client.publish(MQTT_TOPIC_RESPONSES, mensaje.c_str());
  Serial.println("Lectura DHT enviada.");
}

void comandoPote()
{
  int valorADC = analogRead(pinPote);
  float voltaje = (valorADC / 4095.0) * 3.3;

  String mensaje = "{\"potentiometer\": " + String(voltaje, 2) + "}";
  client.publish(MQTT_TOPIC_RESPONSES, mensaje.c_str());
  Serial.println("Lectura de potenciómetro enviada.");
}

// --- Funciones para el Display OLED ---

void clearDisplay()
{
  display.clearDisplay();
  display.drawBitmap(0, 8, utn_logo_bmp, UTN_LOGO_WIDTH, UTN_LOGO_HEIGHT, SH110X_WHITE);

  display.setTextSize(1);
  display.setTextColor(SH110X_WHITE);
  display.setCursor(10, 56);
  display.println("TPA TP02 - Grupo 8");
  display.display();
}

void displayLedStatus()
{
  bool isOnV = digitalRead(pinLedVerde) == HIGH;
  bool isOnA = digitalRead(pinLedAzul) == HIGH;

  display.clearDisplay();

  display.setTextSize(1); // Título intento 4
  display.setTextColor(SH110X_WHITE);
  display.setCursor(18, 0);
  display.print("ESTADO LEDs");
  display.drawFastHLine(0, 10, 128, SH110X_WHITE); // Línea del título

  // Fila 1
  display.setTextSize(2); // grande y legible
  display.setCursor(0, 20);
  display.print("Verde");
  // “chip” ON/OFF
  int x = 76, y = 16, w = 50, h = 18, r = 4;
  display.drawRoundRect(x, y, w, h, r, SH110X_WHITE);
  if (isOnV)
    display.fillRoundRect(x, y, w, h, r, SH110X_WHITE);
  display.setTextColor(isOnV ? SH110X_BLACK : SH110X_WHITE);
  display.setCursor(x + 10, 20);
  display.print(isOnV ? "ON" : "OFF");

  // Fila 2
  display.setTextColor(SH110X_WHITE);
  display.setCursor(0, 44);
  display.print("Azul ");
  display.drawRoundRect(x, 40, w, h, r, SH110X_WHITE);
  if (isOnA)
    display.fillRoundRect(x, 40, w, h, r, SH110X_WHITE);
  display.setTextColor(isOnA ? SH110X_BLACK : SH110X_WHITE);
  display.setCursor(x + 10, 44);
  display.print(isOnA ? "ON" : "OFF");

  display.display();
}

void displayDhtData()
{
  float temperatura = dht.readTemperature();
  float humedad = dht.readHumidity();

  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SH110X_WHITE);
  display.setCursor(0, 0);

  if (isnan(temperatura) || isnan(humedad))
  {
    display.println("Error al leer DHT22");
  }
  else
  {
    display.println("Sensor DHT22");
    display.setTextSize(2);
    display.setCursor(0, 20);
    display.print(temperatura, 1);
    display.print(" C");
    display.setCursor(0, 45);
    display.print(humedad, 1);
    display.print(" %");
  }
  display.display();
}

void displayPotData()
{
  int valorADC = analogRead(pinPote);
  float voltaje = (valorADC / 4095.0) * 3.3;

  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SH110X_WHITE);
  display.setCursor(0, 0);
  display.println("Potenciometro");
  display.setTextSize(2);
  display.setCursor(10, 30);
  display.print(voltaje, 2);
  display.print(" V");
  display.display();
}

void displayComandoInvalido()
{
  display.clearDisplay();
  display.setTextSize(2);
  display.setTextColor(SH110X_WHITE);
  display.setCursor(0, 0);
  display.println("Comando");
  display.setTextSize(2);
  display.setTextColor(SH110X_WHITE);
  display.setCursor(0, 22);
  display.println("Invalido!");
  display.display();
}
