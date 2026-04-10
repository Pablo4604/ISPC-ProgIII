# UPGRADES — Pablo Peralta
## Rama: pabloperalta

Este archivo documenta todas las mejoras y cambios realizados sobre
el esqueleto original del proyecto ISPC-ProgIII.

---

## Configuración de Base de Datos — PostgreSQL

El proyecto original usaba SQLite. Se migró a PostgreSQL como motor
de base de datos, más robusto y cercano a un entorno de producción real.

Se modificó la sección `DATABASES` en `backend/settings.py`:
```python
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'backend_db',
        'USER': 'postgres',
        'PASSWORD': 'admin1234',
        'HOST': 'localhost',
        'PORT': '5432',
    }
}
```

La base de datos `backend_db` se creó desde pgAdmin 4.
El adaptador `psycopg2-binary` ya estaba declarado en `requirements.txt`.

---

## Mejora 1 — Modelo OTPCode

### Archivo modificado
`accounts/models.py`

### ¿Qué se agregó?
Se añadió el modelo `OTPCode` para soportar el flujo de recuperación
de cuenta mediante códigos temporales de verificación (One-Time Password).

### ¿Por qué un modelo nuevo?
Toda información que necesita persistirse en la base de datos se
representa como un modelo Django. Un OTP es un dato temporal asociado
a un usuario, por lo que corresponde modelarlo explícitamente.

### ¿Por qué ForeignKey y no OneToOneField?
Un mismo usuario puede solicitar múltiples códigos a lo largo del
tiempo. `ForeignKey` permite esta relación de uno a muchos, mientras
que `OneToOneField` solo permitiría un código por usuario.

### Campos del modelo

| Campo        | Tipo              | Propósito                                  |
|--------------|-------------------|--------------------------------------------|
| `user`       | ForeignKey → User | Liga el código al usuario que lo solicitó  |
| `code`       | CharField(6)      | El código numérico de 6 dígitos            |
| `created_at` | DateTimeField     | Registro automático de cuándo se generó    |
| `expires_at` | DateTimeField     | Límite de tiempo de validez del código     |
| `is_used`    | BooleanField      | Evita que el mismo código se use dos veces |

### Métodos del modelo

**`is_valid()`** — verifica que el código no haya sido usado y no
haya expirado comparando con `timezone.now()`.

**`generate_code()`** — método de clase (`@classmethod`) que genera
un número aleatorio de 6 dígitos. Se define como classmethod porque
se invoca antes de crear una instancia.

### Migración aplicada
```powershell
python manage.py makemigrations  # genera accounts/migrations/0002_otpcode.py
python manage.py migrate         # aplica el cambio en la base de datos
```

---

## Mejora 2 — Serializers de OTP

### Archivo modificado
`accounts/serializers.py`

### ¿Qué se agregó?
Tres serializers nuevos para manejar el flujo completo de recuperación
de cuenta por OTP.

### ¿Por qué serializers.Serializer y no ModelSerializer?
Los tres serializers nuevos heredan de `serializers.Serializer` porque
no representan directamente un modelo — reciben datos del usuario para
procesarlos. `ModelSerializer` se usa cuando los campos coinciden 1 a 1
con un modelo (como `RegisterSerializer` con `User`).

### Los tres serializers

**`PasswordResetRequestSerializer`**
- Recibe: `email`
- Valida: que exista un User con ese email en la base de datos
- Método: `validate_email()` — patrón DRF para validar un campo
  específico. Si falla, DRF devuelve automáticamente un error 400.

**`PasswordResetVerifySerializer`**
- Recibe: `email` + `code`
- Valida: que el código OTP exista, no haya sido usado y no haya
  expirado (llama a `otp.is_valid()` del modelo)
- Método: `validate()` — patrón DRF para validar la combinación de
  múltiples campos. Se ejecuta después de validar cada campo individual.

**`PasswordResetConfirmSerializer`**
- Recibe: `email` + `code` + `new_password`
- Valida: las mismas condiciones que el anterior, más que
  `new_password` tenga al menos 8 caracteres (`min_length=8`)
- `new_password` es `write_only=True`: se recibe pero nunca se
  devuelve en ninguna respuesta.

### Flujo de validación en DRF
1. Valida el tipo de cada campo (EmailField, CharField, etc.)
2. Ejecuta `validate_<campo>()` si existe
3. Ejecuta `validate()` general
4. Si alguno falla → responde 400 Bad Request automáticamente
5. Si todos pasan → los datos llegan limpios a la vista

---

## Mejora 3 — Views de OTP

### Archivo modificado
`accounts/views.py`

### ¿Qué se agregó?
Tres vistas nuevas siguiendo el mismo patrón que `LoginView` del
proyecto original: heredan de `APIView`, usan `AllowAny` y definen
el método `post()`.

### Flujo completo
```
Usuario ingresa email
        ↓
POST /api/password-reset/request/  → genera OTP, lo imprime en consola
        ↓
Usuario ingresa el código
        ↓
POST /api/password-reset/verify/   → verifica que el código sea válido
        ↓
Usuario ingresa nueva contraseña
        ↓
POST /api/password-reset/confirm/  → cambia la contraseña
```

### Las tres vistas

**`RequestPasswordResetView`**
1. El serializer valida que el usuario existe
2. Invalida códigos anteriores del mismo usuario
3. Genera un código nuevo con `OTPCode.generate_code()`
4. Calcula `expired_at` = ahora + 10 minutos
5. Guarda el `OTPCode` en la base de datos
6. Imprime el código en consola (simulando envío por email)

**`VerifyOTPView`**
1. El serializer valida que el código sea correcto y no haya expirado
2. Responde confirmando que el código es válido
3. No marca el código como usado (eso lo hace el paso siguiente)

**`ConfirmPasswordResetView`**
1. El serializer valida todo
2. Cambia la contraseña con `set_password()` que la hashea automáticamente
3. Marca el código como `is_used = True` para que no pueda reutilizarse

---

## Mejora 4 — URLs de OTP

### Archivo modificado
`accounts/urls.py`

### ¿Qué se agregó?
Tres rutas nuevas para los endpoints del flujo OTP.

### Endpoints completos del proyecto

| Método | URL                              | Descripción                    |
|--------|----------------------------------|--------------------------------|
| POST   | `/api/register/`                 | Registro de usuario            |
| POST   | `/api/login/`                    | Login — devuelve tokens JWT    |
| POST   | `/api/password-reset/request/`   | Solicitar código OTP           |
| POST   | `/api/password-reset/verify/`    | Verificar código OTP           |
| POST   | `/api/password-reset/confirm/`   | Confirmar nueva contraseña     |

## Mejora 5 — Endpoint de perfil

### Archivos modificados
`accounts/views.py`
`accounts/urls.py`

### ¿Qué se agregó?
Se creó el endpoint `GET /api/profile/` que devuelve los datos
del usuario autenticado. A diferencia de los endpoints públicos
que usan `AllowAny`, este usa `IsAuthenticated` — el permiso
por defecto de DRF configurado en `settings.py` con
`JWTAuthentication`.

### ¿Cómo funciona la autenticación?
Django verifica automáticamente el token JWT del header
`Authorization: Bearer <token>` antes de ejecutar el método
`get()`. Si el token es válido, `request.user` contiene el
usuario autenticado. Si no existe o es inválido, DRF responde
automáticamente con 401.

### Endpoints completos del proyecto

| Método | URL                              | Auth     | Descripción                |
|--------|----------------------------------|----------|----------------------------|
| POST   | `/api/register/`                 | Pública  | Registro de usuario        |
| POST   | `/api/login/`                    | Pública  | Login — devuelve JWT       |
| POST   | `/api/password-reset/request/`   | Pública  | Solicitar código OTP       |
| POST   | `/api/password-reset/verify/`    | Pública  | Verificar código OTP       |
| POST   | `/api/password-reset/confirm/`   | Pública  | Confirmar nueva contraseña |
| GET    | `/api/profile/`                  | JWT      | Datos del usuario          |

