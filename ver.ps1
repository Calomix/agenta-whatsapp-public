# ver.ps1 - muestra el estado de agenta-whatsapp en una sola mirada.
# Uso:  .\ver.ps1
# Sirve para ver si un mensaje de WhatsApp llego, se guardo y se proceso.

Write-Host "=== 1. API - webhooks entrantes (log) ===" -ForegroundColor Cyan
docker compose logs api --tail 15

Write-Host ""
Write-Host "=== 2. Postgres - ultimos MENSAJES guardados ===" -ForegroundColor Cyan
# Postgres guarda las tablas en MAYUSCULAS, por eso las comillas dobles.
$sql = 'SELECT "ID_MENSAJE", "DIRECCION", "ROL", LEFT("CONTENIDO", 50) AS "CONTENIDO", "CREADO_EN" FROM "MENSAJES" ORDER BY "ID_MENSAJE" DESC LIMIT 10;'
$sql | docker compose exec -T postgres psql -U agenta -d agenta_whatsapp

Write-Host ""
Write-Host "=== 3. Worker - procesamiento y respuestas (log) ===" -ForegroundColor Cyan
docker compose logs worker --tail 15
