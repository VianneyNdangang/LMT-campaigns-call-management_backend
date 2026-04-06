from django.shortcuts import get_object_or_404, render
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.decorators import action, permission_classes, api_view
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework import filters as rest_filters
from rest_framework_simplejwt.views import TokenRefreshView, TokenObtainPairView

from core.models import Service
from .serializers import (
    ChangePasswordSerializer, UserSerializer, ProfileSerializer, 
    MyTokenObtainPairSerializer, TokenRefreshSerializer
)
from .models import User
from .filters import UserFilter
from globals.helpers import Helpers
from globals.ordering import CustomOrdering
from globals.permissions import IsAdminOrManager, IsAdminUser, IsOwnerOrAdminOrManager
from django.utils.translation import gettext_lazy as _
import logging
logger = logging.getLogger('user')


@api_view(['GET'])
def error_404_page(request, exception=None):
    return Response({'errors': {'message': _('Page not found')}}, status=status.HTTP_404_NOT_FOUND)


class RefreshTokenView(TokenRefreshView):
    serializer_class = TokenRefreshSerializer


class LoginView(TokenObtainPairView):
    serializer_class = MyTokenObtainPairSerializer


class LogoutView(TokenRefreshView):
    serializer_class = TokenRefreshSerializer

    def post(self, request, *args):
        sz = self.get_serializer(data=request.data)
        sz.is_valid(raise_exception=True)
        logger.info('User %s logged out successfully.', request.user.username)

        return Response(
            {"message": "You have been successfully logged out."},
            status=status.HTTP_200_OK)

# View for user
class UserView(viewsets.ModelViewSet):
    """
    Provides a get method handler.
    """
    queryset = User.objects.filter(deleted=False).order_by('-id')
    renderer_classes = [JSONRenderer]
    serializer_class = UserSerializer
    filter_backends = (filters.DjangoFilterBackend, CustomOrdering, rest_filters.SearchFilter)
    filterset_class = UserFilter
    permission_classes = (IsAdminUser)
    allowed_custom_filters = ['id', 'username', 'role', 'created']
    fields_related = {
        'id': 'id',
        'username': 'username',
        'role': 'role',
        'created': 'created',
    }
    search_fields = ['id','username', 'profile__first_name', 'role']

    def perform_destroy(self, instance):
        # """Soft delete pour les settings"""
        instance.deleted = True
        instance.save()

    def get_serializer_context(self):
        """
        Extra context provided to the serializer class.
        """
        group = {}
        if self.action == "me":
            group = {"me"}
        return {
            'request': self.request,
            'format': self.format_kwarg,
            'view': self,
            'group': group
        }

    def get_queryset(self):
        return User.objects.filter(deleted=False)

    def create(self, request, *args, **kwargs):
        form = self.get_serializer(data=request.data)
        if form.is_valid():
            instance = form.save()
            logger.info('User created: %s', instance.username)  # Log de création
            serializer = self.get_serializer(instance, many=False)
            return Response(
                data=serializer.data,
                status=status.HTTP_201_CREATED
            )
        return Response(
            data=Helpers.format_form_errors_response(form.errors),
            status=status.HTTP_400_BAD_REQUEST
        )
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        form = self.get_serializer(instance, data=request.data, partial=True)
        if form.is_valid():
            new_instance = form.save()
            logger.info('User updated: %s', new_instance.username)  # Log de mise à jour
            serializer = self.get_serializer(new_instance, many=False)
            return Response(
                data=serializer.data,
                status=status.HTTP_200_OK
            )
        return Response(
            data=Helpers.format_form_errors_response(form.errors),
            status=status.HTTP_400_BAD_REQUEST
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            profile = instance.profile
            instance.delete()
            profile.delete()
            logger.info('User deleted: %s', instance.username)  # Log de suppression
        except Exception as ex:
            instance.username = instance.username + "-1"
            instance.deleted = True
            instance.is_active = False
            instance.save()
            logger.error('Error deleting user %s: %s', instance.username, str(ex))  # Log d'erreur
        return Response(
            {"message": "User deleted successufly."},
            status=status.HTTP_204_NO_CONTENT
            )
    
    @action(detail=False, methods=['get'])
    def me(self, request, *args, **kwargs):
        user = request.user
        serializer = self.get_serializer(user, many=False)
        logger.info('User %s accessed their profile.', user.username)  # Log d'accès au profil
        return Response(serializer.data)

    @action(detail=False, methods=['patch'], url_path='change-password')
    def change_password(self, request, *args, **kwargs):
        user = request.user
        change_password = ChangePasswordSerializer(data=request.data or {})
        
        if change_password.is_valid():
            passwords = change_password.data
            if user.check_password(passwords['old_password']):
                user.set_password(passwords['password'])
                user.save()
                logger.info('User %s changed their password.', user.username)  # Log de changement de mot de passe
                serializer = self.get_serializer(user, many=False)
                return Response(data=serializer.data, status=status.HTTP_200_OK)
            else:
                errors = {"old_password": ["Wrong password"]}
                logger.warning('User %s provided an incorrect old password.', user.username)  # Log d'erreur de mot de passe
        else:
            errors = change_password.errors

        return Response(
            data=Helpers.format_form_errors_response(errors),
            status=status.HTTP_400_BAD_REQUEST
        )

    
    def get_permissions(self):
        print(f'self.action {self.action}')
        if self.action in ['create', 'destroy', 'update']:
            return [IsAdminUser()]
        elif self.action in ['change_password', 'me', ]:
            return [IsOwnerOrAdminOrManager()]
        elif self.action == 'check_username':
            return [AllowAny()]
        elif self.action in ['list', 'service']:
            return [IsAdminOrManager()]
        return [IsAdminUser()]
    
    @action (detail=True, methods=["PATCH"], url_path='services', name='service')
    def service(self, request, *args, **kwargs):
        instance = self.get_object()
        service_ids = request.data.get('services', [])
        
        if not 'services' in request.data:
            return Response({'error': 'Le champ "services" est requis'}, status=status.HTTP_400_BAD_REQUEST)

        if not isinstance(service_ids, list):
            return Response({'error': 'Le champ "services" doit être une liste d’IDs.'}, status=status.HTTP_400_BAD_REQUEST)

        services = Service.objects.filter(id__in=service_ids, deleted=False)
        instance.services.set(services)
        instance.save()

        serializer = self.get_serializer(instance)
        return Response(serializer.data, status=status.HTTP_200_OK)
        

@api_view(['PUT'])
@permission_classes([IsAuthenticated])
def profile_view(request):
    user = request.user
    if not isinstance(user, User):
        return Response(data={'message': 'Profile not found'}, status=status.HTTP_404_NOT_FOUND)
    profile = user.profile
    profile_form = ProfileSerializer(instance=profile, data=request.data or {})
    if profile_form.is_valid():
       profile = profile_form.save()
       serializer = ProfileSerializer(profile, many=False)
       return Response(
        data= serializer.data,
        status= status.HTTP_200_OK
        )
    return Response (
       data= Helpers.format_form_errors_response(profile_form.errors),
       status=status.HTTP_400_BAD_REQUEST
       )


