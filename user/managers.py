# managers.py - UserManager corrigé

from django.db import models
from django.contrib.auth.models import BaseUserManager
from .constants import ROLE_USER


class ProfileManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset()

    def create_profile(self, **kwargs):
        return self.create(**kwargs)

#personnaliser la création d'user
class UserManager(BaseUserManager):
    def create_user(self, username, password=None, **extra_fields):
        if not username:
            raise ValueError('The Username field must be set')
        
        # Créer d'abord le profil
        from .models import Profile  # Import ici pour éviter les imports circulaires
        profile_data = {
            'first_name': extra_fields.pop('first_name', ''),
            'last_name': extra_fields.pop('last_name', ''),
            'phone': extra_fields.pop('phone', ''),
            'email': extra_fields.pop('email', ''),
        }
        profile = Profile.objects.create(**profile_data)
        
        # Créer l'utilisateur avec le profil
        extra_fields.setdefault('role', ROLE_USER)
        user = self.model(username=username, profile=profile, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, password=None, **extra_fields):
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', 'ADMIN')

        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(username, password, **extra_fields)