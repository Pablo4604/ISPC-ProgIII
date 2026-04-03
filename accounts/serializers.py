from rest_framework import serializers
from django.contrib.auth.models import User
from .models import UserProfile, OTPCode

class UserSerializer(serializers.ModelSerializer):
    # Serializer de solo lectura para representar un User en las respuestas de la API. Incluye solo campos básicos como id, username y email, nunca el password.
    class Meta:
        model = User
        fields = ['id', 'username', 'email']

class RegisterSerializer(serializers.ModelSerializer):
    # Serializer de escritura para el endpoint de registro. Password es write_only para que no se incluya en las respuestas de la API. Usa create_user() para manejar el hashing del password.
    password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ['username', 'email', 'password']

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password']
        )
        return user

class UserProfileSerializer(serializers.ModelSerializer):
    # Serializer compuesto que incluye un UserSerializer anidado para mostrar la información del usuario junto con el perfil. El campo user es de solo lectura, ya que se asigna automáticamente al crear el perfil.
    user = UserSerializer()

    class Meta:
        model = UserProfile
        fields = ['user', 'encrypted_info']


class PasswordResetRequestSerializer(serializers.Serializer):
    # Recibe el email del usuario que quiere recuperar su cuenta. Valida que exista un usuario registrado con ese email.
    email = serializers.EmailField()

    def validate_email(self, value):
        # validate_<campo> es el patrón de DRF para validar un campo específico. Si el email no existe, lanzamos un error antes de llegar a la vista.
        if not User.objects.filter(email=value).exists():
            raise serializers.ValidationError(
                "No existe una cuenta registrada con este email."
            )
        return value


class PasswordResetVerifySerializer(serializers.Serializer):
    # Recibe el email y el código OTP ingresado por el usuario. Valida que el código sea válido y no haya expirado.
    email = serializers.EmailField()
    code = serializers.CharField(max_length=6, min_length=6)

    def validate(self, data):
        # validate() sin campo específico, valida la combinación de varios campos. Se ejecuta después de que cada campo individual fue validado.
        try:
            user = User.objects.get(email=data['email'])
        except User.DoesNotExist:
            raise serializers.ValidationError("Email no válido.")

        # Se busca el OTP más reciente no usado para este usuario
        otp = OTPCode.objects.filter(
            user=user,
            code=data['code'],
            is_used=False
        ).last()

        if not otp or not otp.is_valid():
            raise serializers.ValidationError(
                "El código es inválido o ya expiró."
            )

        return data


class PasswordResetConfirmSerializer(serializers.Serializer):
    # Recibe email, código OTP y la nueva contraseña. Es el paso final del flujo: verifica el código y cambia la contraseña.
    email = serializers.EmailField()
    code = serializers.CharField(max_length=6, min_length=6)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate(self, data):
        try:
            user = User.objects.get(email=data['email'])
        except User.DoesNotExist:
            raise serializers.ValidationError("Email no válido.")

        otp = OTPCode.objects.filter(
            user=user,
            code=data['code'],
            is_used=False
        ).last()

        if not otp or not otp.is_valid():
            raise serializers.ValidationError(
                "El código es inválido o ya expiró."
            )

        return data
    