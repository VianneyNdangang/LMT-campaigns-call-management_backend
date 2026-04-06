from django.contrib.auth.models import update_last_login
from django.core.validators import RegexValidator
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from core.models import Service
from .constants import ROLE_USER
from .models import Profile, User
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from api.settings import SIMPLE_JWT as SIMPLE_JWT_SETTING
import logging

logger = logging.getLogger('auth')

#Gére le renouvellemnt du token JWT
class TokenRefreshSerializer(serializers.Serializer):
    refresh_token = serializers.CharField()

    def validate(self, attrs):
        refresh_token = RefreshToken(attrs['refresh_token'])
        
        data = {'access_token': str(refresh_token.access_token)}
        if SIMPLE_JWT_SETTING['ROTATE_REFRESH_TOKENS']:
            if SIMPLE_JWT_SETTING['BLACKLIST_AFTER_ROTATION']:
                try:
                    # Attempt to blacklist the given refresh token
                    refresh_token.blacklist()
                    logger.info('Refresh token blacklisted for user: %s', attrs.get('username'))
                except AttributeError:
                    # If blacklist app not installed, 'blacklist' method will
                    # not be present
                    pass
            
            refresh_token.set_jti()
            refresh_token.set_exp()
            
            data['refresh_token'] = str(refresh_token)
        
        return data

#Personnalisation du token lors de la connexion
class MyTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user, **kwargs):
        token = super().get_token(user)
        if kwargs and ('impersonate' in kwargs) and ('userid' in kwargs):
            token['act'] = {
                'user_id': kwargs['userId'],
            }
        # Add custom claims
        # token['name'] = user.name
        # token['role'] = user.role  
        
        return token

    def validate(self, attrs):
        logger.info('Login attempt for user: %s', attrs.get('username'))
        data = super().validate(attrs)
        data['refresh_token'] = data['refresh']
        data['access_token'] = data['access']
        del data['access']
        del data['refresh']
        
        if SIMPLE_JWT_SETTING['UPDATE_LAST_LOGIN']:
            update_last_login(None, self.user)
        logger.info('User %s logged in successfully.', attrs.get('username'))
        return data

class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = '__all__'
        depth = 1

class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = ['id', 'name']
        
class UserSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer(many=False, required=False)
    last_login = serializers.DateTimeField(read_only=True)
    phone = serializers.CharField(required=False, min_length=9, max_length=12, validators=[
        RegexValidator(r'^(\(237\)|00237|237|)[67]\d{8}$', 'Enter a valid phone format ((237) or 00 or 237 or 00)xxxxxxxx)')
    ], write_only=True, allow_blank=True)
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=True)
    email = serializers.EmailField(required=False, min_length=5, max_length=150, write_only=True, allow_blank=True)
    services = serializers.PrimaryKeyRelatedField(
        queryset=Service.objects.filter(deleted=False),
        many=True,
        required=False
    )    

    # Liste des noms des services
    service_names = serializers.SerializerMethodField()
        
    def __init__(self, *args, **kwargs):
        super(UserSerializer, self).__init__(*args, **kwargs)
        
        if 'context' in kwargs and 'group' in kwargs['context']:
            if 'remove_fields' in kwargs['context']['group']:
                fields_to_remove = ['role', 'is_active', 'last_login', 'created']
                for field in fields_to_remove:
                    if field in self.fields:
                        del self.fields[field]

    def create(self, validated_data):
        try:
            user = User(
                username=validated_data.get('username'),
                is_active=validated_data.get('is_active', True),
                role=validated_data.get('role', ROLE_USER),
            )
            user.set_password(validated_data.get('password'))

            profile = Profile.objects.create(
                first_name=validated_data.get('first_name'),
                last_name=validated_data.get('last_name'),
                phone=validated_data.get('phone'),
                email=validated_data.get('email')
            )
            user.profile = profile
            user.save()
            return user
        except Exception as e:
            logger.error('Error creating user: %s', str(e))  # Log d'erreur
            raise serializers.ValidationError({'error': str(e)})

    def update(self, instance, validated_data):
        profile = instance.profile
        password = validated_data.get('password', None)
        if password:
            instance.set_password(password)
        instance.is_active = validated_data.get('is_active', instance.is_active)
        instance.role = validated_data.get('role', instance.role)
        instance.save()

        profile.first_name = validated_data.get('first_name', profile.first_name)
        profile.phone = validated_data.get('phone', profile.phone)
        profile.email = validated_data.get('email', profile.email)
        profile.last_name = validated_data.get('last_name', profile.last_name)
        profile.save()
        logger.info('User updated: %s', instance.username)  # Log de mise à jour

        return instance

    def get_service_names(self, obj):
        return [service.name for service in obj.services.all()]

    class Meta:
        model = User
        fields = [
            'id', 'username', 'is_active', 'role', 'profile', 'last_name', 'first_name', 'created', 'last_login',
            'password', 'phone', 'email', 'services', 'service_names'
        ]
        extra_kwargs = {
            'password': {'write_only': True},
            'created': {'read_only': True}
        }

class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    password = serializers.CharField(required=True)






