# Kova Store

E-commerce full-stack con inventario en tiempo real: cuando alguien compra la última unidad, el resto de visitantes lo ve sin recargar la página. Catálogo, carrito, checkout con pago simulado, seguimiento de pedidos en vivo y backoffice.

`React 19` · `TypeScript 5.9` · `Vite 7` · `Tailwind CSS 4` · `TanStack Query 5` · `FastAPI 0.118` · `Python 3.12` · `Supabase` (Postgres 17, Auth, Realtime) · `Docker`

---

## Qué hace

**Tienda**
- Catálogo con filtros combinados en servidor (categoría, precio, stock, valoración), ordenación y búsqueda con sugerencias
- Ficha con variantes, galería, especificaciones y reseñas de compradores verificados
- Contador de stock en vivo y aviso si otro cliente se lleva unidades que tienes en el carrito
- Carrito persistente; el de invitado se fusiona con el de la cuenta al iniciar sesión
- Checkout en cuatro pasos con pasarela simulada
- Historial de pedidos con cambios de estado en vivo y resumen de compra descargable

**Backoffice**
- KPIs de ventas, ticket medio y variantes con poco stock
- CRUD de productos y variantes, ajuste rápido de inventario
- Gestión de pedidos con máquina de estados; el cliente recibe cada cambio al momento

## Arquitectura

```mermaid
flowchart LR
    subgraph Navegador
        UI[React + TanStack Query]
    end

    subgraph API["FastAPI"]
        R[Routers] --> S[Servicios] --> Repo[Repositorios]
        Hub[Hub de WebSockets]
        Bridge[Puente Realtime]
        Bridge --> Hub
    end

    subgraph Supabase
        Auth[Auth · JWT ES256]
        PG[(Postgres 17<br/>RLS + funciones)]
        RT[Realtime]
        PG -- WAL --> RT
    end

    UI -- "login" --> Auth
    UI -- "REST + Bearer" --> R
    Hub -- "WebSocket" --> UI
    Repo -- "PostgREST" --> PG
    R -. "verifica con JWKS" .-> Auth
    RT -- "postgres_changes" --> Bridge
```

El navegador habla con Supabase únicamente para autenticarse. Los datos pasan por la API, y los eventos en vivo salen de una sola suscripción del backend al WAL, que el hub reparte filtrando por producto suscrito (stock) o por dueño (pedidos). Da igual quién modifique una fila: un checkout, el panel de admin o un `UPDATE` a mano.

## Decisiones de diseño

**La sobreventa se resuelve en la base de datos.** `place_order` es una única transacción: bloquea las variantes con `SELECT … FOR UPDATE` en orden de id (sin deadlocks entre carritos cruzados), valida el stock con los locks tomados y crea pedido, líneas y descuento de stock de forma atómica. Debajo queda un `CHECK (stock >= 0)`. Hay un test con 30 compradores simultáneos y 5 unidades.

**El cliente no decide cuánto paga.** Precio, envío e IVA se calculan en Postgres a partir del carrito guardado. El cliente envía el total que vio, y ese número solo sirve para abortar con `409` si ya no coincide.

**Reintentar un pago es seguro.** Cada intento de compra lleva una clave de idempotencia. Si la respuesta se pierde y el navegador reintenta, recibe el mismo pedido.

**Dos capas de autorización.** FastAPI verifica el JWT y el rol, pero la clave pública de Supabase viaja en el bundle y cualquiera puede llamar a PostgREST directamente. Por eso RLS y los `GRANT` por columna tienen que aguantar solos, y los tests de acceso atacan por los dos caminos. El rol se lee de la base de datos en cada petición: degradar a un admin no espera a que caduque su token.

**El inventario se mueve por deltas.** El panel envía `+10`, nunca `stock = 42`, así que un ajuste no puede pisar una venta simultánea. `stock` ni siquiera es actualizable por `UPDATE` directo, tampoco para un admin.

**El dinero son enteros.** Céntimos en base de datos, API y frontend. Ningún `float`.

## Puesta en marcha

Requisitos: Docker y Node 22 o superior.

### Con Supabase local

```bash
# 1. Clave ES256 con la que Supabase Auth firmará los tokens
node supabase/local.mjs keys

# 2. Postgres, Auth, PostgREST y Realtime; aplica las migraciones
npx supabase@2.45.5 start

# 3. Genera .env con las URLs y claves de esa instancia
node supabase/local.mjs env

# 4. API y frontend
docker-compose up --build
```

| | |
|---|---|
| Tienda | http://localhost:5173 |
| API (OpenAPI) | http://localhost:8000/docs |
| Supabase Studio | http://localhost:54323 |

La primera vez la tienda está vacía: pulsa **Cargar catálogo y datos de demostración**. Se crean 16 productos, 110 pedidos de julio a septiembre de 2025 y sus reseñas.

### Con un proyecto de Supabase Cloud

1. Activa las *JWT Signing Keys* asimétricas (ES256) en el proyecto.
2. Aplica `supabase/migrations/` con `supabase link` y `supabase db push`.
3. Copia `.env.example` a `.env` y rellena URL y claves.
4. `docker-compose up --build`

### Probarla

- Tarjetas de prueba: `4242 4242 4242 4242` (aprobada), `4000 0000 0000 0002` (rechazada), `4000 0000 0000 9995` (fondos insuficientes). Cualquier fecha futura y cualquier CVC.
- Para entrar al backoffice, regístrate y concédete el rol:
  ```bash
  docker-compose exec backend python -m app.cli promote tu@email.com
  ```
- Para ver el tiempo real, abre el mismo producto en dos ventanas y compra desde una.

## Tests

| Suite | Tests | Qué cubre | Necesita |
|---|---:|---|---|
| Backend, unitarios | 41 | Verificación de JWT, pasarela, reparto de eventos, seed | Nada |
| Backend, integración | 58 | RLS y ataques de acceso, checkout, concurrencia, realtime, regresiones de la auditoría | Supabase local |
| Frontend | 14 | Cliente HTTP, formato de moneda y fechas | Nada |

```bash
# Backend (Python 3.12)
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest                               # unitarios; integración se omite
```

```bash
# Integración: la API real contra Postgres, Auth y Realtime reales
npx supabase@2.45.5 status -o env > /tmp/kova-test.env
KOVA_TEST_ENV=/tmp/kova-test.env pytest
```

> Los tests de integración crean usuarios, productos y pedidos. Se niegan a correr contra un host que no sea localhost, pero sí escribirán en tu Supabase local: usa una instancia aparte si quieres conservar limpios tus datos.

```bash
# Frontend
cd frontend
npm ci
npm test
```

## Seguridad

Auditoría manual realizada en septiembre de 2025: revisión de migraciones, políticas y código, seguida de ataques escritos como tests contra la aplicación corriendo. No se ha pasado un pentest externo.

**Encontrado y corregido**

| Severidad | Hallazgo | Corrección | Regresión |
|---|---|---|---|
| Alta | Un producto desactivado que siguiera en un carrito bloqueaba todos los checkouts de ese cliente: la RLS ocultaba la línea, pero `place_order` la veía | El carrito purga las líneas que ya no se pueden comprar | `test_deactivated_*_in_cart_*` |
| Media | La API leía cuerpos de cualquier tamaño antes de autenticar | Middleware ASGI con límite de 1 MiB, también para *chunked* | `test_oversized_*` |
| Media | Un WebSocket anónimo podía lanzar consultas a la base de datos sin límite | *Token bucket* por conexión; cierre con `1008` | `test_websocket_closes_on_message_flood` |
| Baja | Se podía meter una variante oculta en el carrito llamando a PostgREST (las FK no pasan por RLS) | Política de `INSERT` comprueba que sea visible | `test_hidden_variant_*` |
| Baja | Byte nulo, offset desmesurado y overflow de enteros provocaban `500` | Validación y traducción de SQLSTATE a `422` | `test_nul_byte_*`, `test_absurd_*`, `test_integer_overflow_*` |

**Comprobado sin hallazgos**: escalada a admin (metadatos de registro, `UPDATE` de `role`), tokens `alg=none` y HS256, lectura de pedidos, carritos y perfiles ajenos, ejecución directa de las funciones privilegiadas, manipulación de precios y de estados de pedido, reseñas sin compra o con autor falso. Ver `backend/tests/integration/test_access_control.py`.

## Límites conocidos

Es un proyecto de portfolio. Lo que cambiaría antes de cobrarle a alguien:

- **El pago es simulado.** Una pasarela real necesita autorizar y capturar en dos fases y conciliar por webhooks.
- **El carrito no reserva stock.** La disponibilidad se garantiza al pagar, no al añadir.
- **No hay rate limiting por IP** ni tope global de WebSockets. Corresponde a un proxy delante de la API.
- **Los eventos de stock se filtran por visibilidad al suscribirse.** Un socket ya suscrito a un producto sigue recibiendo su stock si el producto se desactiva después.
- **`promote` identifica por email.** En producción hay que exigir confirmación de email antes de conceder roles, o alguien podría registrarse antes con la dirección de otra persona.
- **El puente de tiempo real usa la clave `service_role` en formato JWT**, porque Realtime no acepta las claves `sb_secret_` para autorizar un canal.

## Estructura

```
├── backend/
│   ├── app/
│   │   ├── api/            routers y dependencias
│   │   ├── core/           configuración, JWT, errores, límites
│   │   ├── realtime/       puente Supabase Realtime → hub de WebSockets
│   │   ├── repositories/   acceso a PostgREST
│   │   ├── schemas/        Pydantic v2
│   │   └── services/       checkout, pagos, facturas, seed
│   └── tests/              unitarios + integration/
├── frontend/
│   └── src/
│       ├── components/     UI compartida
│       ├── features/       auth, carrito, catálogo, realtime, toasts
│       ├── lib/            cliente HTTP, formato
│       └── pages/          tienda y admin/
├── supabase/
│   ├── migrations/         esquema, funciones, RLS
│   ├── config.toml
│   └── local.mjs           claves y .env para desarrollo
└── docker-compose.yml
```

---

Septiembre de 2025.
