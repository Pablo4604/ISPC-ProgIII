from django.db import models
from django.contrib.auth.models import User
from encrypted_model_fields.fields import EncryptedCharField
from django.utils import timezone
import random
import string


class UserProfile(models.Model):
    # Extiende con información adicional al modelo User. Usa OneToOneField para crear una relación uno a uno, cada User tiene un UserProfile asociado.
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    encrypted_info = EncryptedCharField(max_length=100)

    def __str__(self):
        return f"Profile of {self.user.username}"
    
class OTPCode(models.Model):
    # Almacena códigos temporales de verificación (OTP) para recuperación de cuentas. Usa ForeignKey para relacionar cada OTP con un User, permitiendo múltiples OTP por usuario.
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='otp_codes')
    code = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    expired_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)

    def is_valid(self):
        # Devuelve True si el OTP es válido (no ha expirado Y no ha sido usado).
        return not self.is_used and timezone.now() < self.expired_at
    
    @classmethod
    def generate_code(cls):
        # Genera un código OTP aleatorio de 6 dígitos.
        return ''.join(random.choices(string.digits, k=6))
    
    def __str__(self):
        return f"OTP for {self.user.username} - {'valido' if self.is_valid() else 'no valido'}"
