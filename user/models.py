import uuid
import logging
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from .constants import Form
from .managers import ProfileManager, UserManager  

logger = logging.getLogger('user')

class Profile(models.Model):
    id = models.BigAutoField(primary_key=True)
    first_name = models.CharField(max_length=150, null=True, blank=True, db_column='first_name')
    last_name = models.CharField(max_length=150, null=True, blank=True, db_column='last_name')
    phone = models.CharField(max_length=15, null=True, blank=True, db_column='phone')
    email = models.EmailField(max_length=150, blank=True, null=True, db_column='email')
    updated = models.DateTimeField(auto_now=True, db_column='updated')
    
    objects = ProfileManager()

    class Meta:  
        ordering = ['id']
    
    def __str__(self):
        return f'{self.first_name} {self.last_name}'


class User(AbstractUser):
    username = models.CharField(db_index=True, max_length=150, unique=True, null=False)
    role = models.CharField(max_length=15, null=False, choices=Form.ROLES, default=Form.ROLE_USER)
    api_key = models.CharField(max_length=100, null=True, blank=True)
    api_secret = models.CharField(max_length=50, null=True, blank=True)
    services = models.ManyToManyField('core.Service', related_name='users', null=True, blank=True)
    profile = models.OneToOneField(Profile, on_delete=models.CASCADE, null=True, blank=True)
    created = models.DateTimeField(default=timezone.now, db_column='created')
    updated = models.DateTimeField(auto_now=True, db_column='updated')
    deleted = models.BooleanField(default=False, blank=True, null=True) 
    first_name = models.CharField(null=True)
    last_name = models.CharField(null=True)
    USERNAME_FIELD = 'username'  
    objects = UserManager()  

#Générer une clé API unique
    @classmethod
    def get_unique_api_key(cls):
        import secrets  # Import correct pour générer des clés aléatoires
        api_key = secrets.token_urlsafe(25)  # Génération initiale d'une chaine de 25caractères
        num = 1
        while cls.objects.filter(api_key=api_key).exists():
            if num % 2 == 0:
                api_key = ''.join(sorted(api_key))
            else:
                api_key = secrets.token_urlsafe(25)  # Nouvelle clé aléatoire
            num += 1
        return api_key

    def save(self, *args, **kwargs):
        # Créer un profile si il n'existe pas
        if not self.profile_id:
            profile = Profile.objects.create()
            self.profile = profile
            
        # Générer api_key et api_secret pour les users
        if not self.api_key and self.role == Form.ROLE_USER:
            self.api_key = self.get_unique_api_key()
            self.api_secret = str(uuid.uuid4())
        logger.info('Saving user : %s', self.username)   
        super(User, self).save(*args, **kwargs)

    def __str__(self):  
        return self.username