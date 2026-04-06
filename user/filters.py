from django_filters import rest_framework as filters
from .models import User
from core.models import Service  

class UserFilter(filters.FilterSet):
    username = filters.CharFilter(lookup_expr='icontains')
    role = filters.CharFilter(lookup_expr='icontains')
    is_active = filters.BooleanFilter(lookup_expr='exact', field_name='is_active')
    p_id = filters.NumberFilter(field_name='profile__id', lookup_expr='exact')
    p_first_name = filters.CharFilter(field_name='profile__first_name', lookup_expr='icontains')
    p_last_name = filters.CharFilter(field_name='profile__last_name', lookup_expr='icontains')
    p_phone = filters.CharFilter(field_name='profile__phone', lookup_expr='icontains')
    p_email = filters.CharFilter(field_name='profile__email', lookup_expr='icontains')

    # Nouveau filtre par services
    services = filters.ModelMultipleChoiceFilter(
        field_name='services__id',
        queryset=Service.objects.filter(deleted=False),
        conjoined=False  # True = tous les services, False = au moins un
    )

    class Meta:
        model = User
        fields = {
            'id': ['exact'],
        }

    def filter_queryset(self, queryset):
        # Log des paramètres de filtrage
        return super().filter_queryset(queryset)
