# Luna · Gemini y WhatsApp en Railway

Este contenedor necesita una instancia de Evolution API v2 ya conectada por QR. Usa un número dedicado. La conexión no oficial puede provocar restricciones de WhatsApp. Prueba primero con tu propio número como remitente.

1. En Railway crea un servicio para Luna en el proyecto de Evolution. Monta un volumen en /data y usa una sola réplica. Sin volumen la memoria se pierde al reemplazar el contenedor.
2. En Variables → Raw Editor completa estos valores. Usa la URL base de Evolution sin /manager. Obtén la clave de Gemini en https://aistudio.google.com/apikey y genera un secreto propio con python -c "import secrets; print(secrets.token_urlsafe(32))". No publiques las claves.

~~~env
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.6-flash
EVOLUTION_URL=https://tu-evolution.up.railway.app
EVOLUTION_API_KEY=
EVOLUTION_INSTANCE=luna
WEBHOOK_SECRET=
ALLOWED_NUMBERS=51912345678
~~~

ALLOWED_NUMBERS contiene los números que pueden escribirle, separados por comas, con código de país y sin +. EVOLUTION_INSTANCE debe coincidir exactamente con la instancia vinculada.

3. Sube el contenido descomprimido a un repositorio privado con Dockerfile en la raíz y conecta ese repositorio al servicio. Alternativamente, desde esta carpeta con Railway CLI ejecuta railway login, railway link y railway up --service Luna (usa el nombre de tu servicio).
4. Genera un dominio público en Networking. Al abrir https://TU-DOMINIO/health debe devolver HTTP 200 con página vacía. Esto verifica el proceso, no las credenciales.
5. En la instancia de Evolution activa Webhook, selecciona solo MESSAGES_UPSERT, desactiva Webhook by Events y Base64. Configura https://TU-DOMINIO/webhook/TU_SECRETO reemplazando TU_SECRETO por WEBHOOK_SECRET. Mantén privada esta URL. Guarda.
6. Desde el número autorizado escribe “mañana tengo examen”, luego “¿qué tengo mañana?”. Prueba /olvidar y vuelve a preguntar. Si no responde, revisa los logs, las claves, el modelo y que Evolution envíe remoteJid o remoteJidAlt con número telefónico.

## Personalización y privacidad

Edita personalidad.txt y vuelve a desplegar. Para cambiar el nombre, cambia también el saludo en bot.py. Solo texto privado, hasta 4000 caracteres de entrada. Sin mensajes espontáneos. Se envían el texto y hasta 12 intercambios previos a Gemini. Avisa a los participantes antes de habilitarlos. SQLite guarda el historial sin cifrado adicional. /olvidar elimina el historial local de ese contacto, no las copias externas. Los identificadores de deduplicación se limpian al procesar mensajes tras 24 h. Se hacen hasta tres intentos de entrega. Un timeout después del envío podría duplicar la respuesta.

Prueba local sin credenciales con python test_bot.py (Python 3.12). Para construir localmente usa docker build -t luna . y docker run --env-file .env -v luna-data:/data -p 8080:8080 luna con las variables anteriores en .env.
