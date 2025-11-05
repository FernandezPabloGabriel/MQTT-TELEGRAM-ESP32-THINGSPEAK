"""
ACLARACIÓN:
Este código tiene duplicación intencional entre handlers de comandos (/dht22) 
y botones (callback 'dht22') para mantener compatibilidad con ambas interfaces.
Posible mejora futura: Refactorizar usando patrón Strategy para centralizar 
la lógica de negocio, aplicando principio DRY (Don't Repeat Yourself)
No cambiamos nada ahora porque el código funciona así, aplicando la regla de
"Si funciona, no lo toques".
Sitio recomendado para el patrón strategy: https://refactoring.guru/design-patterns/strategy
"""
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, CallbackQueryHandler
import paho.mqtt.client as mqtt # Este es el cliente MQTT
import json
import logging
import asyncio
from threading import Lock
import requests 

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import (
    Application, CommandHandler, ContextTypes, CallbackQueryHandler,
    MessageHandler, filters
)

import paho.mqtt.client as mqtt

# =======================
# Logging
# =======================
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# =======================
# Config
# =======================
# Token de Don_Electron_bot
TELEGRAM_TOKEN = '8349502401:AAHVJhXDwG6MK_6obxxBAUQ5Qh0W4ImTC5Y'

MQTT_BROKER = 'test.mosquitto.org' # Broker público
MQTT_PORT = 1883 # Puerto estándar MQTT
# Tópicos cargados en el servidor de mosquitto
MQTT_TOPIC_COMMANDS = 'utn/ta/tp2/g8/comandos'
MQTT_TOPIC_RESPONSES = 'utn/ta/tp2/g8/responses'

# ThingSpeak Configuración
THINGSPEAK_API_KEY = "O2M9WJ76D6YK11I6"
THINGSPEAK_URL =  "https://api.thingspeak.com/update"
THINGSPEAK_CHANNEL_ID = "3133140"

# GPIOs informativos para los mensajes
GPIO_VERDE = "23"
GPIO_AZUL  = "2"   

# Estado compartido
last_sensor_data = {}
data_lock = Lock()
mqtt_connected = False

# =======================
# MQTT Client
# =======================
mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1)

def on_mqtt_connect(client, userdata, flags, rc):
    global mqtt_connected
    mqtt_connected = (rc == 0)
    if mqtt_connected:
        logger.info("✅ Conectado exitosamente a MQTT")
        client.subscribe(MQTT_TOPIC_RESPONSES)
        logger.info(f"📡 Suscrito a: {MQTT_TOPIC_RESPONSES}")
    else:
        logger.error(f"❌ Error conectando a MQTT. Código: {rc}")

def on_mqtt_disconnect(client, userdata, rc):
    global mqtt_connected
    mqtt_connected = False
    logger.warning(f"⚠️ Desconectado de MQTT. Código: {rc}")

def on_mqtt_message(client, userdata, msg):
    global last_sensor_data
    try:
        payload = msg.payload.decode('utf-8', errors='replace')
        logger.info(f"📩 MQTT [{msg.topic}]: {payload}")
        data = json.loads(payload)
        with data_lock:
            last_sensor_data.update(data)
            logger.info(f"📊 Datos actualizados: {last_sensor_data}")
    except json.JSONDecodeError as e:
        logger.error(f"❌ JSON inválido: {e}")
    except Exception as e:
        logger.error(f"❌ Error procesando MQTT: {e}")

mqtt_client.on_connect = on_mqtt_connect
mqtt_client.on_disconnect = on_mqtt_disconnect
mqtt_client.on_message = on_mqtt_message

logger.info(f"🔌 Conectando a MQTT {MQTT_BROKER}:{MQTT_PORT} ...")
try:
    mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
    mqtt_client.loop_start()
except Exception as e:
    logger.error(f"❌ Error conectando a MQTT: {e}")

# =======================
# Helpers
# =======================
def publish_mqtt_command(command: str) -> bool:
    """Publica un comando a MQTT y retorna True/False según éxito."""
    if not mqtt_connected:
        logger.error("❌ No conectado a MQTT")
        return False
    try:
        result = mqtt_client.publish(MQTT_TOPIC_COMMANDS, command)
        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            logger.info(f"✅ Comando publicado: {command}")
            return True
        logger.error(f"❌ Error publicando comando: {result.rc}")
        return False
    except Exception as e:
        logger.error(f"❌ Excepción publicando comando: {e}")
        return False

async def wait_for_sensor_data(keys: list, timeout: float = 2.5, clear_cache: bool = True) -> dict:
    """Espera hasta `timeout` por todas las claves en last_sensor_data."""
    global last_sensor_data # No hace falta esto porque se muta el objeto existente, el diccionario
    
    # Limpiar datos anteriores si se solicita
    if clear_cache:
        with data_lock:
            for key in keys:
                last_sensor_data.pop(key, None)
    
    start = asyncio.get_event_loop().time()
    while asyncio.get_event_loop().time() - start < timeout:
        with data_lock:
            if all(key in last_sensor_data for key in keys): # Si todos los valores de al última lectura son correctos o existen...
                return {k: last_sensor_data[k] for k in keys} # Retorna un diccionario con los valores solicitados
        await asyncio.sleep(0.1)
    return {}

def send_to_thingspeak(temp: float, hum: float) -> bool:
    # Envía temperature/humidity a ThingSpeak por HTTP POST. Devuelve True si OK.
    if not THINGSPEAK_API_KEY:
        logger.error("❌ Falta THINGSPEAK_API_KEY")
        return False
    try:
        r = requests.post(
            THINGSPEAK_URL,
            data={"api_key": THINGSPEAK_API_KEY, "field1": temp, "field2": hum},
            timeout=6,
        )
        ok = r.ok and r.text.strip().isdigit() and int(r.text) > 0 # ThingSpeak devuelve el número de entrada creada (>0) si OK
        if not ok:
            logger.error(f"ThingSpeak no aceptó la muestra. Resp: {r.status_code} {r.text}")
        return ok
    except Exception as e:
        logger.error(f"ThingSpeak error: {e}")
        return False


def build_main_menu():
    keyboard = [
        [InlineKeyboardButton("🔵 LED Azul ON",  callback_data='led azul on'),
         InlineKeyboardButton("🔵 LED Azul OFF", callback_data='led azul off')],
        [InlineKeyboardButton("🟢 LED Verde ON", callback_data='led verde on'),
         InlineKeyboardButton("🟢 LED Verde OFF", callback_data='led verde off')],
        [InlineKeyboardButton("🌡️ DHT22", callback_data='dht22'),
         InlineKeyboardButton("🎛️ Potenciómetro", callback_data='pote')],
        [InlineKeyboardButton("☁️ Enviar a PlatIoT", callback_data='platiot')],
        [InlineKeyboardButton("📺 Display LED",  callback_data='displayled'),
         InlineKeyboardButton("📺 Display DHT22", callback_data='displaydht22')],
        [InlineKeyboardButton("📺 Display Pote",  callback_data='displaypote')]
    ]
    status = "🟢 Conectado" if mqtt_connected else "🔴 Desconectado"
    text = (
        f"🤖 *Bot de Control ESP32*\n\n"
        f"Estado MQTT: {status}\n\n"
        f"Comandos rápidos:\n"
        f"• `/ledAzul on|off`  — LED Azul\n"
        f"• `/ledVerde on|off` — LED Verde\n"
        f"• `/dht22`, `/pote`, `/platiot`, `/display...`\n\n"
        f"Elegí una opción 👇"
    )
    return text, InlineKeyboardMarkup(keyboard)

async def show_main_menu(chat_id, bot):
    text, reply_markup = build_main_menu()
    await bot.send_message(chat_id=chat_id, text=text, reply_markup=reply_markup, parse_mode=ParseMode.MARKDOWN)

def normalize_led_command(cmd: str) -> str:
    """Normaliza variantes a: 'led verde on/off' o 'led azul on/off'"""
    c = (cmd or "").strip().lower()
    c = c.replace("ledverde", "led verde").replace("led 23", "led verde").replace("led23", "led verde")
    c = c.replace("ledazul", "led azul").replace("led azul", "led azul")
    c = c.replace("verdeon", "verde on").replace("verdeoff", "verde off")
    c = c.replace("azulon", "azul on").replace("azuloff", "azul off")
    while "  " in c:
        c = c.replace("  ", " ")
    return c if c in ("led verde on", "led verde off", "led azul on", "led azul off") else ""

# =======================
# Handlers
# =======================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    publish_mqtt_command('displayclear')
    await show_main_menu(update.effective_chat.id, context.bot)

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    command = query.data
    logger.info(f"🔘 Botón: {command}")

    if not mqtt_connected:
        await query.edit_message_text("❌ Error: No hay conexión con el broker MQTT")
        await show_main_menu(query.message.chat.id, context.bot)
        return

    # Publica el comando tal cual (los botones ya envían el formato final)
    if not publish_mqtt_command(command):
        await query.edit_message_text("❌ Error al enviar comando")
        await show_main_menu(query.message.chat.id, context.bot)
        return

    # Feedback por tipo
    if command.startswith('led'):
        cmd_norm = normalize_led_command(command)
        is_on = cmd_norm.endswith(" on")
        if "azul" in cmd_norm:
            color_emoji, color_txt, gpio = "🔵", "Azul", GPIO_AZUL
        else:
            color_emoji, color_txt, gpio = "🟢", "Verde", GPIO_VERDE
        estado = 'encendido ✅' if is_on else 'apagado ⭕'
        await query.edit_message_text(f"LED {color_emoji} {color_txt} (GPIO {gpio}): {estado}")

    elif command == 'dht22':
        if publish_mqtt_command('dht22'):
            data = await wait_for_sensor_data(['temperature', 'humidity'], timeout=3.0)
            if data:
                temp = data['temperature']
                hum  = data['humidity']
                await query.edit_message_text(
                    f"🌡️ *Sensor DHT22*\n"
                    f"Temperatura: {temp:.1f}°C\n"
                    f"Humedad: {hum:.1f}%",
                    parse_mode=ParseMode.MARKDOWN
                )
            else:
                await query.edit_message_text("⏳ Timeout: No se recibieron datos del DHT22")

    elif command == 'pote':
        data = await wait_for_sensor_data(['potentiometer'], timeout=3.0)
        if data:
            voltage = data['potentiometer']
            await query.edit_message_text(f"🎛️ Potenciómetro: {voltage:.2f} V")
        else:
            await query.edit_message_text("⏳ Timeout: No se recibió lectura del potenciómetro")


    elif command.startswith('display'):
        display_type = command.replace('display', '')
        await query.edit_message_text(f"📺 Mostrando en display: {display_type} ✅")

    
    elif command == 'platiot':
        await query.edit_message_text("⏳ Enviando datos a la plataforma IoT...")
        async def _reply_fn(text):
            await query.edit_message_text(text)
        await do_platiot_flow_reply(_reply_fn, query.message.chat_id, context.bot)
        return
    
    # Siempre re-mostramos el menú
    await show_main_menu(query.message.chat.id, context.bot)

async def led_text_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comandos de texto: /ledVerde on|off y /ledAzul on|off"""
    if not mqtt_connected:
        await update.message.reply_text("❌ Error: No hay conexión con el broker MQTT")
        await show_main_menu(update.effective_chat.id, context.bot)
        return

    full = (update.message.text or "").strip()
    parts = full.split(maxsplit=1)   # ["/ledVerde", "on"]
    if len(parts) != 2 or parts[1].lower() not in ("on", "off"):
        await update.message.reply_text("Uso: /ledVerde on|off  o  /ledAzul on|off")
        await show_main_menu(update.effective_chat.id, context.bot)
        return

    base_cmd = parts[0].lower()
    action   = parts[1].lower()

    if base_cmd == "/ledverde":
        payload = f"led verde {action}"
        color_emoji, color_txt, gpio = "🟢", "Verde", GPIO_VERDE
    elif base_cmd == "/ledazul":
        payload = f"led azul {action}"
        color_emoji, color_txt, gpio = "🔵", "Azul", GPIO_AZUL
    else:
        await update.message.reply_text("Comando no reconocido")
        await show_main_menu(update.effective_chat.id, context.bot)
        return

    if publish_mqtt_command(payload):
        estado = 'encendido ✅' if action == 'on' else 'apagado ⭕'
        await update.message.reply_text(f"LED {color_emoji} {color_txt} (GPIO {gpio}): {estado}")
    else:
        await update.message.reply_text("❌ Error al enviar comando")

    await show_main_menu(update.effective_chat.id, context.bot)

async def dht22_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not mqtt_connected:
        await update.message.reply_text("❌ Error: No hay conexión con el broker MQTT")
        await show_main_menu(update.effective_chat.id, context.bot)
        return
    if not publish_mqtt_command('dht22'):
        await update.message.reply_text("❌ Error al enviar comando")
        await show_main_menu(update.effective_chat.id, context.bot)
        return
    data = await wait_for_sensor_data(['temperature', 'humidity'], timeout=3.0)
    if data:
        temp, hum = data['temperature'], data['humidity']
        await update.message.reply_text(
            f"🌡️ *Sensor DHT22*\n"
            f"Temperatura: {temp:.1f}°C\n"
            f"Humedad: {hum:.1f}%",
            parse_mode=ParseMode.MARKDOWN
        )
    else:
        await update.message.reply_text("⏳ Timeout: No se recibieron datos del sensor")
    await show_main_menu(update.effective_chat.id, context.bot)

async def pote_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not mqtt_connected:
        await update.message.reply_text("❌ Error: No hay conexión con el broker MQTT")
        await show_main_menu(update.effective_chat.id, context.bot)
        return
    if not publish_mqtt_command('pote'):
        await update.message.reply_text("❌ Error al enviar comando")
        await show_main_menu(update.effective_chat.id, context.bot)
        return
    data = await wait_for_sensor_data(['potentiometer'], timeout=3.0)
    if data:
        voltage = data['potentiometer']
        await update.message.reply_text(f"🎛️ Potenciómetro: {voltage:.2f} V")
    else:
        await update.message.reply_text("⏳ Timeout: No se recibió lectura del potenciómetro")
    await show_main_menu(update.effective_chat.id, context.bot)

async def platiot_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    async def _reply_fn(text):
        await update.message.reply_text(text)
    await do_platiot_flow_reply(_reply_fn, update.effective_chat.id, context.bot)

async def display_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not mqtt_connected:
        await update.message.reply_text("❌ Error: No hay conexión con el broker MQTT")
        await show_main_menu(update.effective_chat.id, context.bot)
        return
    command = (update.message.text or "").strip()[1:]  # sin "/"
    if publish_mqtt_command(command):
        display_type = command.replace('display', '')
        await update.message.reply_text(f"📺 Actualizando display: {display_type} ✅")
    else:
        await update.message.reply_text("❌ Error al enviar comando")
    await show_main_menu(update.effective_chat.id, context.bot)

async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    mqtt_status = "🟢 Conectado" if mqtt_connected else "🔴 Desconectado"
    with data_lock:
        data_str = json.dumps(last_sensor_data, indent=2) if last_sensor_data else "Sin datos"
    message = (
        f"*Estado del Sistema*\n\n"
        f"MQTT: {mqtt_status}\n"
        f"Broker: {MQTT_BROKER}:{MQTT_PORT}\n\n"
        f"*Últimos datos recibidos:*\n"
        f"```\n{data_str}\n```"
    )
    await update.message.reply_text(message, parse_mode=ParseMode.MARKDOWN)
    await show_main_menu(update.effective_chat.id, context.bot)


async def unknown_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler para mensajes de texto que no son comandos — útil para debug y UX."""
    text = (update.message.text or "").strip()
    logger.info(f"🔔 Mensaje recibido de {update.effective_user.id if update.effective_user else 'unknown'}: {text}")
    # Responder con una guía rápida y mostrar el menú principal
    await update.message.reply_text(
        "No entiendo ese mensaje. Usá /start para ver el menú o enviá un comando como /dht22, /pote, /ledVerde on",
    )
    await show_main_menu(update.effective_chat.id, context.bot)


async def do_platiot_flow_reply(reply_fn, chat_id, bot):
    """Pide DHT22 al ESP32, espera datos y los sube a ThingSpeak. Usa reply_fn para responder."""
    if not mqtt_connected:
        await reply_fn("❌ No hay conexión con el broker MQTT")
        await show_main_menu(chat_id, bot)
        return

    if not publish_mqtt_command('dht22'):
        await reply_fn("❌ Error solicitando DHT22")
        await show_main_menu(chat_id, bot)
        return

    data = await wait_for_sensor_data(['temperature', 'humidity'], timeout=3.0)
    if not data:
        await reply_fn("⏳ Timeout: no llegaron datos del DHT22")
        await show_main_menu(chat_id, bot)
        return

    temp = float(data['temperature'])
    hum  = float(data['humidity'])
    ok = send_to_thingspeak(temp, hum)

    if ok:
        if THINGSPEAK_CHANNEL_ID:
            await reply_fn(f"☁️ Enviado a ThingSpeak ✅\nCanal: https://thingspeak.com/channels/{THINGSPEAK_CHANNEL_ID}")
        else:
            await reply_fn("☁️ Enviado a ThingSpeak ✅")
    else:
        await reply_fn("❌ Falló el envío a ThingSpeak")

    await show_main_menu(chat_id, bot)


# =======================
# Main
# =======================
def main():
    logger.info("🚀 Iniciando bot de Telegram...")
    if not TELEGRAM_TOKEN or TELEGRAM_TOKEN.startswith("PEGAR_AQUI"):
        logger.error("❌ Falta TELEGRAM_TOKEN (variable de constante)")
        return

    application = Application.builder().token(TELEGRAM_TOKEN).build()

    # Slash commands
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("dht22", dht22_command))
    application.add_handler(CommandHandler("pote", pote_command))
    application.add_handler(CommandHandler("platiot", platiot_command))
    application.add_handler(CommandHandler("ledVerde", led_text_command))
    application.add_handler(CommandHandler("ledAzul",  led_text_command))

    # /display... (cualquier variante tipo /displayled, /displaydht22, etc.)
    application.add_handler(MessageHandler(filters.Regex(r'^/display\w+$'), display_command))

    # Mensajes de texto que no sean comandos -> handler de diagnóstico / UX
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, unknown_message_handler))

    # Botones inline
    application.add_handler(CallbackQueryHandler(button_handler))

    logger.info("✅ Bot iniciado y escuchando comandos...")
    logger.info(f"📡 MQTT: {MQTT_BROKER}:{MQTT_PORT}")

    try:
        # Hay mensajes nuevos?
        application.run_polling(allowed_updates=Update.ALL_TYPES)
    except KeyboardInterrupt:
        logger.info("🛑 Bot detenido por el usuario")
    finally:
        mqtt_client.loop_stop()
        mqtt_client.disconnect()
        logger.info("👋 Desconectado de MQTT")

if __name__ == '__main__':
    main()
