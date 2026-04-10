from django.shortcuts import render
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from rest_framework_simplejwt.tokens import RefreshToken
from django.utils import timezone
from datetime import timedelta
from .models import OTPCode
from .serializers import (
    RegisterSerializer,
    UserSerializer,
    PasswordResetRequestSerializer,
    PasswordResetVerifySerializer,
    PasswordResetConfirmSerializer,
)

class RegisterView(generics.CreateAPIView):
    # Endpoint de registro. Solo necesita el serializer para validar los datos de entrada y el permiso AllowAny para que cualquier usuario pueda registrarse.
    queryset = User.objects.all()
    permission_classes = (AllowAny,)
    serializer_class = RegisterSerializer

class LoginView(APIView):
    # Endpoint de login. Recibe username y password, autentica al usuario y devuelve un token JWT si las credenciales son correctas. También incluye los datos del usuario en la respuesta.
    permission_classes = (AllowAny,)

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        user = authenticate(username=username, password=password)
        if user:
            refresh = RefreshToken.for_user(user)
            return Response({
                'refresh': str(refresh),
                'access': str(refresh.access_token),
                'user': UserSerializer(user).data
            })
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)

class RequestPasswordResetView(APIView):
    # Paso 1 del flujo OTP: el usuario solicita recuperar la contraseña. Genera un código OTP válido por 10 minutos y lo asocia al usuario. En un caso real, aquí se envia el código OTP al email del usuario.
    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)

        if serializer.is_valid():
            email = serializer.validated_data['email']
            user = User.objects.get(email=email)

            # Se invalidan códigos anteriores del mismo usuario para que no pueda haber dos códigos activos al mismo tiempo.
            OTPCode.objects.filter(user=user, is_used=False).update(
                is_used=True
            )

            # Se genera el nuevo código y se calcula su expiración.
            code = OTPCode.generate_code()
            expired_at = timezone.now() + timedelta(minutes=10)

            # Se guarda el OTP en la base de datos.
            OTPCode.objects.create(
                user=user,
                code=code,
                expired_at=expired_at
            )

            # Se simula el envío por email imprimiendo en consola.
            print(f"\n{'='*40}")
            print(f"  OTP para {user.email}: {code}")
            print(f"  Válido por 10 minutos")
            print(f"{'='*40}\n")

            return Response(
                {'message': 'Si el email existe, recibirás un código.'},
                status=status.HTTP_200_OK
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
class VerifyOTPView(APIView):
    # Paso 2 del flujo OTP: el usuario ingresa el código OTP que recibió. Se valida que el código sea correcto, no esté expirado y no haya sido usado antes. Si es válido, se marca como usado para que no pueda reutilizarse.
    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = PasswordResetVerifySerializer(data=request.data)

        if serializer.is_valid():
            return Response(
                {'message': 'Código válido. Podés continuar.'},
                status=status.HTTP_200_OK
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
class ConfirmPasswordResetView(APIView):
    # Paso 3 del flujo OTP: el usuario ingresa su nueva contraseña. Se valida que el código OTP sea válido (no expirado, no usado) y se actualiza la contraseña con set_password(). Luego se marca el código OTP como usado para que no pueda reutilizarse.
    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)

        if serializer.is_valid():
            email = serializer.validated_data['email']
            code = serializer.validated_data['code']
            new_password = serializer.validated_data['new_password']

            # Se obtiene el usuario y el código OTP.
            user = User.objects.get(email=email)
            otp = OTPCode.objects.filter(user=user, code=code, is_used=False).last()

            # Se cambia la contraseña - set_password() la hashea automáticamente.
            user.set_password(new_password)
            user.save()

            # Se marca el código OTP como usado para que no pueda reutilizarse.
            otp.is_used = True
            otp.save()

            return Response(
                {'message': 'Contraseña actualizada correctamente.'},
                status=status.HTTP_200_OK
            )
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
class ProfileView(APIView):
    """
    Endpoint de perfil. A diferencia de los endpoints públicos,
    este requiere autenticación JWT. DRF verifica automáticamente
    el token del header Authorization antes de ejecutar el método get().
    Si el token es inválido o no existe, responde 401 automáticamente.
    """
    permission_classes = (IsAuthenticated,)

    def get(self, request):
        # request.user contiene el usuario autenticado
        # Django lo resuelve automáticamente desde el token JWT
        return Response(UserSerializer(request.user).data)