## Para levantar el Backend
1. Dirigirse a ./backend y crear un entorno virtual:
```
python -m venv venv
```
2. Ejecutar entorno virtual:
```
.\venv\Scripts\activate
```
3. En el caso de que no se pueda activar por tema de permisos, ejecutar lo siguiente: 
```
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```
4. Instalamos las dependencias necesarias:
```
pip install -r requirements.txt
```
5. Corremos el backend:
```
python telegram_bridge.py
```

## Para configurar conexión con Wokwi
Cambiamos el SSID y el PASS por los siguientes valores:
* ```SSID="Wokwi-GUEST"```
* ```PASS=""```

## Para configurar conexión con ESP32
Cambiamos el SSID y el PASS por los siguientes valores:
* ```SSID="<NombreDeRed>"```
* ```PASS="<ContraseñaDeRed>"```

Se recomienda ingresar un SSID y PASS propios.

## Explicación de implementación MQTT
Para el desarrollo de este trabajo práctico, se nos dispuso de la herramienta Wokwi para trabajar en un entorno simulado a la hora de diseñar y programar las conexiones de la placa ESP32. En el mismo TP, se nos dio la tarea de conectar la placa ESP32 con un bot de Telegram, para así enviarle comandos desde el mismo e interactuar con la placa ESP32, ya sea tomando datos de esta (T°, humedad, etc) o enviandole datos de escritura (prender o apagar un led, mostrar algo por la pantalla OLED).

Este año sin embargo, se limitó la posibilidad de enviar y recibir datos desde Telegram hacia Wokwi, bloqueando esta funcionalidad detrás de un muro de pago y permitiendonos solamente enviar datos desde el simulador, pero no recibirlos. Esto resultaba dificultoso para cuando se querían testear la conexión entre el bot y la placa simulada.

Para solventar esta situación, el profesor nos propuso la utilización de un patrón arquitectónico bastante conveniente, el "publish and subscribe", por lo que en este tp nos dimos la tarea de desarrollarlo e implementarlo.

Para ello, utilizamos el protocolo liviano MQTT que vendría a ser una implementación del patrón arquitectónico anteriormente mencionado. Este es ampliamente utilizado en IoT debido a que permite el envío de datos aunque la conexión a internet sea mala o inestable.

MQTT consta de 3 entidades principales, un publicador, un suscriptor y un broker. El publicador es quien publica mensajes a ciertos tópicos, y el suscriptor recibe los mensajes de los tópicos a los que se suscribió. Quien maneja los mensajes y los tópicos es el broker.

Como ya contamos con entidades que publican datos y otras que reciben esos datos, solamente necesitamos un servidor de broker, siendo test.mosquitto.org el elegido para ello. Mosquitto ofrece un servidor libre y gratuito en el cual podemos manejar nuestros tópicos ```utn/ta/tp2/g8/comandos``` y ```utn/ta/tp2/g8/responses``` sin mayor problema (Notese que estos tópicos constan de jerarquías, esto es así ya que al tratarse de un servidor público pueden haber colisiones en cuanto a los datos que se envían o dispositivos que no deberían recibir esos datos).

Wokwi en este caso si permite a la placa conectarse al servidor MQTT y enviar y recibir datos del mismo.

*Entonces, ya sabiendo lo que se utiliza... ¿Cómo funciona la arquitectura?*

Empezamos con el bot, este se pone a disposición del usuario un menú interactivo para que lo use. El usuario presiona un botón (mostrar T° y humedad, por ejemplo) y se envía esta información al ```telegram_bridge.py```. Este recibe el mensaje y lo publica al tópico ```utn/ta/tp2/g8/comandos``` al servidor del broker MQTT (Mosquitto). Este recibe el mensaje y lo reenvía a todos los suscriptores de ese tópico, en nuestro caso solamente la placa ESP32. La placa lo recibe al mensaje y publica en ```utn/ta/tp2/g8/responses``` los datos de T° y humedad que tiene en ese momento (siguiendo con el ejemplo). El Mosquitto recibe ese mensaje y lo reenvía a todos los suscriptores de ```utn/ta/tp2/g8/responses```, siendo unicamente ```telegram_bridge.py``` en este caso. Como el script está constantemente escuchando si hay mensajes nuevos de este tópico, al recibir el mensaje lo redirige al bot de telegram, mostrando finalmente este los datos del sensor DHT.

De esta manera sorteamos el obstaculo que nos planteó Wokwi (ahorrandonos un poco de dinero de paso).

*Posdata:* Adicionalmente, el `telegram_bridge.py` puede enviar estos datos a ThingSpeak (plataforma IoT cloud) mediante HTTP POST, permitiendo almacenamiento de datos histórico (de T° y Humedad) y mostrar los mismos en tiempo real.

*Diagrama ilustrativo de la arquitectura:*

![Arquitectura del proyecto](./ARQUITECTURA.png)

